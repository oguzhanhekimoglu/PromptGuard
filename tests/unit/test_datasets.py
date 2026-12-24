"""Tests from a table: one test per CSV or JSONL row (FR-56)."""

from pathlib import Path

import pytest

from promptguard.domain.assertions.judge import Judge
from promptguard.domain.assertions.text import Equals
from promptguard.domain.models import Suite
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import load_suite, parse_suite

pytestmark = pytest.mark.req("FR-56")

SUITE = """
version: 1
defaults: { model: m }
judge: { model: j }
prompts: { p: { user: "{{ shop }}: {{ ticket }}" } }
tests:
  - name: first
    prompt: p
    vars: { ticket: a, shop: s }
    assert: [{ type: contains, value: a }]
  - name: "NAME"
    prompt: p
    data: FILE
    tags: [table, "{{ expected }}"]
    vars: { shop: shoes }
    assert:
      - { type: equals, value: "{{ expected }}" }
      - { type: judge, rubric: "Answers {{ ticket }}" }
"""


def _load(tmp_path: Path, content: str, *, file: str = "t.csv", name: str = "{{ id }}") -> Suite:
    (tmp_path / file).write_bytes(content.encode("utf-8"))
    suite = tmp_path / "suite.yaml"
    suite.write_text(SUITE.replace("FILE", file).replace("NAME", name), encoding="utf-8")
    return load_suite(suite)


def _problem(tmp_path: Path, content: str, **options: str) -> str:
    with pytest.raises(ConfigError) as error:
        _load(tmp_path, content, **options)
    return "\n".join([error.value.message, *error.value.issues])


def test_every_row_becomes_a_test(tmp_path: Path) -> None:
    suite = _load(
        tmp_path, 'id,ticket,expected\nrefund,"Money, back!",billing\n\ncrash,Oops,tech\n'
    )

    assert [t.name for t in suite.tests] == ["first", "refund", "crash"]
    refund = suite.tests[1]
    assert refund.vars == {
        "shop": "shoes",
        "id": "refund",
        "ticket": "Money, back!",
        "expected": "billing",
    }
    assert refund.tags == ["table", "billing"]
    assert isinstance(refund.assertions[0], Equals)
    assert refund.assertions[0].value == "billing"


def test_rows_are_numbered_when_the_name_has_no_column(tmp_path: Path) -> None:
    suite = _load(tmp_path, "ticket,expected\na,x\nb,y\n", name="ticket")

    assert [t.name for t in suite.tests] == ["first", "ticket #1", "ticket #2"]


def test_excel_files_with_semicolons_and_byte_order_mark(tmp_path: Path) -> None:
    suite = _load(tmp_path, "\ufeffid;ticket;expected\r\n1;Param nerede, söyler misin?;iade\r\n")

    assert suite.tests[1].vars["ticket"] == "Param nerede, söyler misin?"
    assert suite.tests[1].name == "1"


def test_jsonl_keeps_types(tmp_path: Path) -> None:
    suite = _load(
        tmp_path,
        '{"id": "a", "ticket": "x\u2028y", "expected": "1", "n": 3}\n\n',
        file="t.jsonl",
    )

    assert suite.tests[1].vars["n"] == 3
    assert suite.tests[1].vars["ticket"] == "x\u2028y"


def test_table_content_is_never_a_template(tmp_path: Path) -> None:
    hostile = "{{ 7 * 7 }}"
    suite = _load(tmp_path, f"id,ticket,expected\n1,{hostile},{hostile}\n")

    case = suite.tests[1]
    assert isinstance(case.assertions[0], Equals)
    assert case.assertions[0].value == hostile
    assert isinstance(case.assertions[1], Judge)
    assert case.assertions[1].rubric == "Answers {{ ticket }}"  # filled in when the test runs
    assert case.conversation(suite.prompts["p"])[0].content == f"shoes: {hostile}"


@pytest.mark.parametrize(
    ("content", "file", "message"),
    [
        ("id,ticket,expected\n", "t.csv", "tests[1].data: t.csv has no rows"),
        ("", "t.csv", "tests[1].data: t.csv has no rows"),
        ("id,ticket,expected\n1,a\n", "t.csv", "line 2 has 2 cells, the header has 3"),
        ("id,my ticket\n1,a\n", "t.csv", "column name 'my ticket' cannot be used as a variable"),
        ("id,id\n1,a\n", "t.csv", "two columns have the same name"),
        ('id,ticket\n1,"a\n', "t.csv", "unexpected end of data"),
        ("[1]\n", "t.jsonl", "line 1 is not a JSON object"),
        ('{"id": 1}\n{oops\n', "t.jsonl", "line 2 is not valid JSON"),
        ("x", "t.xlsx", "t.xlsx must be a .csv or .jsonl file"),
        ("id,ticket\n1,a\n", "t.csv", "tests[1] (t.csv line 2): Undefined template variable(s)"),
    ],
)
def test_mistakes_name_the_table(tmp_path: Path, content: str, file: str, message: str) -> None:
    assert message in _problem(tmp_path, content, file=file)


def test_problems_point_at_the_row(tmp_path: Path) -> None:
    table = "id,ticket,expected\na,x,y\nb,x,y\n"
    path = tmp_path / "suite.yaml"
    _load(tmp_path, table)
    broken = path.read_text(encoding="utf-8").replace("type: judge", "type: jugde")
    path.write_text(broken, encoding="utf-8")

    with pytest.raises(ConfigError) as error:
        load_suite(path)

    assert [i.split(".assert")[0] for i in error.value.issues] == [
        "tests[1] (t.csv line 2)",
        "tests[1] (t.csv line 3)",
    ]


@pytest.mark.req("NFR-32")
def test_tables_outside_the_suite_folder_are_refused(tmp_path: Path) -> None:
    (tmp_path / "secret.csv").write_text("id,ticket,expected\n1,a,b\n", encoding="utf-8")
    inner = tmp_path / "inner"
    inner.mkdir()
    suite = inner / "suite.yaml"
    suite.write_text(SUITE.replace("FILE", "../secret.csv"), encoding="utf-8")

    with pytest.raises(ConfigError, match="outside the suite folder"):
        load_suite(suite)


def test_a_table_needs_a_suite_file() -> None:
    with pytest.raises(ConfigError) as error:
        parse_suite(SUITE.replace("NAME", "n"))

    assert "a table can only be used in a suite file" in error.value.issues[0]


def test_other_encodings_get_a_hint(tmp_path: Path) -> None:
    _load(tmp_path, "id,ticket,expected\n1,a,b\n")
    (tmp_path / "t.csv").write_bytes("id,ticket,expected\n1,ş,b\n".encode("cp1254"))

    with pytest.raises(ConfigError) as error:
        load_suite(tmp_path / "suite.yaml")

    assert error.value.hint == "Save the file with UTF-8 encoding."
