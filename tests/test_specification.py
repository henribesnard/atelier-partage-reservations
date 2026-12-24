from pathlib import Path
import re


SPECIFICATION = Path(__file__).parents[1] / "spec" / "SPECIFICATION.md"


def test_specification_is_present() -> None:
    assert SPECIFICATION.is_file()
    assert SPECIFICATION.stat().st_size > 0


def test_acceptance_criterion_identifiers_are_unique() -> None:
    text = SPECIFICATION.read_text(encoding="utf-8")
    criteria = re.findall(r"\bAC-\d{2}\b", text)

    assert criteria
    assert len(criteria) == len(set(criteria))
