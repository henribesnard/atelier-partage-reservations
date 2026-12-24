from pathlib import Path
import re


SPECIFICATION = Path(__file__).parents[1] / "spec" / "SPECIFICATION.md"
AC_DEFINITION = re.compile(r"^- \*\*(AC-\d{2})\*\*", flags=re.MULTILINE)


def defined_criteria(text: str) -> list[str]:
    return AC_DEFINITION.findall(text)


def test_specification_is_present() -> None:
    assert SPECIFICATION.is_file()
    assert SPECIFICATION.stat().st_size > 0


def test_acceptance_criterion_identifiers_are_unique() -> None:
    text = SPECIFICATION.read_text(encoding="utf-8")
    criteria = defined_criteria(text)

    assert criteria
    assert len(criteria) == len(set(criteria))


def test_acceptance_references_are_not_definitions() -> None:
    text = "- **AC-07** — test\n\nPour le détail, voir AC-07."

    assert defined_criteria(text) == ["AC-07"]
