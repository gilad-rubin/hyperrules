import pytest

from hyperrules import matches as evaluate


def test_leaf_equality_matches_context():
    tree = {"field": "team", "operator": "=", "value": "support"}
    assert evaluate(tree, {"team": "support"}) is True
    assert evaluate(tree, {"team": "billing"}) is False


def test_leaf_in_membership_scalar_context():
    tree = {"field": "team", "operator": "in", "value": ["support", "billing"]}
    assert evaluate(tree, {"team": "support"}) is True
    assert evaluate(tree, {"team": "legal"}) is False


def test_leaf_in_membership_list_context_is_set_intersection():
    # doc_category is a list in the context; "in" means the sets intersect.
    tree = {"field": "doc_category", "operator": "in", "value": ["release_note", "catalog"]}
    assert evaluate(tree, {"doc_category": ["release_note"]}) is True
    assert evaluate(tree, {"doc_category": ["other"]}) is False


def test_leaf_is_boolean_coerces_truthiness():
    tree = {"field": "vision_page_presence", "operator": "is", "value": True}
    assert evaluate(tree, {"vision_page_presence": True}) is True
    assert evaluate(tree, {"vision_page_presence": False}) is False
    assert evaluate(tree, {}) is False  # missing field is falsey


def test_and_group_requires_all_children():
    tree = {"combinator": "and", "conditions": [
        {"field": "doc_category", "operator": "in", "value": ["release_note"]},
        {"field": "document_team", "operator": "=", "value": "support"},
    ]}
    assert evaluate(tree, {"doc_category": ["release_note"], "document_team": "support"}) is True
    assert evaluate(tree, {"doc_category": ["release_note"], "document_team": "billing"}) is False


def test_or_group_requires_any_child():
    tree = {"combinator": "or", "conditions": [
        {"field": "document_team", "operator": "=", "value": "support"},
        {"field": "vision_page_presence", "operator": "is", "value": True},
    ]}
    assert evaluate(tree, {"document_team": "billing", "vision_page_presence": True}) is True
    assert evaluate(tree, {"document_team": "billing", "vision_page_presence": False}) is False


def test_not_group_negates_children():
    tree = {"combinator": "not", "conditions": [
        {"field": "document_team", "operator": "=", "value": "support"},
    ]}
    assert evaluate(tree, {"document_team": "billing"}) is True
    assert evaluate(tree, {"document_team": "support"}) is False


def test_nested_groups_compose_a_release_note_shape():
    # tag in [release_note, catalog] AND (team = support OR has-diagram)
    tree = {"combinator": "and", "conditions": [
        {"field": "doc_category", "operator": "in", "value": ["release_note", "catalog"]},
        {"combinator": "or", "conditions": [
            {"field": "document_team", "operator": "=", "value": "support"},
            {"field": "vision_page_presence", "operator": "is", "value": True},
        ]},
    ]}
    support = {"doc_category": ["release_note"], "document_team": "support", "vision_page_presence": False}
    diagram = {"doc_category": ["release_note"], "document_team": "billing", "vision_page_presence": True}
    neither = {"doc_category": ["release_note"], "document_team": "billing", "vision_page_presence": False}
    wrong_tag = {"doc_category": ["other"], "document_team": "support", "vision_page_presence": True}
    assert evaluate(tree, support) is True
    assert evaluate(tree, diagram) is True
    assert evaluate(tree, neither) is False
    assert evaluate(tree, wrong_tag) is False


def test_empty_group_is_true():
    assert evaluate({"combinator": "and", "conditions": []}, {}) is True


def test_comparison_operators_and_none_safety():
    assert evaluate({"field": "n", "operator": "!=", "value": 5}, {"n": 4}) is True
    assert evaluate({"field": "n", "operator": "!=", "value": 5}, {"n": 5}) is False
    assert evaluate({"field": "n", "operator": ">", "value": 10}, {"n": 11}) is True
    assert evaluate({"field": "n", "operator": "<", "value": 10}, {"n": 9}) is True
    assert evaluate({"field": "n", "operator": ">", "value": 10}, {}) is False  # missing → False, not a crash


def test_not_in_operator():
    assert evaluate({"field": "t", "operator": "not_in", "value": ["a", "b"]}, {"t": "c"}) is True
    assert evaluate({"field": "t", "operator": "not_in", "value": ["a", "b"]}, {"t": "a"}) is False
    assert evaluate({"field": "t", "operator": "not_in", "value": ["a"]}, {"t": ["b", "c"]}) is True
    assert evaluate({"field": "t", "operator": "not_in", "value": ["a"]}, {"t": ["a", "c"]}) is False
    assert evaluate({"field": "t", "operator": "not_in", "value": ["a"]}, {}) is False


def test_group_missing_conditions_key_raises():
    with pytest.raises(ValueError, match="missing"):
        evaluate({"combinator": "and"}, {})


def test_unknown_operator_raises_value_error():
    with pytest.raises(ValueError):
        evaluate({"field": "x", "operator": "wat", "value": 1}, {"x": 1})
