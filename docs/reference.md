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
| `similar` | embedding cosine similarity ≥ threshold | `value`, `threshold` (0.8) |
| `judge` | judge model scores the output ≥ `min_score` on a 1–5 rubric, which may use `{{ vars }}` | `rubric`, `min_score` (4) |

Every assertion accepts `not: true` to invert it. New types are one class plus `@register`.

## Commands and exit codes

| Command | Purpose |
|---|---|
| `promptguard run [SUITE] [-o result.json] [--html F] [--junit F] [-b baseline.json] [--tolerance 0.34] [--alpha 0.05] [--markdown F] [--history DIR] [--note TEXT] [-t TAG] [-k NAME] [-j N] [--cache]` | run and report |
| `promptguard validate [SUITE]` | check a suite without calling a model |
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
