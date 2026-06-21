"""Tests for matches() with structured Leaf/Group types and the 'conditions' key."""

import warnings
from dataclasses import dataclass
from typing import Any

import pytest

from hyperrules import And, Group, Leaf, Not, Or, evaluate, field, matches


def test_matches_leaf():
    leaf = Leaf("team", "=", "support")
    assert matches(leaf, {"team": "support"}) is True
    assert matches(leaf, {"team": "billing"}) is False


def test_matches_and_group():
    group = And(Leaf("a", "=", 1), Leaf("b", "=", 2))
    assert matches(group, {"a": 1, "b": 2}) is True
    assert matches(group, {"a": 1, "b": 9}) is False


def test_matches_or_group():
    group = Or(Leaf("a", "=", 1), Leaf("b", "=", 2))
    assert matches(group, {"a": 1, "b": 9}) is True
    assert matches(group, {"a": 9, "b": 9}) is False


def test_matches_not_group():
    group = Not(Leaf("a", "=", 1))
    assert matches(group, {"a": 2}) is True
    assert matches(group, {"a": 1}) is False


def test_matches_nested_structured():
    condition = And(
        Leaf("doc_category", "in", ["release_note"]),
        Or(Leaf("document_team", "=", "support"), Leaf("vision_page_presence", "is", True)),
    )
    assert matches(condition, {"doc_category": ["release_note"], "document_team": "support"}) is True
    assert matches(condition, {"doc_category": ["release_note"], "document_team": "billing", "vision_page_presence": True}) is True
    assert matches(condition, {"doc_category": ["release_note"], "document_team": "billing", "vision_page_presence": False}) is False


def test_matches_dict_with_conditions_key():
    tree = {"combinator": "and", "conditions": [
        {"field": "a", "operator": "=", "value": 1},
    ]}
    assert matches(tree, {"a": 1}) is True


def test_matches_dict_with_rules_key_emits_deprecation():
    tree = {"combinator": "and", "rules": [
        {"field": "a", "operator": "=", "value": 1},
    ]}
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        assert matches(tree, {"a": 1}) is True
        assert any("rules" in str(warning.message) for warning in w)


def test_matches_dict_with_both_keys_raises():
    tree = {"combinator": "and", "conditions": [], "rules": []}
    with pytest.raises(ValueError, match="ambiguous"):
        matches(tree, {})


def test_matches_dict_missing_field_key_raises():
    tree = {"combinator_typo": "and", "conditions": []}
    with pytest.raises(TypeError, match="'combinator' or 'field'"):
        matches(tree, {})


def test_matches_contains_operator():
    assert matches(Leaf("title", "contains", "release"), {"title": "release note info"}) is True
    assert matches(Leaf("title", "contains", "release"), {"title": "catalog"}) is False


def test_matches_contains_missing_field():
    assert matches(Leaf("title", "contains", "release"), {}) is False


def test_builder_to_matches_roundtrip():
    tag = field.multi_select(["release", "catalog"], name="doc_category")
    team = field.select(["support", "billing"], name="document_team")

    condition = tag.is_in(["release"]) & team.eq("support")
    assert matches(condition, {"doc_category": ["release"], "document_team": "support"}) is True
    assert matches(condition, {"doc_category": ["release"], "document_team": "billing"}) is False


def test_guard_first_missing_field_returns_false_for_all_operators():
    """Guard-first: missing/absent field -> False for ALL operators, including != and is."""
    assert matches(Leaf("x", "=", 5), {}) is False
    assert matches(Leaf("x", "!=", 5), {}) is False
    assert matches(Leaf("x", "is", True), {}) is False
    assert matches(Leaf("x", "is", False), {}) is False
    assert matches(Leaf("x", ">", 5), {}) is False
    assert matches(Leaf("x", "<", 5), {}) is False
    assert matches(Leaf("x", "in", [1, 2]), {}) is False
    assert matches(Leaf("x", "not_in", [1, 2]), {}) is False
    assert matches(Leaf("x", "contains", "a"), {}) is False


def test_guard_first_none_field_returns_false_for_all_operators():
    """Guard-first: None value -> False for ALL operators."""
    ctx = {"x": None}
    assert matches(Leaf("x", "=", 5), ctx) is False
    assert matches(Leaf("x", "!=", 5), ctx) is False
    assert matches(Leaf("x", "is", True), ctx) is False
    assert matches(Leaf("x", "is", False), ctx) is False
    assert matches(Leaf("x", ">", 5), ctx) is False
    assert matches(Leaf("x", "<", 5), ctx) is False
    assert matches(Leaf("x", "in", [1, 2]), ctx) is False
    assert matches(Leaf("x", "not_in", [1, 2]), ctx) is False
    assert matches(Leaf("x", "contains", "a"), ctx) is False


@dataclass
class CustomLeaf:
    field: str
    operator: str
    value: Any


@dataclass
class CustomGroup:
    combinator: str
    conditions: tuple


def test_matches_duck_typed_leaf():
    """matches() accepts any object with field/operator/value attributes."""
    leaf = CustomLeaf("team", "=", "support")
    assert matches(leaf, {"team": "support"}) is True
    assert matches(leaf, {"team": "billing"}) is False


def test_matches_duck_typed_group():
    """matches() accepts any object with combinator/conditions attributes."""
    group = CustomGroup("and", (CustomLeaf("a", "=", 1), CustomLeaf("b", "=", 2)))
    assert matches(group, {"a": 1, "b": 2}) is True
    assert matches(group, {"a": 1, "b": 9}) is False


def test_matches_rejects_unknown_type():
    with pytest.raises(TypeError, match="expected a condition"):
        matches("not a condition", {})


def test_evaluate_is_deprecated_alias():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = evaluate(Leaf("x", "=", 1), {"x": 1})
        assert result is True
        assert any(issubclass(warning.category, DeprecationWarning) for warning in w)
        assert any("matches" in str(warning.message) for warning in w)
