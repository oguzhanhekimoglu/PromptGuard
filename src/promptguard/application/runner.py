"""Executes a suite: variants x test cases x repeats (FR-24..FR-28, NFR-11, NFR-13)."""

import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from promptguard import __version__
from promptguard.domain.assertions import EvalContext, Services
from promptguard.domain.models import Case, Suite, Variant
from promptguard.domain.ports import Embedder, GenerationRequest, LLMProvider
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.errors import TemplateRenderError

ProgressCallback = Callable[[CaseResult], None]
Clock = Callable[[], float]


def _options_for(options: Mapping[str, Any], attempt: int) -> Mapping[str, Any]:
    """Shift a fixed ``seed`` per attempt: reproducible, but not the same sample every time."""
    seed = options.get("seed")
    return {**options, "seed": seed + attempt} if isinstance(seed, int) else options


def _describe(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


class SuiteRunner:
    """Runs a :class:`Suite` against an :class:`LLMProvider`.

    Each (variant, test case) pair is an independent job; jobs run on a thread pool so slow model
    calls overlap. Any exception inside a job is recorded on that job's result and never stops
    the other jobs (FR-28).

    Args:
        provider: Generates completions (and judge replies).
        embedder: Needed only by ``similar`` assertions.
        concurrency: Number of jobs to run in parallel (FR-27).
        on_case_done: Called with each finished :class:`CaseResult`, e.g. to show progress.
        clock: Monotonic clock in seconds (injected in tests).
    """

    def __init__(
        self,
        provider: LLMProvider,
        *,
        embedder: Embedder | None = None,
        concurrency: int = 1,
        on_case_done: ProgressCallback | None = None,
        clock: Clock = time.perf_counter,
    ) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be at least 1")
        self.provider = provider
        self.embedder = embedder
        self.concurrency = concurrency
        self.on_case_done = on_case_done
        self.clock = clock

    def run(
        self,
        suite: Suite,
        *,
        suite_name: str = "suite",
        cases: Sequence[Case] | None = None,
        note: str | None = None,
    ) -> RunResult:
        """Run ``cases`` (default: all) on every variant of ``suite``.

        A ``KeyboardInterrupt`` stops scheduling new jobs; results gathered so far are returned
        with ``interrupted=True`` so they can still be saved (NFR-13).
        """
        selected = list(suite.cases() if cases is None else cases)
        jobs = [(variant, case) for variant in suite.effective_variants() for case in selected]
        services = Services(
            llm=self.provider,
            embedder=self.embedder,
            judge_model=suite.judge.model if suite.judge else None,
            embedding_model=suite.embedding.model,
        )
        started_at, started = datetime.now(UTC), self.clock()
        finished: dict[int, CaseResult] = {}
        interrupted = False

        pool = ThreadPoolExecutor(max_workers=self.concurrency, thread_name_prefix="promptguard")
        futures: dict[Future[CaseResult], int] = {
            pool.submit(self._run_case, suite, variant, case, services): index
            for index, (variant, case) in enumerate(jobs)
        }
        try:
            for future in as_completed(futures):
                result = future.result()
                finished[futures[future]] = result
                if self.on_case_done:
                    self.on_case_done(result)
        except KeyboardInterrupt:
            interrupted = True
        finally:
            pool.shutdown(wait=not interrupted, cancel_futures=True)

        return RunResult(
            promptguard_version=__version__,
            suite=suite_name,
            started_at=started_at,
            duration_s=max(0.0, self.clock() - started),
            interrupted=interrupted,
            note=note,
            cases=[finished[i] for i in sorted(finished)],
        )

    # ------------------------------------------------------------------ one job

    def _run_case(
        self, suite: Suite, variant: Variant, case: Case, services: Services
    ) -> CaseResult:
        prompt_name = variant.prompt_for(case.prompt)
        repeat = case.repeat or suite.defaults.repeat
        threshold = (
            case.pass_threshold
            if case.pass_threshold is not None
            else suite.defaults.pass_threshold
        )
        try:
            messages = suite.prompts[prompt_name].render(case.vars)
        except TemplateRenderError as exc:
            attempts: tuple[AttemptResult, ...] = (AttemptResult(index=0, error=exc.message),)
            rendered = None
        else:
            rendered = "\n\n".join(f"[{m.role}]\n{m.content.strip()}" for m in messages)
            request = GenerationRequest(
                model=variant.model,
                messages=messages,
                options={**suite.defaults.options, **variant.options},
            )
            attempts = tuple(
                self._attempt(index, request, case, services) for index in range(repeat)
            )
        base_case, variation = case.varied_from or (None, None)
        return CaseResult(
            case=case.name,
            base_case=base_case,
            variation=variation,
            variant=variant.name,
            model=variant.model,
            prompt=prompt_name,
            tags=tuple(case.tags),
            pass_threshold=threshold,
            attempts=attempts,
            rendered_prompt=rendered,
            deterministic={**suite.defaults.options, **variant.options}.get("temperature") == 0,
        )

    def _attempt(
        self, index: int, request: GenerationRequest, case: Case, services: Services
    ) -> AttemptResult:
        try:
            completion = self.provider.generate(
                replace(request, attempt=index, options=_options_for(request.options, index))
            )
        except Exception as exc:  # any provider failure is recorded, not raised (FR-28)
            return AttemptResult(index=index, error=_describe(exc))

        context = EvalContext(completion=completion, variables=case.vars, services=services)
        results: list[AssertionResult] = []
        for assertion in case.assertions:
            try:
                results.append(assertion.evaluate(context))
            except Exception as exc:  # e.g. the judge model is down
                return AttemptResult(
                    index=index,
                    output=completion.text,
                    latency_ms=completion.latency_ms,
                    prompt_tokens=completion.prompt_tokens,
                    completion_tokens=completion.completion_tokens,
                    assertions=tuple(results),
                    error=f"assertion `{assertion.kind}` failed to run: {_describe(exc)}",
                )
        return AttemptResult(
            index=index,
            output=completion.text,
            latency_ms=completion.latency_ms,
            prompt_tokens=completion.prompt_tokens,
            completion_tokens=completion.completion_tokens,
            assertions=tuple(results),
        )
