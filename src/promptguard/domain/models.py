"""Suite model: the validated, typed form of a ``promptguard.yaml`` file (FR-01, FR-02, FR-04)."""

from collections import Counter
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self, Union

from pydantic import Field, PrivateAttr, field_validator, model_validator

from promptguard.domain.assertions import Assertion, registered_types
from promptguard.domain.assertions.tools import CallsTool
from promptguard.domain.ports import Message
from promptguard.domain.prompts import PromptTemplate, Strict, Turn
from promptguard.domain.variations import Variation, vary

if TYPE_CHECKING:
    AnyAssertion = Assertion
else:
    # A discriminated union over every registered type gives precise errors such as
    # "Input tag 'contans' found using 'type' does not match any of the expected tags: ...".
    AnyAssertion = Annotated[
        Union[tuple(registered_types().values())],  # noqa: UP007 - built dynamically
        Field(discriminator="type"),
    ]

VaryConfig = dict[str, list[Variation]]
ModelOptions = dict[str, float | int | str | bool]


class ProviderConfig(Strict):
    """Where and how to reach the LLM provider."""

    type: Literal["ollama", "openai", "fake"] = "ollama"
    base_url: str = Field(default="http://localhost:11434", pattern=r"^https?://")
    api_key_env: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z_][A-Za-z0-9_]*$",
        description="Only for type `openai`: NAME of the environment variable with the API key.",
    )
    timeout_s: float = Field(default=120, gt=0)
    max_retries: int = Field(default=3, ge=0, le=10)
    responses: dict[str, str] = Field(
        default_factory=dict,
        description="Only for type `fake`: substring of the prompt -> canned response.",
    )
    default_response: str = Field(default="", description="Only for type `fake`.")

    @model_validator(mode="after")
    def _check_type_specific_fields(self) -> Self:
        if self.type == "openai" and "base_url" not in self.model_fields_set:
            raise ValueError("`base_url` is required for type `openai`")
        if self.type != "openai" and self.api_key_env:
            raise ValueError("`api_key_env` is only supported for type `openai`")
        return self


class Defaults(Strict):
    """Values applied to every test case unless overridden."""

    model: str | None = None
    options: ModelOptions = Field(default_factory=dict)
    repeat: int = Field(default=1, ge=1, le=100)
    pass_threshold: float = Field(default=1.0, ge=0, le=1)
    vary: VaryConfig = Field(
        default_factory=dict,
        description="Also run every test with this variable rewritten: name -> kinds of rewrite.",
    )


class JudgeConfig(Strict):
    """Model used by ``judge`` assertions."""

    model: str = Field(min_length=1)


class EmbeddingConfig(Strict):
    """Model used by ``similar`` assertions."""

    model: str = Field(default="bge-m3", min_length=1)


class Variant(Strict):
    """One column of the model x prompt matrix (FR-26)."""

    model: str = Field(min_length=1)
    label: str | None = None
    options: ModelOptions = Field(default_factory=dict)
    prompts: dict[str, str] = Field(
        default_factory=dict, description="Swap prompts: name used by tests -> name to use instead."
    )

    @property
    def name(self) -> str:
        """Display name: the label, or the model plus any prompt swaps."""
        if self.label:
            return self.label
        swaps = ",".join(f"{k}->{v}" for k, v in sorted(self.prompts.items()))
        return f"{self.model} [{swaps}]" if swaps else self.model

    def prompt_for(self, prompt: str) -> str:
        """The prompt name to use for a test that asks for ``prompt``."""
        return self.prompts.get(prompt, prompt)


class Case(Strict):
    """One test case: a prompt, its variables and the expectations on the output."""

    name: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    vars: dict[str, Any] = Field(default_factory=dict)
    data: str | None = Field(
        default=None,
        description="CSV or JSONL file next to the suite: one test per row, columns become `vars`.",
    )
    history: list[Turn] = Field(
        default_factory=list, description="The conversation before the prompt's `user` message."
    )
    assertions: list[AnyAssertion] = Field(alias="assert", min_length=1)
    tags: list[str] = Field(default_factory=list)
    repeat: int | None = Field(default=None, ge=1, le=100)
    pass_threshold: float | None = Field(default=None, ge=0, le=1)
    vary: VaryConfig | None = Field(
        default=None, description="Replaces `defaults.vary` for this test; `{}` turns it off."
    )
    _varied_from: tuple[str, Variation] | None = PrivateAttr(default=None)

    @field_validator("data")
    @classmethod
    def _data_is_read_by_the_loader(cls, data: str | None) -> str | None:
        if data is not None:
            raise ValueError("a table can only be used in a suite file")
        return data

    def conversation(self, prompt: PromptTemplate) -> tuple[Message, ...]:
        """All messages in order; two user messages in a row leave the reply to the model.

        Raises:
            TemplateRenderError: A variable is undefined or a template is invalid.
        """
        *system, question = prompt.render(self.vars)
        turns = [message for turn in self.history for message in turn.render(self.vars)]
        return (*system, *turns, question)

    @property
    def varied_from(self) -> tuple[str, Variation] | None:
        """Name of the original test and the rewrite applied, if this is a variation (FR-53)."""
        return self._varied_from

    def variations(self, config: VaryConfig) -> list["Case"]:
        """One copy per rewrite that changes anything; a second identical input proves nothing."""
        kinds = dict.fromkeys(kind for kinds in config.values() for kind in kinds)
        copies = []
        for kind in kinds:
            rewritten = {
                name: vary(self.vars[name], kind)
                for name, wanted in config.items()
                if kind in wanted and isinstance(self.vars.get(name), str)
            }
            if all(self.vars[name] == text for name, text in rewritten.items()):
                continue
            copy = self.model_copy(
                update={
                    "name": f"{self.name} [{kind}]",
                    "vars": {**self.vars, **rewritten},
                    "tags": [*self.tags, f"vary:{kind}"],
                }
            )
            copy._varied_from = (self.name, kind)
            copies.append(copy)
        return copies


class Suite(Strict):
    """A complete, validated test suite."""

    version: Literal[1] = 1
    description: str | None = None
    provider: ProviderConfig = Field(default_factory=ProviderConfig)
    defaults: Defaults = Field(default_factory=Defaults)
    judge: JudgeConfig | None = None
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    prompts: dict[str, PromptTemplate] = Field(min_length=1)
    variants: list[Variant] = Field(default_factory=list)
    tests: list[Case] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        problems = [
            *self._missing_models(),
            *self._unknown_prompts(),
            *self._duplicate_names(),
            *self._missing_services(),
            *self._missing_variables(),
            *self._missing_rubric_variables(),
            *self._unknown_varied_variables(),
            *self._unknown_tools(),
        ]
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def _missing_models(self) -> list[str]:
        if self.variants or self.defaults.model:
            return []
        return ["no model to test: set `defaults.model` or list `variants`"]

    def _unknown_prompts(self) -> list[str]:
        problems = [
            f"tests[{i}] uses unknown prompt {case.prompt!r}"
            for i, case in enumerate(self.tests)
            if case.prompt not in self.prompts
        ]
        for i, variant in enumerate(self.variants):
            problems += [
                f"variants[{i}].prompts maps to unknown prompt {target!r}"
                for target in variant.prompts.values()
                if target not in self.prompts
            ]
        return problems

    def _duplicate_names(self) -> list[str]:
        problems = [
            f"duplicate test name {name!r}"
            for name, n in Counter(c.name for c in self.cases()).items()
            if n > 1
        ]
        problems += [
            f"duplicate variant {name!r} (give variants distinct `label`s)"
            for name, n in Counter(v.name for v in self.variants).items()
            if n > 1
        ]
        return problems

    def _missing_services(self) -> list[str]:
        uses_judge = any(a.requires_judge for c in self.tests for a in c.assertions)
        if uses_judge and self.judge is None:
            return ["`judge` assertions need a `judge:` section with a model"]
        return []

    def _prompts_used_by(self, case: Case) -> list[str]:
        return sorted({v.prompt_for(case.prompt) for v in self.effective_variants()})

    def _missing_variables(self) -> list[str]:
        problems = []
        for i, case in enumerate(self.tests):
            turns = {name for turn in case.history for name in turn.variables()}
            for prompt_name in self._prompts_used_by(case):
                template = self.prompts.get(prompt_name)
                if template is None:
                    continue  # reported by _unknown_prompts
                missing = template.variables() | turns
                missing -= set(case.vars)
                if missing:
                    problems.append(
                        f"tests[{i}] ({case.name!r}) is missing vars for prompt "
                        f"{prompt_name!r}: {', '.join(sorted(missing))}"
                    )
        return problems

    def _missing_rubric_variables(self) -> list[str]:
        return [
            f"tests[{i}] ({case.name!r}) is missing vars for assert[{n}]: "
            f"{', '.join(sorted(missing))}"
            for i, case in enumerate(self.tests)
            for n, assertion in enumerate(case.assertions)
            if (missing := assertion.template_variables() - set(case.vars))
        ]

    def _unknown_varied_variables(self) -> list[str]:
        problems = [
            f"tests[{i}].vary: {name!r} is not a text variable of this test"
            for i, case in enumerate(self.tests)
            for name in case.vary or {}
            if not isinstance(case.vars.get(name), str)
        ]
        known = {name for c in self.tests for name, v in c.vars.items() if isinstance(v, str)}
        problems += [
            f"defaults.vary: no test has a text variable {name!r}"
            for name in self.defaults.vary
            if name not in known
        ]
        return problems

    def _unknown_tools(self) -> list[str]:
        problems = []
        for i, case in enumerate(self.tests):
            expected = {a.name for a in case.assertions if isinstance(a, CallsTool) and a.name}
            for prompt_name in sorted(
                {v.prompt_for(case.prompt) for v in self.effective_variants()}
            ):
                prompt = self.prompts.get(prompt_name)
                offered = {t.name for t in prompt.tools} if prompt else expected
                problems += [
                    f"tests[{i}] ({case.name!r}) expects tool {name!r}, which prompt "
                    f"{prompt_name!r} does not offer"
                    for name in sorted(expected - offered)
                ]
        return problems

    def cases(self) -> list[Case]:
        """Every test, each followed by its variations (FR-53)."""
        found = []
        for case in self.tests:
            config = self.defaults.vary if case.vary is None else case.vary
            found += [case, *case.variations(config)]
        return found

    def effective_variants(self) -> list[Variant]:
        """The variants to run; a single default-model variant when none are listed."""
        if self.variants:
            return list(self.variants)
        if self.defaults.model is None:
            return []
        return [Variant(model=self.defaults.model)]

    def models_in_use(self) -> list[str]:
        """Every model the run will call, including judge and embedding models, deduplicated."""
        models = [v.model for v in self.effective_variants()]
        assertions = [a for c in self.tests for a in c.assertions]
        if self.judge and any(a.requires_judge for a in assertions):
            models.append(self.judge.model)
        if any(a.requires_embedder for a in assertions):
            models.append(self.embedding.model)
        return list(dict.fromkeys(models))

    def select(
        self,
        *,
        tags: set[str] | None = None,
        name_contains: str | None = None,
        names: set[str] | None = None,
    ) -> list[Case]:
        """Test cases matching any of ``tags``, containing ``name_contains`` and in ``names``."""
        selected = [c for c in self.cases() if names is None or c.name in names]
        if tags:
            selected = [c for c in selected if tags & set(c.tags)]
        if name_contains:
            needle = name_contains.casefold()
            selected = [c for c in selected if needle in c.name.casefold()]
        return selected
