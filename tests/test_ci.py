from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).parents[1] / ".github" / "workflows"


def _strings(node):
    if isinstance(node, dict):
        node = list(node.values())
    if isinstance(node, list):
        return [text for item in node for text in _strings(item)]
    return [node] if isinstance(node, str) else []


def test_no_workflow_runs_on_a_floating_latest_runner():
    workflows = [*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]
    assert workflows
    floating = {
        path.name: [text for text in _strings(yaml.safe_load(path.read_text(encoding="utf-8"))) if text.endswith("-latest")]
        for path in workflows
    }
    assert not any(floating.values()), floating
