"""Tests for evaluate() with structured Leaf/Group types and the 'conditions' key."""

import warnings

import pytest

from hyperrules import And, Group, Leaf, Not, Or, evaluate, field


def test_evaluate_leaf():
    leaf = Leaf("team", "=", "support")
    assert evaluate(leaf, {"team": "support"}) is True
    assert evaluate(leaf, {"team": "billing"}) is False


def test_evaluate_and_group():
    group = And(Leaf("a", "=", 1), Leaf("b", "=", 2))
    assert evaluate(group, {"a": 1, "b": 2}) is True
    assert evaluate(group, {"a": 1, "b": 9}) is False


def test_evaluate_or_group():
    group = Or(Leaf("a", "=", 1), Leaf("b", "=", 2))
    assert evaluate(group, {"a": 1, "b": 9}) is True
    assert evaluate(group, {"a": 9, "b": 9}) is False


def test_evaluate_not_group():
    group = Not(Leaf("a", "=", 1))
    assert evaluate(group, {"a": 2}) is True
    assert evaluate(group, {"a": 1}) is False


def test_evaluate_nested_structured():
    condition = And(
        Leaf("doc_category", "in", ["release_note"]),
        Or(Leaf("document_team", "=", "support"), Leaf("vision_page_presence", "is", True)),
    )
    assert evaluate(condition, {"doc_category": ["release_note"], "document_team": "support"}) is True
    assert evaluate(condition, {"doc_category": ["release_note"], "document_team": "billing", "vision_page_presence": True}) is True
    assert evaluate(condition, {"doc_category": ["release_note"], "document_team": "billing", "vision_page_presence": False}) is False


def test_evaluate_dict_with_conditions_key():
    tree = {"combinator": "and", "conditions": [
        {"field": "a", "operator": "=", "value": 1},
    ]}
    assert evaluate(tree, {"a": 1}) is True


def test_evaluate_dict_with_rules_key_emits_deprecation():
    tree = {"combinator": "and", "rules": [
        {"field": "a", "operator": "=", "value": 1},
    ]}
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        assert evaluate(tree, {"a": 1}) is True
        assert any(issubclass(warning.category, DeprecationWarning) for warning in w)


def test_evaluate_dict_with_both_keys_raises():
    tree = {"combinator": "and", "conditions": [], "rules": []}
    with pytest.raises(ValueError, match="ambiguous"):
        evaluate(tree, {})


def test_evaluate_contains_operator():
    assert evaluate(Leaf("title", "contains", "release"), {"title": "release note info"}) is True
    assert evaluate(Leaf("title", "contains", "release"), {"title": "catalog"}) is False


def test_evaluate_contains_missing_field():
    assert evaluate(Leaf("title", "contains", "release"), {}) is False


def test_builder_to_evaluate_roundtrip():
    tag = field.multi_select(["release", "catalog"], name="doc_category")
    team = field.select(["support", "billing"], name="document_team")

    condition = tag.is_in(["release"]) & team.eq("support")
    assert evaluate(condition, {"doc_category": ["release"], "document_team": "support"}) is True
    assert evaluate(condition, {"doc_category": ["release"], "document_team": "billing"}) is False


def test_missing_field_is_falsy():
    assert evaluate(Leaf("x", "is", True), {}) is False
    assert evaluate(Leaf("x", "is", False), {}) is True
    assert evaluate(Leaf("x", ">", 5), {}) is False
    assert evaluate(Leaf("x", "<", 5), {}) is False
    assert evaluate(Leaf("x", "=", 5), {}) is False
