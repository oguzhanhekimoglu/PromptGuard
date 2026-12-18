"""Prompt templating with strict variables (FR-06, FR-07).

Templates are rendered in a Jinja2 sandbox. Test variables are passed in as data and are never
compiled as templates themselves, so a variable value cannot inject template code.
"""

from collections.abc import Mapping
from typing import Any

from jinja2 import StrictUndefined, TemplateError, TemplateSyntaxError, meta
from jinja2.sandbox import SandboxedEnvironment

from promptguard.errors import TemplateRenderError

_ENV = SandboxedEnvironment(
    undefined=StrictUndefined,
    autoescape=False,  # prompts are plain text sent to a model, never rendered as HTML
    keep_trailing_newline=False,
)


def required_variables(template: str) -> set[str]:
    """Return the names of all variables a template references.

    Raises:
        TemplateRenderError: The template has a syntax error.
    """
    try:
        ast = _ENV.parse(template)
    except TemplateSyntaxError as exc:
        raise TemplateRenderError(
            f"Template syntax error on line {exc.lineno}: {exc.message}"
        ) from exc
    return set(meta.find_undeclared_variables(ast))


def render(template: str, variables: Mapping[str, Any]) -> str:
    """Render ``template`` with ``variables``.

    Raises:
        TemplateRenderError: The template is invalid or references an undefined variable.
    """
    missing = required_variables(template) - set(variables)
    if missing:
        raise TemplateRenderError(
            f"Undefined template variable(s): {', '.join(sorted(missing))}",
            hint="Add them under `vars:` in the test case.",
        )
    try:
        return _ENV.from_string(template).render(**variables).strip()
    except TemplateError as exc:  # missing attribute, sandbox violation, runtime error, ...
        raise TemplateRenderError(f"Template rendering failed: {exc.message}") from exc
