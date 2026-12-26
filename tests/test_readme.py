import json
import re
from pathlib import Path

from hyperrules import validate

README = Path(__file__).parents[1] / "README.md"


def test_the_readme_examples_run_in_order(tmp_path, monkeypatch):
    rule = {"when": {"field": "doc_category", "operator": "in", "value": ["release_note"]}, "text": "RELEASE"}
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "release.json").write_text(json.dumps(rule), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    names: dict = {}
    for block in re.findall(r"^```python\n(.*?)^```", README.read_text(encoding="utf-8"), re.M | re.S):
        exec(block, names)
    assert names["text"] == "RELEASE"
    assert validate(names["global_or_own"], fields=[names["region"], names["user_region"]]) == []
