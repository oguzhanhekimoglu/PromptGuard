# Reference

Everything a suite file and the command line accept. Start with the [README](../README.md).

## Writing a suite

```yaml
version: 1
defaults:
  model: llama3.1:8b
  options: { temperature: 0, seed: 42 }
  repeat: 3              # run every case 3 times ...
  pass_threshold: 0.66   # ... and require at least 2 of 3 to pass

variants:                # optional: compare models / prompt versions side by side
  - model: llama3.1:8b
  - model: llama3.2:1b
  - { model: llama3.1:8b, label: "8b + v2 prompt", prompts: { classify: classify_v2 } }

judge: { model: qwen2.5:14b }   # used by `judge` assertions
embedding: { model: bge-m3 }    # used by `similar` assertions

prompts:
  classify:
    system: You classify support tickets. Reply with JSON only.
    user: "Ticket: {{ ticket }}"
  classify_v2:
    user: "Return {\"category\": ...} for: {{ ticket }}"

tests:
  - name: refund request is billing
    prompt: classify
    tags: [smoke]
    vars: { ticket: "I was charged twice, please refund me." }
    assert:
      - type: json_schema
        schema: { type: object, required: [category] }
      - { type: contains, value: '"billing"' }
      - { type: judge, rubric: "The category is billing and the JSON is valid.", min_score: 4 }
```

Validation errors point at the exact field:

```text
Error: promptguard.yaml: invalid suite (1 problem)
  - tests[0].assert[0]: Input tag 'contans' found using 'type' does not match any of the expected
    tags: 'equals', 'contains', 'icontains', ...
```

Long prompts can live in their own files next to the suite: `user: { file: prompts/classify.txt }`.

For completion and inline errors in VS Code (YAML extension) or JetBrains IDEs, start the file with
this line, as `promptguard init` does:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/oguzhanhekimoglu/PromptGuard/main/schema/promptguard.schema.json
```

## Tests from a table

Keep examples in a spreadsheet and write the test once. Every row of a `.csv` or `.jsonl` file next to the
suite becomes a test; its columns are added to `vars`:

```csv
id,ticket,expected
double-charge,"I was charged twice, please refund me.",billing
crash,The app closes when I open it.,technical
```

```yaml
tests:
  - name: "{{ id }}"          # columns can be used in name, tags and assert
    prompt: classify
    data: tickets.csv
    assert:
      - { type: equals, value: "{{ expected }}", ignore_case: true }
```

Give every row a stable `id` and use it in the name: `compare` finds a test again by its name. Without a
column in the name, rows are numbered. Semicolon-separated files from Excel work too; save them as
"CSV UTF-8". Cell text is never treated as a template.

## Conversations

`history` holds what was said before the prompt's `user` message:

```yaml
tests:
  - name: remembers the order number
    prompt: support
    history:
      - { user: "Hi, it is about order 4711.", assistant: "Sure, how can I help?" }
      - { user: "Sorry, I meant 4117." }     # no reply given: the tested model answers itself
    vars: { message: "Where is it?" }
    assert: [{ type: contains, value: "4117" }]
```

Written replies make a test repeatable; open turns also test how the model's own answers carry on. The
assertions, `latency` included, look at the last reply. Tokens count the whole conversation.

## Tool calls

Offer tools in a prompt and check which one the model asks for:

```yaml
prompts:
  support:
    system: You are the assistant of a web shop.
    user: "{{ message }}"
    tools:
      - name: get_order_status
        description: Look up where an order is.
        parameters:                 # JSON Schema
          type: object
          required: [order_id]
          properties: { order_id: { type: integer } }

tests:
  - name: looks up the order
    prompt: support
    vars: { message: "Where is my order 4711?" }
    assert: [{ type: calls_tool, name: get_order_status, arguments: { order_id: 4711 } }]
  - name: small talk needs no tool
    prompt: support
    vars: { message: "Thank you!" }
    assert: [{ type: calls_tool, not: true }]
```

`arguments` lists the values that matter; others are ignored. PromptGuard never runs a tool. The model must
support tool calling. Full example: [`examples/tool-calls`](../examples/tool-calls/promptguard.yaml).

## How many repeats?

`promptguard plan` answers this without calling a model:

```text
Smallest drop proven 80% of the time
┌──────────┬──────────┬───────────────────────┬────────────────────┐
│   Repeat │ Requests │           In one case │ In all cases alike │
├──────────┼──────────┼───────────────────────┼────────────────────┤
│        5 │       60 │ not even a total loss │          20 points │
│       10 │      120 │             84 points │          14 points │
│       20 │      240 │             58 points │           9 points │
│ 40 (now) │      480 │             38 points │           7 points │
└──────────┴──────────┴───────────────────────┴────────────────────┘
```

It assumes that 90 % of the answers were right before the change (`--baseline-rate`).

## Robustness: type like a hurried user

`vary` also runs each test with a variable rewritten. Nothing else about the test changes, so the
expected answer stays the same:

```yaml
defaults:
  vary: { ticket: [ascii, typos, no_punctuation] }   # for every test that has `ticket`
```

| Rewrite | Example |
|---|---|
| `ascii` | `Şifremi unuttum!` → `Sifremi unuttum!` |
| `typos` | swaps two letters in every third long word: `password` → `passowrd` |
| `no_punctuation` | `Hello, where is it?` → `Hello where is it` |

A test can set its own `vary`, or `vary: {}` to opt out. Rewrites that change nothing are skipped.
The report compares each rewrite with the originals, and `-t vary:typos` runs one kind only.

## Baselines

A baseline is a saved result of the version you trust. Keep it in the repository and update it in the same
pull request as an intended change, so that reviewers see both:

```console
promptguard run -o baselines/main.json                                # once, on main
promptguard run --baseline baselines/main.json --alpha 0.05           # on every change
```

Cases are matched by variant and name. A pass rate only measures the model while the test stays the same, so
a case whose variables, `history`, checks or judge model were edited is shown as `edited`: it still has to
reach its `pass_threshold`, but it takes no part in the comparison until you record a new baseline. Changing
the prompt, the model or its options is what a comparison is for and is always compared. A busy server does not make a model worse: attempts that ended in an error fail the run, but only answered
attempts are compared, and a warning says how many were left out. If a new model causes the errors, for example
because it is too slow for `timeout_s`, the comparison therefore does not show it; the run itself does. A case
without a single answer is shown as `error`. `rank` works the same way.

Edited tests are recognised by hashes stored in the result. Results saved by
version 0.2.0 or older do not contain this information.

## Providers

| `provider.type` | Server | Settings |
|---|---|---|
| `ollama` (default) | Ollama | `base_url`, `timeout_s`, `max_retries` |
| `openai` | LM Studio, vLLM, llama.cpp, hosted APIs | the same (`base_url` required) plus `api_key_env` |
| `fake` | none, canned replies for demos and CI | `responses`, `default_response` |

```yaml
provider:
  type: openai
  base_url: http://localhost:1234/v1
  api_key_env: LLM_API_KEY   # the NAME of an environment variable, never the key itself
```

## Assertions

| Type | Passes when | Parameters |
|---|---|---|
| `equals` | output equals the value | `value`, `ignore_case`, `strip` |
| `contains` / `icontains` | output contains the value (case-insensitive variant handles Turkish İ/ı) | `value` |
| `not_contains` | output does not contain the value | `value` |
| `starts_with` | output starts with the value | `value` |
| `regex` | `re.search` finds the pattern | `pattern`, `ignore_case` |
| `min_length` / `max_length` | character count within limit | `value` |
| `is_json` | output is JSON (code fences and surrounding prose are tolerated) | — |
| `json_schema` | JSON conforms to a JSON Schema (draft 2020-12) | `schema` |
| `latency` | response time ≤ limit | `max_ms` |
| `calls_tool` | model asks for tool `name` with these `arguments`; without a name, for any tool | `name`, `arguments` |
| `similar` | embedding cosine similarity ≥ threshold | `value`, `threshold` (0.8) |
| `judge` | judge model scores the output ≥ `min_score` on a 1–5 rubric, which may use `{{ vars }}` | `rubric`, `min_score` (4) |

Every assertion accepts `not: true` to invert it. New types are one class plus `@register`.

## Commands and exit codes

| Command | Purpose |
|---|---|
| `promptguard run [SUITE] [-o result.json] [--html F] [--junit F] [-b baseline.json] [--tolerance 0.34] [--alpha 0.05] [--markdown F] [--history DIR] [--note TEXT] [-t TAG] [-k NAME] [--failed-in result.json] [-j N] [--cache]` | run and report |
| `promptguard validate [SUITE]` | check a suite without calling a model |
| `promptguard plan [SUITE] [--baseline-rate 0.9] [--alpha 0.05]` | which drops can be proven with how many repeats |
| `promptguard compare BASELINE CURRENT [--tolerance X] [--alpha X]` | diff two saved runs |
| `promptguard panel [RESULTS]... [-o panel.html] [--alpha 0.05] [--limit 20] [--open]` | browse saved runs in one offline page |
| `promptguard rank RESULT [-v VARIANT]... [--alpha 0.05]` | which variants of a run really differ |
| `promptguard label FILE` | score answers yourself for `calibrate` |
| `promptguard calibrate FILE [-m MODEL]... [--min-kappa 0.6] [-o F]` | measure judge models against your scores |
| `promptguard schema [-o FILE]` | JSON Schema of suite files for editors |
| `promptguard init [PATH] [--force] [--offline]` | create an example suite (`--offline` runs without Ollama) |

`0` all passed, no regression · `1` failures or regressions · `2` invalid usage or suite ·
`3` Ollama unreachable or model missing · `4` internal error (`--debug` shows the traceback) ·
`130` interrupted.

Reports show pass rate, p50/p95 latency and token totals per variant. `--cache` reuses replies to
unchanged requests while you edit assertions; leave it off when measuring latency.

A fixed `seed` is increased by one per repeat, so repeats are reproducible but not copies of each other.
At `temperature: 0` they are copies; use a higher temperature to estimate pass rates.

## Docker

```console
docker build -t promptguard .
docker run --rm -v "$PWD:/work" promptguard run promptguard.yaml
```

Inside the container, point `provider.base_url` at `http://host.docker.internal:11434`.
