import pytest

from hyperrules import field, validate


def test_valid_tree_has_no_errors():
    tree = {"combinator": "and", "conditions": [
        {"field": "doc_category", "operator": "in", "value": ["release_note"]},
    ]}
    assert validate(tree) == []


def test_unknown_operator_is_reported():
    errors = validate({"field": "x", "operator": "wat", "value": 1})
    assert errors and any("operator" in e for e in errors)


def test_leaf_missing_field_is_reported():
    assert any("field" in e for e in validate({"operator": "=", "value": 1}))


def test_group_with_unknown_combinator_is_reported():
    assert any("combinator" in e for e in validate({"combinator": "xor", "conditions": []}))


def test_group_missing_conditions_list_is_reported():
    assert any("conditions" in e for e in validate({"combinator": "and"}))


def test_errors_surface_from_nested_children_with_path():
    tree = {"combinator": "and", "conditions": [
        {"field": "ok", "operator": "=", "value": 1},
        {"combinator": "or", "conditions": [{"field": "n", "operator": "wat", "value": 2}]},
    ]}
    assert any("conditions[1].conditions[0]" in e for e in validate(tree))


TIER = field.select([1, 2], name="tier")
FLAG = field.select([True, False], name="flag")
MIXED = field.select(["auto", 0, None], name="mixed")
LEVELS = field.multi_select([1, 2], name="levels")
TEAM = field.select(["support", "billing"], name="team")
PAGES = field.int(name="pages")
AUTHOR = field.text(name="author")
ACTIVE = field.bool(name="active")
FIELDS = [TIER, FLAG, MIXED, LEVELS, TEAM, PAGES, AUTHOR, ACTIVE]


@pytest.mark.parametrize(
    "condition",
    [
        TIER.eq(1),
        TIER.is_in([1, 2]),
        LEVELS.not_in([2]),
        FLAG.eq(True),
        FLAG.neq(False),
        MIXED.eq("auto"),
        MIXED.eq(0),
        MIXED.eq(None),
        TEAM.eq("support"),
        TIER.eq(PAGES),
        TIER.is_in(LEVELS),
        FLAG.eq(ACTIVE),
        MIXED.eq(AUTHOR),
        MIXED.eq(PAGES),
        TEAM.eq(AUTHOR),
    ],
    ids=str,
)
def test_a_select_takes_its_options_and_fields_of_their_kind(condition):
    assert validate(condition, fields=FIELDS) == []
    assert validate(condition.to_dict(), fields=[spec.to_dict() for spec in FIELDS]) == []


@pytest.mark.parametrize(
    ("condition", "problem"),
    [
        (TIER.eq(3), "when: 3 is not one of 'tier''s options (1, 2)"),
        (TIER.eq("1"), "when: '1' is not one of 'tier''s options (1, 2)"),
        (TIER.eq(True), "when: True is not one of 'tier''s options (1, 2)"),
        (LEVELS.is_in([1, True]), "when: True is not one of 'levels''s options (1, 2)"),
        (FLAG.eq(1), "when: 1 is not one of 'flag''s options (True, False)"),
        (FLAG.eq(0), "when: 0 is not one of 'flag''s options (True, False)"),
        (MIXED.eq(False), "when: False is not one of 'mixed''s options (auto, 0, None)"),
        (TEAM.eq(["support"]), "when: ['support'] is not one of 'team''s options (support, billing)"),
        (TIER.eq(AUTHOR), "when: 'tier' (select) cannot be compared with 'author' (text)"),
        (TIER.eq(FLAG), "when: 'tier' (select) cannot be compared with 'flag' (select)"),
        (TEAM.eq(PAGES), "when: 'team' (select) cannot be compared with 'pages' (int)"),
        (PAGES.eq(True), "when: 'pages' (int) cannot take True"),
    ],
    ids=str,
)
def test_a_select_refuses_what_its_options_do_not_hold(condition, problem):
    assert validate(condition, fields=FIELDS) == [problem]


def test_a_field_without_a_name_is_refused_as_a_vocabulary():
    with pytest.raises(ValueError, match="name"):
        validate(TIER.eq(1), fields=[field.text()])
