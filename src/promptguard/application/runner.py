"""Executes a suite: variants x test cases x repeats (FR-24..FR-28, NFR-11, NFR-13)."""

import json
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import zip_longest
from typing import Any

from promptguard import __version__
from promptguard.domain.assertions import EvalContext, Services
from promptguard.domain.fingerprint import fingerprint
from promptguard.domain.models import Case, Suite, Variant
from promptguard.domain.ports import Completion, Embedder, GenerationRequest, LLMProvider, Message
from promptguard.domain.results import (
    AssertionResult,
    AttemptResult,
    CaseResult,
    RunResult,
    sum_known,
)
from promptguard.errors import TemplateRenderError

ProgressCallback = Callable[[CaseResult], None]
Clock = Callable[[], float]


def _options_for(options: Mapping[str, Any], attempt: int) -> Mapping[str, Any]:
    """Shift a fixed ``seed`` per attempt: reproducible, but not the same sample every time."""
    seed = options.get("seed")
    return {**options, "seed": seed + attempt} if isinstance(seed, int) else options


def _describe_prompt(messages: Sequence[Message], tools: Sequence[Mapping[str, Any]]) -> str:
    """What the model is sent, as text for people to read and compare."""
    parts = []
    for message, following in zip_longest(messages, messages[1:]):
        parts.append(f"[{message.role}]\n{message.content.strip()}")
        if message.role == "user" and following is not None and following.role == "user":
            parts.append("[assistant]\n(answered by the tested model)")
    if tools:
        parts.append("[tools]\n" + "\n".join(json.dumps(t, ensure_ascii=False) for t in tools))
    return "\n\n".join(parts)


@dataclass(frozen=True, slots=True)
class _Exchange:
    """The model's part in one attempt."""

    replies: tuple[Completion, ...]

    @property
    def final(self) -> Completion:
        """The reply that is checked."""
        return self.replies[-1]

    def result(
        self, index: int, assertions: Sequence[AssertionResult], error: str | None = None
    ) -> AttemptResult:
        """Record the attempt; the whole conversation counts towards the tokens."""
        return AttemptResult(
            index=index,
            output=self.final.text,
            latency_ms=self.final.latency_ms,
            prompt_tokens=sum_known([r.prompt_tokens for r in self.replies]),
            completion_tokens=sum_known([r.completion_tokens for r in self.replies]),
            assertions=tuple(assertions),
            error=error,
            tool_calls=self.final.tool_calls,
            earlier_replies=tuple(r.text for r in self.replies[:-1]),
        )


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
            messages = case.conversation(suite.prompts[prompt_name])
        except TemplateRenderError as exc:
            attempts: tuple[AttemptResult, ...] = (AttemptResult(index=0, error=exc.message),)
            rendered = None
        else:
            tools = tuple(t.model_dump() for t in suite.prompts[prompt_name].tools)
            rendered = _describe_prompt(messages, tools)
            request = GenerationRequest(
                model=variant.model,
                messages=messages,
                options={**suite.defaults.options, **variant.options},
                tools=tools,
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
            fingerprint=fingerprint(case, suite),
        )

    def _attempt(
        self, index: int, request: GenerationRequest, case: Case, services: Services
    ) -> AttemptResult:
        try:
            exchange = self._converse(
                replace(request, attempt=index, options=_options_for(request.options, index))
            )
        except Exception as exc:  # any provider failure is recorded, not raised (FR-28)
            return AttemptResult(index=index, error=_describe(exc))

        context = EvalContext(completion=exchange.final, variables=case.vars, services=services)
        results: list[AssertionResult] = []
        for assertion in case.assertions:
            try:
                results.append(assertion.evaluate(context))
            except Exception as exc:  # e.g. the judge model is down
                error = f"assertion `{assertion.kind}` failed to run: {_describe(exc)}"
                return exchange.result(index, results, error)
        return exchange.result(index, results)

    def _converse(self, request: GenerationRequest) -> _Exchange:
        """Send the conversation; the model answers wherever the test gives no reply (FR-57)."""
        sent: list[Message] = []
        replies: list[Completion] = []
        for message, following in zip_longest(request.messages, request.messages[1:]):
            sent.append(message)
            if message.role == "user" and (following is None or following.role == "user"):
                replies.append(self.provider.generate(replace(request, messages=tuple(sent))))
                sent.append(Message("assistant", replies[-1].text))
        return _Exchange(tuple(replies))
