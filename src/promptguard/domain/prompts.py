"""What is sent to the model: prompt templates, earlier turns and tools (FR-06, FR-57, FR-58)."""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from promptguard.domain.ports import Message
from promptguard.domain.templating import render as render_template
from promptguard.domain.templating import required_variables


class Strict(BaseModel):
    """Base of everything in a suite file: unknown keys are errors."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


def _allow_file_reference(schema: dict[str, Any]) -> None:
    """Document the ``{file: path}`` form, which the loader resolves before validation (FR-09)."""
    text = {k: schema.pop(k) for k in ("type", "minLength", "anyOf") if k in schema}
    options = text.pop("anyOf", [text])
    reference = {
        "type": "object",
        "properties": {"file": {"type": "string", "minLength": 1}},
        "required": ["file"],
        "additionalProperties": False,
    }
    schema["anyOf"] = [*options, reference]


class Tool(Strict):
    """A function offered to the model; PromptGuard checks the call but never runs it (FR-58)."""

    name: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    description: str = ""
    parameters: dict[str, Any] = Field(
        default_factory=lambda: {"type": "object", "properties": {}},
        description="JSON Schema of the arguments.",
    )


class PromptTemplate(Strict):
    """A named prompt with optional system message (FR-06, FR-08)."""

    system: str | None = Field(default=None, json_schema_extra=_allow_file_reference)
    user: str = Field(min_length=1, json_schema_extra=_allow_file_reference)
    tools: list[Tool] = Field(default_factory=list)

    def variables(self) -> set[str]:
        """Names of all template variables used by this prompt."""
        found = required_variables(self.user)
        if self.system:
            found |= required_variables(self.system)
        return found

    def render(self, variables: Mapping[str, Any]) -> tuple[Message, ...]:
        """Render the prompt into chat messages.

        Raises:
            TemplateRenderError: A variable is undefined or the template is invalid.
        """
        user = Message("user", render_template(self.user, variables))
        if self.system:
            return (Message("system", render_template(self.system, variables)), user)
        return (user,)


class Turn(Strict):
    """An earlier exchange of the conversation (FR-57)."""

    user: str = Field(min_length=1)
    assistant: str | None = Field(
        default=None, description="The reply. Leave it out to let the tested model answer."
    )

    def variables(self) -> set[str]:
        """Names of all template variables used in this exchange."""
        return required_variables(self.user) | required_variables(self.assistant or "")

    def render(self, variables: Mapping[str, Any]) -> tuple[Message, ...]:
        """The user's message and, if given, the reply."""
        user = Message("user", render_template(self.user, variables))
        if self.assistant is None:
            return (user,)
        return (user, Message("assistant", render_template(self.assistant, variables)))
