"""Assertion base class, evaluation context and the type registry (FR-22, FR-23)."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, ClassVar, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from promptguard.domain.ports import Completion, Embedder, LLMProvider
from promptguard.domain.results import AssertionResult


@dataclass(frozen=True, slots=True)
class Services:
    """Optional collaborators some assertions need (LLM judge, embeddings)."""

    llm: LLMProvider | None = None
    embedder: Embedder | None = None
    judge_model: str | None = None
    embedding_model: str | None = None


@dataclass(frozen=True, slots=True)
class EvalContext:
    """Everything an assertion may look at when judging one output."""

    completion: Completion
    variables: Mapping[str, Any] = field(default_factory=dict)
    services: Services = field(default_factory=Services)

    @property
    def output(self) -> str:
        """The raw model output."""
        return self.completion.text


@dataclass(frozen=True, slots=True)
class Verdict:
    """What a concrete assertion returns before negation is applied."""

    passed: bool
    reason: str
    score: float | None = None
    tokens: int | None = None


class Assertion(BaseModel, ABC):
    """Base class of every assertion type.

    Subclasses declare ``type: Literal["name"] = "name"``, their own parameters, and implement
    :meth:`check`. Registering them with :func:`register` makes them available in suite files.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    negate: bool = Field(default=False, alias="not", description="Invert the result (FR-21).")

    requires_judge: ClassVar[bool] = False
    requires_embedder: ClassVar[bool] = False

    @property
    def kind(self) -> str:
        """The assertion's type name as written in suite files."""
        return str(getattr(self, "type", type(self).__name__))

    def template_variables(self) -> set[str]:
        """Names of the test variables this assertion's own parameters refer to."""
        return set()

    @abstractmethod
    def check(self, ctx: EvalContext) -> Verdict:
        """Judge the output in ``ctx``; must be free of side effects for deterministic types."""

    def evaluate(self, ctx: EvalContext) -> AssertionResult:
        """Run :meth:`check`, apply ``not:`` and wrap the outcome in an :class:`AssertionResult`."""
        verdict = self.check(ctx)
        passed = verdict.passed != self.negate
        reason = f"NOT({verdict.reason})" if self.negate else verdict.reason
        return AssertionResult(
            type=self.kind,
            passed=passed,
            reason=reason,
            score=verdict.score,
            tokens=verdict.tokens,
        )


A = TypeVar("A", bound=Assertion)

_REGISTRY: dict[str, type[Assertion]] = {}


def register(cls: type[A]) -> type[A]:
    """Class decorator that makes an assertion type available to suite files."""
    type_field = cls.model_fields.get("type")
    name = type_field.default if type_field is not None else None
    if not isinstance(name, str):
        raise TypeError(f"{cls.__name__} must declare a default string `type` field")
    if name in _REGISTRY and _REGISTRY[name] is not cls:
        raise ValueError(f"Assertion type {name!r} is already registered")
    _REGISTRY[name] = cls
    return cls


def registered_types() -> Mapping[str, type[Assertion]]:
    """Read-only view of all registered assertion types, keyed by name."""
    return dict(_REGISTRY)


def clip(text: str, limit: int = 80) -> str:
    """Shorten ``text`` for use inside a human-readable reason."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"
