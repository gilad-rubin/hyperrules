import re
import subprocess
import sys
from pathlib import Path

from hyperrules import validate

README = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")


def test_the_first_readme_example_runs_alone_and_prints_the_output_shown(tmp_path):
    example, output = re.search(r"^```python\n(.*?)^```.*?^```text\n(.*?)^```", README, re.M | re.S).groups()
    result = subprocess.run([sys.executable, "-c", example], cwd=tmp_path, capture_output=True, text=True)
    assert (result.stdout, result.stderr) == (output, "")


def test_the_readme_examples_run_in_order(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    names: dict = {}
    for block in re.findall(r"^```python\n(.*?)^```", README, re.M | re.S):
        exec(block, names)
    assert names["text"] == "RELEASE"
    assert names["loaded"].rules == names["rules"].rules
    assert validate(names["global_or_own"], fields=[names["region"], names["user_region"]]) == []
