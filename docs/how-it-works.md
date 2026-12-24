# How PromptGuard decides

The course documents in this folder are in Turkish. This page sums up the ideas behind the tool in English.

## From a suite to a verdict

1. The suite file is parsed and checked completely before any model is called: unknown keys, missing
   variables, unknown tools and rows of a broken table are all reported with their location.
2. Every combination of variant (model, options, prompt version) and test case runs `repeat` times. A fixed
   seed is increased per repeat, so a run is reproducible without repeating the same sample.
3. Assertions check each answer. A case passes if enough of its attempts pass (`pass_threshold`).
4. The result is saved as JSON. `compare`, `panel` and `rank` only read such files, so any two runs can be
   compared later.

## Is it a regression or chance?

With `--alpha 0.05`, two questions are asked:

| Question | Evidence | Test |
|---|---|---|
| Did *one case* get worse? | its repeats | Fisher's exact test, one-sided |
| Did the *variant as a whole* get worse? | the change of each case | paired sign-flip permutation test |

- **Exact tests**, because suites are small: tens of cases, a few repeats. Normal approximations are
  unreliable there.
- **One error budget.** Looking at 100 cases will show some "significant" drops by accident. p-values are
  corrected with Holm's method within each question and split between the two, so the chance of *any* false
  alarm in a comparison is at most `alpha`.
- **Copies are not evidence.** Repeats at temperature 0 are the same answer again, so they do not count for a
  single case. A question and its `vary` copies count once in the test of the whole variant.
- **An edited test is not evidence.** If a case's inputs or checks changed since the baseline, its pass rate
  means something else now, so it is listed as `edited` and left out.
- **An error is not a wrong answer.** Timeouts and lost connections fail the run, but only answered attempts
  are compared. The report says how many were left out.
- **Not proven is not the same as fine.** Changes that could be chance are listed as `inconclusive`, and the
  report says when `repeat` is too low to prove anything.

In 2,000 simulated comparisons of an unchanged prompt the gate raised a false alarm in 1.4 %
([`scripts/simulate_gate.py`](../scripts/simulate_gate.py)). `promptguard plan` shows the other side: which
drops a suite is likely to miss.

**Limits.** The test of a whole variant assumes that the cases represent real use; many near-identical cases
make the evidence look stronger than it is. Adding repeats until a result becomes significant breaks the
guarantee, so choose `repeat` first. `rank` and `panel` answer other questions with their own corrections.

## Can a model grade another model?

`judge` assertions send the answer to a second model. The answer is fenced with a random token, so it cannot
pose as an instruction, and the reply must be JSON with a score from 1 to 5. Whether the judge agrees with
*you* is an empirical question: `label` collects your scores without showing the judge's, and `calibrate`
reports the weighted kappa, its confidence interval, the judge's bias and how many bad answers it would let
through.

## Design

Ports and adapters: `domain` knows nothing about files, HTTP or the terminal, `application` combines domain
objects, `infrastructure` holds the adapters. Tests enforce the direction of imports. Models sit behind the
`LLMProvider` protocol, so almost all tests run against a fake provider, without a GPU or network.

Reports are static files. The results panel is one offline HTML page whose Content-Security-Policy admits
only its own script and blocks all network access, because model output is untrusted input.

More detail, in Turkish: [requirements](01-SRS.md), [architecture](02-mimari.md),
[statistics](06-istatistik.md), [related tools](07-benzer-araclar.md),
[judge calibration](08-hakem-guvenilirligi.md), [Turkish benchmark](09-turkce-deney.md),
[prompt injection experiment](10-prompt-injection-deneyi.md).
