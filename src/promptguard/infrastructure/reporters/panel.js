"use strict";
// All names, prompts and answers are untrusted: they only reach the page through textContent.
(() => {
  const $ = (id) => document.getElementById(id);
  const data = JSON.parse($("data").textContent);
  const MAX_COLOURS = 8;
  const ICONS = {
    regression: "▼", improvement: "▲", inconclusive: "~", unchanged: "=", edited: "✎", error: "!", new: "+", removed: "−",
  };
  const ORDER = ["regression", "error", "removed", "inconclusive", "edited", "improvement", "new", "unchanged"];
  const state = { suite: 0, run: 0, base: -1, variant: "", caseName: "", other: "" };

  // ---------------------------------------------------------------- helpers
  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(props)) {
      if (name === "class") node.className = value;
      else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
      else node.setAttribute(name, value);
    }
    node.append(...children);
    return node;
  }
  function svg(tag, attributes = {}, text = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    node.textContent = text;
    return node;
  }
  function fill(select, options, value) {
    select.replaceChildren(...options.map(([key, text]) => el("option", { value: key }, text)));
    select.value = String(value);
  }
  const percent = (x) => `${Math.round(x * 100)}%`;
  const millis = (x) => (x === null ? "-" : `${Math.round(x).toLocaleString("en")} ms`);
  const pValue = (p) => (p === null ? "" : p < 0.001 ? "p < 0.001" : `p = ${p.toFixed(3)}`);
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const when = (run) => run.started.slice(0, 16).replace("T", " ");
  const title = (run) => (run.note ? `${when(run)} · ${run.note}` : when(run));
  const badge = (change) => el("span", { class: change }, `${ICONS[change]} ${change}`);

  const suite = () => data.suites[state.suite];
  const run = () => suite().runs[state.run];
  const base = () => (state.base < 0 ? null : suite().runs[state.base]);
  const diff = () => (state.base < 0 ? null : suite().diffs[`${state.base}-${state.run}`]);
  const variantOf = (r, name) => r.variants.find((v) => v.name === name);
  const caseOf = (r, variant, name) =>
    r.cases.find((c) => c.variant === variant && c.name === name);
  const changeOf = (variant, name) => diff()?.cases[`${variant} :: ${name}`] ?? null;

  function colours() {
    const names = [...new Set(suite().runs.flatMap((r) => r.variants.map((v) => v.name)))];
    // Beyond eight variants hues stop being distinguishable: highlight the selected one instead.
    return new Map(names.map((name, i) => {
      if (names.length <= MAX_COLOURS) return [name, `var(--s${i + 1})`];
      return [name, name === state.variant ? "var(--s1)" : "var(--axis)"];
    }));
  }

  // ---------------------------------------------------------------- selection
  function selectSuite(index) {
    state.suite = index;
    selectRun(suite().runs.length - 1);
  }
  function selectRun(index) {
    state.run = index;
    state.base = index - 1;
    keepSelection();
    render();
  }
  function keepSelection() {
    if (!variantOf(run(), state.variant)) state.variant = run().variants[0]?.name ?? "";
    const rows = caseRows();
    if (!rows.some((r) => r.name === state.caseName)) state.caseName = rows[0]?.name ?? "";
    state.other = "";
  }

  // The address keeps the current view, so a link such as panel.html#run=1&case=refund opens it.
  function openLinkedView() {
    const link = new URLSearchParams(location.hash.slice(1));
    const index = (name, list, otherwise) => {
      const value = Number(link.get(name) ?? NaN);
      return Number.isInteger(value) && value in list ? value : otherwise;
    };
    state.suite = index("suite", data.suites, 0);
    state.variant = link.get("variant") ?? "";
    state.caseName = link.get("case") ?? "";
    selectRun(index("run", suite().runs, suite().runs.length - 1));
  }
  function updateAddress() {
    const { suite: s, run: r, variant, caseName } = state;
    const link = new URLSearchParams({ suite: s, run: r, variant, case: caseName });
    history.replaceState(null, "", `#${link}`);
  }

  // ---------------------------------------------------------------- top of the page
  function renderFilters() {
    fill($("suite"), data.suites.map((s, i) => [i, s.name]), state.suite);
    const runs = suite().runs.map((r, i) => [i, title(r)]).reverse();
    fill($("run"), runs, state.run);
    const earlier = runs.filter(([i]) => i < state.run);
    fill($("base"), [...earlier, [-1, earlier.length ? "nothing" : "no earlier run"]], state.base);
    fill($("variant"), run().variants.map((v) => [v.name, v.name]), state.variant);
  }
  function renderVerdict() {
    const passed = run().cases.filter((c) => c.status === "passed").length;
    const parts = [`${passed} of ${plural(run().cases.length, "case")} passed`];
    let worst = "";
    if (diff()) {
      const changes = Object.values(diff().cases).map(([change]) => change);
      const variants = Object.values(diff().variants).map(([change]) => change);
      const count = (change) => changes.filter((c) => c === change).length;
      const worse = variants.filter((c) => c === "regression").length;
      worst = count("regression") + worse ? "regression" : "";
      parts.push(plural(count("regression"), "proven regression"));
      if (worse) parts.push(`${plural(worse, "variant")} worse overall`);
      const better = variants.filter((c) => c === "improvement").length;
      if (better) parts.push(`${plural(better, "variant")} better overall`);
      if (count("improvement")) parts.push(plural(count("improvement"), "improvement"));
      if (count("inconclusive")) parts.push(`${count("inconclusive")} inconclusive`);
    }
    if (run().interrupted) parts.push("run was interrupted");
    $("verdict").className = worst;
    $("verdict").textContent = parts.join(" · ");
    const warnings = diff()?.warnings ?? [];
    $("warnings").replaceChildren(...warnings.map((w) => el("li", {}, w)));
  }

  // ---------------------------------------------------------------- trend chart
  const BOX = { height: 240, left: 44, right: 20, top: 12, bottom: 28 };
  function renderTrend() {
    const runs = suite().runs;
    $("trend").hidden = runs.length < 2;
    if (runs.length < 2) return;
    const colour = colours();
    const many = colour.size > MAX_COLOURS;
    const shown = [...colour].filter(([name]) => !many || name === state.variant);
    $("legend").replaceChildren(...shown.map(([name, c]) => {
      const key = el("span", { class: "key" });
      key.style.borderColor = c;
      return el("li", {}, key, name);
    }));
    if (many) $("legend").append(el("li", { class: "muted" }, "gray: the other variants"));

    const width = Math.max(320, $("chart").clientWidth);
    const x = (i) => BOX.left + 20
      + (i * (width - BOX.left - BOX.right - 40)) / (runs.length - 1);
    const y = (rate) => BOX.top + (1 - rate) * (BOX.height - BOX.top - BOX.bottom);
    const root = svg("svg", {
      viewBox: `0 0 ${width} ${BOX.height}`, role: "group", "aria-label": "Pass rate per run",
    });
    const slot = (width - BOX.left - BOX.right - 40) / (runs.length - 1);
    root.append(svg("rect", {
      class: "band", x: x(state.run) - 16, width: 32, y: BOX.top, rx: 4,
      height: BOX.height - BOX.top - BOX.bottom,
    }));
    for (const rate of [0, 0.25, 0.5, 0.75, 1]) {
      root.append(
        svg("line", {
          class: "grid", x1: BOX.left, x2: width - BOX.right, y1: y(rate), y2: y(rate),
        }),
        svg("text", { x: BOX.left - 8, y: y(rate) + 4, "text-anchor": "end" }, percent(rate)),
      );
    }
    const lines = [...colour].sort(([a], [b]) => (a === state.variant) - (b === state.variant));
    for (const [name, c] of lines) root.append(...trendLine(runs, name, c, x, y));
    const every = Math.ceil(70 / slot);
    const oneDay = new Set(runs.map((r) => r.started.slice(0, 10))).size === 1;
    runs.forEach((r, i) => {
      if ((runs.length - 1 - i) % every === 0) {
        root.append(svg("text", {
          x: x(i), y: BOX.height - 8, "text-anchor": "middle",
        }, oneDay ? r.started.slice(11, 16) : r.started.slice(5, 10)));
      }
      root.append(trendTarget(r, i, x(i), slot, colour));
    });
    $("chart").replaceChildren(root);
  }
  function trendLine(runs, name, colour, x, y) {
    const points = runs.map((r, i) => [i, variantOf(r, name)]).filter(([, v]) => v);
    const path = points.map(([i, v], n) => {
      const joined = n > 0 && points[n - 1][0] === i - 1; // leave a gap where it did not run
      return `${joined ? "L" : "M"}${x(i)},${y(v.rate)}`;
    }).join("");
    const line = svg("path", { class: "line", d: path });
    line.style.stroke = colour;
    return [line, ...points.map(([i, v]) => {
      const dot = svg("circle", { class: "dot", cx: x(i), cy: y(v.rate), r: 5 });
      dot.style.fill = colour;
      return dot;
    })];
  }
  function trendTarget(r, i, centre, slot, colour) {
    const target = svg("rect", {
      class: "hit", x: centre - slot / 2, width: slot, y: 0, height: BOX.height, tabindex: 0,
      role: "button", "aria-label": `${title(r)}: ${r.variants
        .map((v) => `${v.name} ${percent(v.rate)}`).join(", ")}`,
    });
    const show = () => showTip(target, r, colour);
    target.addEventListener("pointerenter", show);
    target.addEventListener("focus", show);
    target.addEventListener("pointerleave", hideTip);
    target.addEventListener("blur", hideTip);
    target.addEventListener("click", () => { hideTip(); selectRun(i); });
    target.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      hideTip();
      selectRun(i);
    });
    return target;
  }
  function showTip(target, r, colour) {
    const ranked = [...r.variants].sort((a, b) => b.rate - a.rate);
    $("tip").replaceChildren(el("div", { class: "muted" }, title(r)), ...ranked.map((v) => {
      const key = el("span", { class: "key" });
      key.style.borderColor = colour.get(v.name);
      return el("div", {}, key, el("b", {}, percent(v.rate)), v.name);
    }));
    $("tip").hidden = false;
    const at = target.getBoundingClientRect();
    const size = $("tip").getBoundingClientRect();
    const centre = at.left + at.width / 2;
    const left = centre + 16 + size.width > innerWidth ? centre - 16 - size.width : centre + 16;
    $("tip").style.left = `${Math.max(8, left)}px`;
    $("tip").style.top = `${Math.max(8, Math.min(at.top + 12, innerHeight - size.height - 8))}px`;
  }
  function hideTip() { $("tip").hidden = true; }

  // ---------------------------------------------------------------- variants
  function renderVariants() {
    const compared = base() !== null;
    const head = ["Variant", "Pass rate", ...(compared ? ["Before", "Change"] : []),
      "Cases passed", "Median time", "95% within", "Tokens out"];
    const numeric = new Set(["Before", "Cases passed", "Median time", "95% within", "Tokens out"]);
    const cell = (name, ...content) => el("td", { class: numeric.has(name) ? "num" : "" }, ...content);
    const rows = [...run().variants].sort((a, b) => b.rate - a.rate).map((v) => {
      const bar = el("i");
      bar.style.width = percent(v.rate);
      const row = el("tr", {}, cell("", v.name),
        cell("", el("span", { class: "meter" }, bar), percent(v.rate)));
      if (compared) row.append(...beforeCells(v, cell));
      row.append(cell("Cases passed", `${v.passed} / ${v.total}`),
        cell("Median time", millis(v.p50)), cell("95% within", millis(v.p95)),
        cell("Tokens out", v.tokens === null ? "-" : v.tokens.toLocaleString("en")));
      return row;
    });
    $("variants").replaceChildren(
      el("thead", {}, el("tr", {}, ...head.map((h) =>
        el("th", { scope: "col", class: numeric.has(h) ? "num" : "" }, h)))),
      el("tbody", {}, ...rows),
    );
  }
  function renderJudge() {
    const used = run().judgeTokens;
    $("judge").hidden = used === null;
    $("judge").textContent = used === null ? ""
      : `Judge model: ${used.toLocaleString("en")} tokens, not counted above.`;
  }
  function beforeCells(v, cell) {
    const old = variantOf(base(), v.name);
    const verdict = diff().variants[v.name];
    if (!old || !verdict) return [cell("Before", "-"), cell("", badge("new"))];
    const [change, p] = verdict;
    return [cell("Before", percent(old.rate)),
      cell("", badge(change), change === "unchanged" ? "" : ` ${pValue(p)}`)];
  }

  function renderRewrites() {
    const rows = run().rewrites;
    $("rewrites-section").hidden = rows.length === 0;
    const head = ["Variant", "Rewrite", "Cases", "Original", "Rewritten", "p (drop)"];
    const cell = (i, text) => el("td", { class: i > 1 ? "num" : "" }, text);
    $("rewrites").replaceChildren(
      el("thead", {}, el("tr", {}, ...head.map((h, i) =>
        el("th", { scope: "col", class: i > 1 ? "num" : "" }, h)))),
      el("tbody", {}, ...rows.map((r) => el("tr", {}, ...[
        r.variant, r.kind, String(r.cases), percent(r.original), percent(r.rewritten),
        pValue(r.p).replace("p = ", "").replace("p ", ""),
      ].map((text, i) => cell(i, text))))),
    );
  }

  // ---------------------------------------------------------------- cases
  function caseRows() {
    const rows = run().cases.filter((c) => c.variant === state.variant).map((c) => {
      const old = base() && caseOf(base(), state.variant, c.name);
      const [change, p] = changeOf(state.variant, c.name) ?? [null, null];
      return { name: c.name, now: c, old, change, p };
    });
    return rows.sort((a, b) => ORDER.indexOf(a.change) - ORDER.indexOf(b.change)
      || a.now.rate - b.now.rate);
  }
  function renderCases() {
    const needle = $("find").value.trim().toLocaleLowerCase();
    const show = $("show").value;
    const rows = caseRows().filter((r) =>
      r.name.toLocaleLowerCase().includes(needle)
      && (show !== "failed" || r.now.status !== "passed")
      && (show !== "changed" || (r.change && r.change !== "unchanged")));
    const items = rows.map((r) => el("li", {}, el("button", {
      type: "button",
      "aria-current": String(r.name === state.caseName),
      onclick: () => { state.caseName = r.name; renderCases(); renderDetail(); },
    },
    el("span", {}, r.name),
    el("span", { class: "rate" },
      r.old ? `${percent(r.old.rate)} → ${percent(r.now.rate)}` : percent(r.now.rate)),
    el("small", {}, r.change ? badge(r.change)
      : el("span", { class: r.now.status }, r.now.status)))));
    $("cases").replaceChildren(...(items.length ? items
      : [el("li", { class: "muted" }, "No case matches.")]));
  }

  // ---------------------------------------------------------------- side by side
  function otherOptions() {
    const runs = suite().runs.map((r, i) => [i, r])
      .filter(([i, r]) => i !== state.run && caseOf(r, state.variant, state.caseName))
      .map(([i, r]) => [`run:${i}`, `Run ${title(r)}`]).reverse();
    const variants = run().variants
      .filter((v) => v.name !== state.variant && caseOf(run(), v.name, state.caseName))
      .map((v) => [`variant:${v.name}`, `Variant ${v.name}`]);
    const { question } = caseOf(run(), state.variant, state.caseName);
    const versions = run().cases
      .filter((c) => c.variant === state.variant && c.question === question
        && c.name !== state.caseName)
      .map((c) => [`case:${c.name}`, `Case ${c.name}`]);
    return [...runs, ...versions, ...variants];
  }
  function otherCase() {
    const split = state.other.indexOf(":");
    const value = state.other.slice(split + 1);
    if (state.other.startsWith("run:")) {
      return caseOf(suite().runs[Number(value)], state.variant, state.caseName);
    }
    if (state.other.startsWith("case:")) return caseOf(run(), state.variant, value);
    return state.other ? caseOf(run(), value, state.caseName) : undefined;
  }
  function renderDetail() {
    const now = caseOf(run(), state.variant, state.caseName);
    updateAddress();
    if (!now) return $("detail").replaceChildren();
    const options = otherOptions();
    if (!options.some(([key]) => key === state.other)) {
      const preferred = `run:${state.base}`;
      state.other = options.some(([key]) => key === preferred) ? preferred
        : (options[0]?.[0] ?? "");
    }
    const other = otherCase();
    const panes = el("div", { class: "panes" });
    if (other) {
      const select = el("select", { "aria-label": "Compare the answers with",
        onchange: (event) => { state.other = event.target.value; renderDetail(); } });
      fill(select, options, state.other);
      panes.append(pane(el("label", {}, select), other, now));
    }
    panes.append(pane(`${state.variant} · ${title(run())}`, now, other));
    return $("detail").replaceChildren(panes);
  }
  function pane(head, shown, against) {
    const passed = shown.attempts.filter((a) => a.passed).length;
    return el("div", { class: "pane" },
      el("div", { class: "pane-head" }, head),
      el("h3", {}, "Prompt"), prompt(shown.prompt, against?.prompt),
      el("h3", {}, `Answers: ${passed} of ${shown.attempts.length} passed`),
      ...groupAnswers(shown.attempts).map(answer));
  }
  function prompt(text, against) {
    if (text === null) return el("p", { class: "muted" }, "Not stored in this result.");
    const known = new Set((against ?? text).split("\n"));
    const pre = el("pre", { class: "prompt", tabindex: 0 });
    text.split("\n").forEach((line, i) => {
      if (i) pre.append("\n");
      pre.append(known.has(line) ? line : el("mark", { class: "changed" }, line));
    });
    return pre;
  }
  function groupAnswers(attempts) {
    const groups = new Map();
    for (const a of attempts) {
      const key = JSON.stringify([a.passed, a.earlier, a.output, a.calls, a.problems]);
      if (!groups.has(key)) groups.set(key, { ...a, count: 0 });
      groups.get(key).count += 1;
    }
    return [...groups.values()].sort((a, b) => a.passed - b.passed || b.count - a.count);
  }
  function answer(a) {
    return el("div", { class: "answer" },
      el("div", { class: "meta" },
        el("span", { class: a.passed ? "passed" : "failed" }, a.passed ? "✓ passed" : "✗ failed"),
        a.count > 1 ? ` · ${a.count} times` : ""),
      ...a.earlier.map((text) => el("pre", { class: "muted" }, `Earlier reply: ${text}`)),
      a.output || !a.calls.length ? el("pre", {}, a.output || "(no answer)") : "",
      ...a.calls.map((call) => el("pre", {}, `Tool call: ${call}`)),
      ...a.problems.map((p) => el("div", { class: "problem" }, p)));
  }

  // ---------------------------------------------------------------- wiring
  function render() {
    renderFilters();
    renderVerdict();
    renderTrend();
    renderVariants();
    renderJudge();
    renderRewrites();
    renderCases();
    renderDetail();
  }
  $("suite").addEventListener("change", (e) => selectSuite(Number(e.target.value)));
  $("run").addEventListener("change", (e) => selectRun(Number(e.target.value)));
  $("base").addEventListener("change", (e) => {
    state.base = Number(e.target.value);
    state.other = "";
    render();
  });
  $("variant").addEventListener("change", (e) => {
    state.variant = e.target.value;
    keepSelection();
    render();
  });
  $("show").addEventListener("change", renderCases);
  $("find").addEventListener("input", renderCases);
  addEventListener("resize", renderTrend);
  addEventListener("hashchange", openLinkedView);
  openLinkedView();
})();
