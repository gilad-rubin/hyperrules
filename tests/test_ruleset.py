import json
from pathlib import Path

from hyperrules import RuleSet, load_dir


def _write(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj), encoding="utf-8")


def _leaf(field: str, operator: str, value) -> dict:
    return {"combinator": "and", "conditions": [{"field": field, "operator": operator, "value": value}]}


def test_ruleset_matching_returns_only_matched_rule_dicts(tmp_path: Path) -> None:
    _write(tmp_path / "release.json",
           {"name": "release", "when": _leaf("doc_category", "in", ["release_note"]), "text": "RELEASE"})
    _write(tmp_path / "billing.json",
           {"name": "billing", "when": _leaf("selected_team", "=", "billing"), "text": "BILLING"})

    rules = RuleSet.load_dir(tmp_path)
    matched = rules.matching({"doc_category": ["release_note"], "selected_team": "support"})

    assert [r["name"] for r in matched] == ["release"]


def test_concat_joins_matched_payload_text(tmp_path: Path) -> None:
    _write(tmp_path / "release.json",
           {"name": "release", "when": _leaf("doc_category", "in", ["release_note"]), "text": "RELEASE"})
    _write(tmp_path / "billing.json",
           {"name": "billing", "when": _leaf("selected_team", "=", "billing"), "text": "BILLING"})

    rules = RuleSet.load_dir(tmp_path)
    both = rules.concat({"doc_category": ["release_note"], "selected_team": "billing"}, key="text")
    none = rules.concat({"doc_category": ["other"], "selected_team": "support"}, key="text")

    assert both == "BILLING\n\nRELEASE"  # filename-sorted: billing.json before release.json
    assert none == ""


def test_first_returns_first_match_or_none(tmp_path: Path) -> None:
    _write(tmp_path / "billing.json",
           {"name": "billing", "when": _leaf("selected_team", "=", "billing"), "then": "X"})

    rules = RuleSet.load_dir(tmp_path)
    assert rules.first({"selected_team": "billing"})["name"] == "billing"
    assert rules.first({"selected_team": "support"}) is None


def test_rule_without_when_always_matches(tmp_path: Path) -> None:
    _write(tmp_path / "always.json", {"name": "always", "text": "ALWAYS"})
    rules = RuleSet.load_dir(tmp_path)
    assert rules.concat({}, key="text") == "ALWAYS"


def test_load_dir_missing_dir_returns_empty(tmp_path: Path) -> None:
    assert load_dir(tmp_path / "does-not-exist") == []
