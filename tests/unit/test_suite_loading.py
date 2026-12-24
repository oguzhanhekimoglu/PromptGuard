"""Suite model and loader (FR-01..FR-05, FR-07, FR-26, NFR-14)."""

from pathlib import Path

import pytest
import yaml

from promptguard.domain.assertions.text import Contains
from promptguard.domain.models import Suite, Variant
from promptguard.domain.prompts import PromptTemplate
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import format_location, load_suite, parse_suite


def _suite(minimal_suite_yaml: str, **patch: object) -> str:
    data = yaml.safe_load(minimal_suite_yaml)
    data.update(patch)
    return yaml.safe_dump(data, allow_unicode=True)


def _issues(text: str) -> list[str]:
    with pytest.raises(ConfigError) as info:
        parse_suite(text)
    return info.value.issues


@pytest.mark.req("FR-01")
class TestValidSuite:
    def test_parses_minimal_suite(self, minimal_suite_yaml: str) -> None:
        suite = parse_suite(minimal_suite_yaml)

        assert suite.defaults.model == "llama3.1:8b"
        assert suite.provider.base_url == "http://localhost:11434"
        (case,) = suite.tests
        assert isinstance(case.assertions[0], Contains)

    def test_load_from_file(self, tmp_path: Path, minimal_suite_yaml: str) -> None:
        path = tmp_path / "suite.yaml"
        path.write_text(minimal_suite_yaml, encoding="utf-8")

        assert load_suite(path).tests[0].name == "greets by name"

    def test_utf8_content(self, tmp_path: Path, minimal_suite_yaml: str) -> None:
        path = tmp_path / "suite.yaml"
        path.write_text(minimal_suite_yaml.replace("Ada", "Ayşe Işık"), encoding="utf-8")

        assert load_suite(path).tests[0].vars["name"] == "Ayşe Işık"

    @pytest.mark.req("FR-04")
    def test_effective_variant_defaults_to_default_model(self, minimal_suite_yaml: str) -> None:
        (variant,) = parse_suite(minimal_suite_yaml).effective_variants()

        assert variant.model == "llama3.1:8b"
        assert variant.name == "llama3.1:8b"


@pytest.mark.req("FR-02")
class TestValidationErrors:
    def test_acceptance_typo_in_assertion_type(self, minimal_suite_yaml: str) -> None:
        """SRS acceptance criterion of FR-02: path of the field and the valid types are shown."""
        issues = _issues(minimal_suite_yaml.replace("type: contains", "type: contans"))

        assert len(issues) == 1
        assert issues[0].startswith("tests[0].assert[0]")
        assert "'contans'" in issues[0]
        assert "'contains'" in issues[0]
        assert "'json_schema'" in issues[0]

    def test_unknown_field_is_rejected(self, minimal_suite_yaml: str) -> None:
        issues = _issues(minimal_suite_yaml.replace("vars:", "varz:"))

        assert any("tests[0].varz" in i for i in issues)

    def test_wrong_type(self, minimal_suite_yaml: str) -> None:
        issues = _issues(_suite(minimal_suite_yaml, defaults={"model": "m", "repeat": 0}))

        assert any(i.startswith("defaults.repeat") for i in issues)

    def test_message_counts_problems(self, minimal_suite_yaml: str) -> None:
        with pytest.raises(ConfigError, match=r"invalid suite \(1 problem\)"):
            parse_suite(minimal_suite_yaml.replace("type: contains", "type: nope"))

    def test_invalid_yaml_reports_line(self) -> None:
        with pytest.raises(ConfigError, match=r"invalid YAML \(line 2"):
            parse_suite("a: 1\n b: [")

    @pytest.mark.parametrize("text", ["", "- a\n- b", "just a string"])
    def test_non_mapping_document(self, text: str) -> None:
        with pytest.raises(ConfigError, match="must be a YAML mapping"):
            parse_suite(text)

    def test_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigError, match="File not found"):
            load_suite(tmp_path / "missing.yaml")

    def test_unreadable_file(self, tmp_path: Path) -> None:
        path = tmp_path / "binary.yaml"
        path.write_bytes(b"\xff\xfe\x00")

        with pytest.raises(ConfigError, match="Cannot read"):
            load_suite(path)


@pytest.mark.req("FR-02")
class TestConsistencyChecks:
    def test_no_model(self, minimal_suite_yaml: str) -> None:
        issues = _issues(_suite(minimal_suite_yaml, defaults={}))

        assert any("no model to test" in i for i in issues)

    def test_unknown_prompt(self, minimal_suite_yaml: str) -> None:
        issues = _issues(minimal_suite_yaml.replace("prompt: greet", "prompt: gret"))

        assert any("unknown prompt 'gret'" in i for i in issues)

    def test_duplicate_test_names(self, minimal_suite_yaml: str) -> None:
        data = yaml.safe_load(minimal_suite_yaml)
        data["tests"].append(data["tests"][0])

        issues = _issues(yaml.safe_dump(data))

        assert any("duplicate test name" in i for i in issues)

    def test_judge_without_judge_model(self, minimal_suite_yaml: str) -> None:
        text = minimal_suite_yaml.replace(
            "      - type: contains\n        value: Ada",
            "      - type: judge\n        rubric: friendly",
        )

        issues = _issues(text)

        assert any("`judge:` section" in i for i in issues)

    def test_several_problems_reported_together(self, minimal_suite_yaml: str) -> None:
        text = _suite(minimal_suite_yaml, defaults={}).replace("prompt: greet", "prompt: x")

        assert len(_issues(text)) >= 2

    @pytest.mark.req("FR-07")
    def test_missing_template_variable_detected_at_load_time(self, minimal_suite_yaml: str) -> None:
        issues = _issues(minimal_suite_yaml.replace("vars: { name: Ada }", "vars: {}"))

        assert any("missing vars for prompt 'greet': name" in i for i in issues)

    @pytest.mark.req("FR-07")
    @pytest.mark.req("FR-08")
    def test_system_prompt_variables_are_checked(self) -> None:
        template = PromptTemplate(system="You speak {{ lang }}.", user="Hi {{ name }}")

        assert template.variables() == {"lang", "name"}


@pytest.mark.req("FR-26")
class TestVariants:
    def _matrix(self, minimal_suite_yaml: str) -> Suite:
        data = yaml.safe_load(minimal_suite_yaml)
        data["prompts"]["greet_v2"] = {"user": "Greet {{ name }} warmly."}
        data["variants"] = [
            {"model": "llama3.1:8b"},
            {"model": "llama3.2:1b"},
            {"model": "llama3.1:8b", "prompts": {"greet": "greet_v2"}},
        ]
        return parse_suite(yaml.safe_dump(data))

    def test_variant_names(self, minimal_suite_yaml: str) -> None:
        names = [v.name for v in self._matrix(minimal_suite_yaml).effective_variants()]

        assert names == ["llama3.1:8b", "llama3.2:1b", "llama3.1:8b [greet->greet_v2]"]

    def test_prompt_swap(self) -> None:
        variant = Variant(model="m", prompts={"a": "b"})

        assert variant.prompt_for("a") == "b"
        assert variant.prompt_for("c") == "c"

    def test_label_wins(self) -> None:
        assert Variant(model="m", label="small").name == "small"

    def test_duplicate_variants_rejected(self, minimal_suite_yaml: str) -> None:
        text = _suite(minimal_suite_yaml, variants=[{"model": "a"}, {"model": "a"}])

        assert any("duplicate variant" in i for i in _issues(text))

    def test_swap_to_unknown_prompt_rejected(self, minimal_suite_yaml: str) -> None:
        text = _suite(minimal_suite_yaml, variants=[{"model": "a", "prompts": {"greet": "nope"}}])

        assert any("variants[0].prompts maps to unknown prompt 'nope'" in i for i in _issues(text))

    def test_models_in_use_includes_judge_and_embedding(self, minimal_suite_yaml: str) -> None:
        data = yaml.safe_load(minimal_suite_yaml)
        data["judge"] = {"model": "qwen2.5:14b"}
        data["tests"][0]["assert"] += [
            {"type": "judge", "rubric": "nice"},
            {"type": "similar", "value": "Hello Ada"},
        ]

        suite = parse_suite(yaml.safe_dump(data))

        assert suite.models_in_use() == ["llama3.1:8b", "qwen2.5:14b", "bge-m3"]

    def test_models_in_use_skips_unused_services(self, minimal_suite_yaml: str) -> None:
        suite = parse_suite(_suite(minimal_suite_yaml, judge={"model": "qwen2.5:14b"}))

        assert suite.models_in_use() == ["llama3.1:8b"]


@pytest.mark.req("FR-05")
class TestSelection:
    def _suite(self, minimal_suite_yaml: str) -> Suite:
        data = yaml.safe_load(minimal_suite_yaml)
        base = data["tests"][0]
        data["tests"] = [
            {**base, "name": "Smoke greeting", "tags": ["smoke"]},
            {**base, "name": "Formal greeting", "tags": ["formal"]},
            {**base, "name": "Casual chat", "tags": ["smoke", "casual"]},
        ]
        return parse_suite(yaml.safe_dump(data))

    def test_by_tag(self, minimal_suite_yaml: str) -> None:
        names = [c.name for c in self._suite(minimal_suite_yaml).select(tags={"smoke"})]

        assert names == ["Smoke greeting", "Casual chat"]

    def test_by_name_case_insensitive(self, minimal_suite_yaml: str) -> None:
        names = [c.name for c in self._suite(minimal_suite_yaml).select(name_contains="GREETING")]

        assert names == ["Smoke greeting", "Formal greeting"]

    def test_combined(self, minimal_suite_yaml: str) -> None:
        selected = self._suite(minimal_suite_yaml).select(tags={"smoke"}, name_contains="chat")

        assert [c.name for c in selected] == ["Casual chat"]

    def test_no_filter_returns_all(self, minimal_suite_yaml: str) -> None:
        assert len(self._suite(minimal_suite_yaml).select()) == 3


@pytest.mark.parametrize(
    ("loc", "expected"),
    [
        (("tests", 2, "assert", 0, "type"), "tests[2].assert[0].type"),
        (("defaults", "repeat"), "defaults.repeat"),
        ((), "<root>"),
    ],
)
def test_format_location(loc: tuple[int | str, ...], expected: str) -> None:
    assert format_location(loc) == expected
