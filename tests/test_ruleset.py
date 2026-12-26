import json
from pathlib import Path

import pytest

from hyperrules import Rule, RuleSet, field, load_dir, save_rule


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


ALWAYS = {"combinator": "and", "conditions": []}


def test_a_rule_that_always_applies_says_so(tmp_path: Path) -> None:
    _write(tmp_path / "always.json", {"name": "always", "when": ALWAYS, "text": "ALWAYS"})
    assert RuleSet.load_dir(tmp_path).concat({}, key="text") == "ALWAYS"


@pytest.mark.parametrize("rule", [{"text": "X"}, {"wen": _leaf("team", "=", "billing"), "text": "X"}, {"when": None, "text": "X"}])
def test_a_rule_without_its_condition_is_refused_by_name(tmp_path: Path, rule: dict) -> None:
    _write(tmp_path / "a.json", {"when": ALWAYS, "text": "A"})
    _write(tmp_path / "broken.json", rule)
    with pytest.raises(ValueError, match=r"broken\.json.*'when'"):
        load_dir(tmp_path)
    with pytest.raises(ValueError, match=r"broken\.json.*'when'"):
        RuleSet.load_dir(tmp_path)
    with pytest.raises(ValueError, match=r"rules\[1\].*'when'"):
        RuleSet([{"when": ALWAYS}, rule])


def test_a_mistyped_when_key_is_refused(tmp_path: Path) -> None:
    _write(tmp_path / "rule.json", {"when": ALWAYS, "text": "X"})
    with pytest.raises(ValueError, match="'wen'"):
        RuleSet.load_dir(tmp_path, when_key="wen")


def test_a_custom_when_key_is_read(tmp_path: Path) -> None:
    _write(tmp_path / "rule.json", {"if": _leaf("team", "=", "billing"), "text": "X"})
    rules = RuleSet.load_dir(tmp_path, when_key="if")
    assert rules.concat({"team": "billing"}, key="text") == "X"
    assert rules.concat({"team": "support"}, key="text") == ""


def test_a_rule_file_that_is_no_object_is_refused(tmp_path: Path) -> None:
    (tmp_path / "list.json").write_text(json.dumps([{"when": ALWAYS}]), encoding="utf-8")
    with pytest.raises(TypeError, match=r"list\.json"):
        load_dir(tmp_path)


def test_a_missing_rules_folder_is_refused_and_an_empty_one_holds_no_rules(tmp_path: Path) -> None:
    for load in (load_dir, RuleSet.load_dir):
        with pytest.raises(FileNotFoundError, match="does-not-exist"):
            load(tmp_path / "does-not-exist")
    assert load_dir(tmp_path) == []


def test_a_file_given_as_the_rules_folder_is_refused(tmp_path: Path) -> None:
    _write(tmp_path / "rule.json", {"when": ALWAYS})
    with pytest.raises(NotADirectoryError):
        load_dir(tmp_path / "rule.json")


TEAM = field.select(["support", "billing"], name="team")
SUPPORT = Rule(when=TEAM.eq("support"), then="SUPPORT", name="support")


def test_rule_objects_and_dicts_are_read_alike() -> None:
    rules = RuleSet([SUPPORT, {"when": TEAM.eq("billing").to_dict(), "then": "BILLING", "name": "billing"}])
    assert rules.first({"team": "support"}) == SUPPORT.to_dict()
    assert rules.first({"team": "billing"})["name"] == "billing"
    assert rules.first({"team": "legal"}) is None
    assert RuleSet([SUPPORT, SUPPORT]).concat({"team": "support"}, key="then") == "SUPPORT\n\nSUPPORT"


def test_a_rule_object_is_read_under_a_custom_when_key() -> None:
    rules = RuleSet([SUPPORT], when_key="if")
    assert rules.first({"team": "support"}) == {"if": SUPPORT.when.to_dict(), "then": "SUPPORT", "name": "support"}
    assert rules.first({"team": "billing"}) is None


def test_a_rule_object_of_another_library_is_read_by_its_shape() -> None:
    class OtherRule:
        when = SUPPORT.when
        then = "SUPPORT"

        def to_dict(self) -> dict:
            return {"when": self.when.to_dict(), "then": self.then}

    assert RuleSet([OtherRule()]).concat({"team": "support"}, key="then") == "SUPPORT"


@pytest.mark.parametrize("rule", [3, "rule", None, SUPPORT.when])
def test_what_is_no_rule_is_refused_by_its_place(rule) -> None:
    with pytest.raises(TypeError, match=r"rules\[1\]"):
        RuleSet([SUPPORT, rule])


def test_a_rule_object_without_a_condition_is_refused() -> None:
    with pytest.raises(TypeError):
        RuleSet([Rule(when=None, then="X")])


def test_a_folder_holds_json_and_markdown_rules_in_filename_order(tmp_path: Path) -> None:
    save_rule(Rule(when=TEAM.is_in(["support"]), then="B"), tmp_path / "b.md")
    _write(tmp_path / "a.json", {"when": ALWAYS, "then": "A"})
    _write(tmp_path / "c.json", {"when": ALWAYS, "then": "C"})
    (tmp_path / "notes.txt").write_text("not a rule", encoding="utf-8")
    rules = RuleSet.load_dir(tmp_path)
    assert rules.concat({"team": "support"}, key="then", sep="") == "ABC"
    assert rules.concat({"team": "billing"}, key="then", sep="") == "AC"
    assert rules.first({"team": "support"}) == {"when": ALWAYS, "then": "A"}
    assert all(isinstance(rule, dict) for rule in load_dir(tmp_path))


def test_a_markdown_rule_is_read_under_a_custom_when_key(tmp_path: Path) -> None:
    save_rule(SUPPORT, tmp_path / "support.md")
    rules = RuleSet.load_dir(tmp_path, when_key="if")
    assert rules.concat({"team": "support"}, key="then") == "SUPPORT"
    assert rules.concat({"team": "billing"}, key="then") == ""


@pytest.mark.parametrize("text", ["# Notes\n", "---\nwen: {}\n---\nX\n", "---\nwhen: {}\nX\n", "---\nwhen: {field: team}\n---\nX\n"])
def test_a_markdown_file_that_is_no_rule_is_refused_by_name(tmp_path: Path, text: str) -> None:
    _write(tmp_path / "a.json", {"when": ALWAYS, "then": "A"})
    (tmp_path / "broken.md").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=r"broken\.md"):
        load_dir(tmp_path)
