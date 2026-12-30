"""A key of meta.json that an app cannot look up is a key it will get wrong."""
import re

from qa import ROOT
from qa.common import validate

DOC = (ROOT / "docs/CONVENTIONS.md").read_text()


def test_every_key_the_validator_accepts_is_described():
    named = {word for span in re.findall(r"`([^`\n]+)`", re.sub(r"(?ms)^```.*?^```", "", DOC)) for word in re.findall(r"[A-Za-z_0-9-]+", span)}
    keys = validate.META | validate.SLICES | set().union(*validate.INNER.values()) | set(validate.INNER)
    assert sorted(keys - named - {"font"}) == []


def test_the_shipped_meta_files_have_no_other_key():
    problems = []
    validate.check_keys(problems)
    assert problems == []
