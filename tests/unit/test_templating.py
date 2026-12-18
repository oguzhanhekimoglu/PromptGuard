"""Prompt templating (FR-06, FR-07)."""

import pytest

from promptguard.domain.templating import render, required_variables
from promptguard.errors import TemplateRenderError


@pytest.mark.req("FR-06")
def test_renders_variables() -> None:
    assert render("Hello {{ name }}!", {"name": "Ada"}) == "Hello Ada!"


@pytest.mark.req("FR-06")
def test_supports_loops_and_filters() -> None:
    template = "{% for i in items %}{{ i | upper }} {% endfor %}"

    assert render(template, {"items": ["a", "b"]}) == "A B"


@pytest.mark.req("FR-07")
def test_missing_variable_is_reported_before_rendering() -> None:
    with pytest.raises(TemplateRenderError, match="Undefined template variable"):
        render("{{ a }} {{ b }}", {"a": 1})


@pytest.mark.req("FR-07")
def test_missing_attribute_is_reported() -> None:
    with pytest.raises(TemplateRenderError, match="rendering failed"):
        render("{{ user.name }}", {"user": {}})


def test_syntax_error_reports_line() -> None:
    with pytest.raises(TemplateRenderError, match="line 2"):
        required_variables("ok\n{{ broken ")


def test_required_variables() -> None:
    assert required_variables("{{ a }} {% if b %}{{ c.d }}{% endif %}") == {"a", "b", "c"}


def test_variable_values_are_not_evaluated_as_templates() -> None:
    """A value containing template syntax is inserted literally (no template injection)."""
    assert render("{{ x }}", {"x": "{{ 7 * 7 }}"}) == "{{ 7 * 7 }}"


@pytest.mark.req("NFR-14")
def test_sandbox_blocks_unsafe_attribute_access() -> None:
    with pytest.raises(TemplateRenderError, match="unsafe"):
        render("{{ x.__class__.__mro__ }}", {"x": ""})
