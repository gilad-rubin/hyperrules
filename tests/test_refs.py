"""References: rules that name any declared field and the requesting user's context, checked when saved.

`region = user.region` matches by the requester's own region, a missing value never satisfies a leaf, and an
unknown field, reference or operator, or a value of the wrong type, refuses the rule set by name instead of dropping
the condition.
"""

from __future__ import annotations

import pytest
from hyperrules import Leaf, Not, field, matches, ref, validate, validate_rules
from hyperrules.codecs import condition_to_simple_dict, load_rule, save_rule
from hyperrules.types import Rule

REGIONS = ["North", "South", "Global"]
SOURCES = ["guides", "articles", "reports"]

region = field.select(REGIONS, name="region")
source = field.select(SOURCES, name="source")
pages = field.int(name="pages")
teams = field.multi_select(["support", "billing"], name="teams")
tags = field.multi_text(name="tags")
user_region = field.select(REGIONS, name="user.region")
user_team = field.select(["support", "billing"], name="user.team")
user_teams = field.multi_select(["support", "billing"], name="user.teams")
FIELDS = [region, source, pages, teams, user_region, user_team, user_teams]

OWN_REGION = {"field": "region", "operator": "=", "value": {"ref": "user.region"}}


def doc(**fields):
    return {
        "region": "North",
        "source": "guides",
        "pages": 3,
        "teams": ["support"],
        **fields,
    }


# --- the user's own context -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("context", "expected"),
    [
        ({**doc(), "user": {"region": "North"}}, True),
        ({**doc(), "user": {"region": "South"}}, False),
        ({**doc(), "user.region": "North"}, True),  # a flat dotted key reads the same
        ({**doc(), "user": {"region": None}}, False),  # a user with no region
        ({**doc(), "user": {}}, False),
        (doc(), False),
        (
            {**doc(region=None), "user": {"region": "North"}},
            False,
        ),  # a document with no region
    ],
)
def test_a_rule_on_the_users_own_region_matches_by_the_requesters_context(
    context, expected
):
    assert matches(OWN_REGION, context) is expected


def test_a_missing_reference_never_satisfies_a_leaf_and_not_inverts_it_as_any_leaf():
    no_region = {**doc(), "user": {}}
    assert matches(OWN_REGION, no_region) is False
    assert (
        matches(
            {"field": "region", "operator": "!=", "value": ref("user.region")},
            no_region,
        )
        is False
    )
    assert matches(Not(Leaf(**OWN_REGION)), no_region) is True


def test_a_typed_field_spec_given_as_a_value_is_a_reference_to_it():
    assert region.eq(user_region) == Leaf("region", "=", {"ref": "user.region"})
    assert tags.contains(user_team) == Leaf("tags", "contains", {"ref": "user.team"})
    assert region.is_in(user_teams).value == {"ref": "user.teams"}
    rule = (region.eq(user_region) | region.eq("Global")).then("include")
    assert matches(rule.when, {**doc(region="Global"), "user": {"region": "South"}})
    assert matches(rule.when, {**doc(region="North"), "user": {"region": "North"}})
    assert not matches(
        rule.when, {**doc(region="North"), "user": {"region": "South"}}
    )


# --- any declared field ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("condition", "context", "expected"),
    [
        (source.eq("reports"), doc(source="reports"), True),
        (source.neq("reports"), doc(source="reports"), False),
        (pages.gt(2), doc(pages=3), True),
        (pages.lt(2), doc(pages=3), False),
        (teams.is_in(["billing"]), doc(teams=["support", "billing"]), True),
        (teams.is_in(["billing"]), doc(teams=["support"]), False),
        (
            teams.is_in(user_teams),
            {**doc(teams=["billing"]), "user": {"teams": ["support", "billing"]}},
            True,
        ),
        (
            teams.is_in(user_teams),
            {**doc(teams=["billing"]), "user": {"teams": ["support"]}},
            False,
        ),
        (
            source.neq("reports") & region.eq(user_region),
            {**doc(), "user": {"region": "North"}},
            True,
        ),
    ],
)
def test_a_rule_on_any_declared_field_works(condition, context, expected):
    assert validate(condition, fields=FIELDS) == []
    assert matches(condition, context) is expected


# --- refused when saved, by name ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("condition", "problem"),
    [
        (
            {"field": "regon", "operator": "=", "value": "North"},
            "when: unknown field 'regon'",
        ),
        (
            {"field": "region", "operator": "=", "value": {"ref": "user.regon"}},
            "when: 'region' refers to an unknown field 'user.regon'",
        ),
        (
            {"field": "region", "operator": "~", "value": "North"},
            "when: unknown operator '~'",
        ),
        (
            {"field": "region", "operator": ">", "value": "North"},
            "when: operator '>' does not apply to 'region' (select); use =, !=, in, not_in",
        ),
        (
            {"field": "pages", "operator": ">", "value": "3"},
            "when: 'pages' (int) cannot take '3'",
        ),
        (
            {"field": "region", "operator": "=", "value": "East"},
            "when: 'East' is not one of 'region''s options (North, South, Global)",
        ),
        (
            {"field": "region", "operator": "in", "value": ["North", "East"]},
            "when: 'East' is not one of 'region''s options (North, South, Global)",
        ),
        (
            {"field": "pages", "operator": "=", "value": {"ref": "user.region"}},
            "when: 'pages' (int) cannot be compared with 'user.region' (select)",
        ),
        (
            {"field": "region", "operator": "=", "value": {"ref": "user.teams"}},
            "when: 'region' (select) cannot be compared with 'user.teams' (multi_select)",
        ),
    ],
)
def test_a_rule_naming_an_unknown_field_operator_or_a_mismatched_type_is_refused_by_name(
    condition, problem
):
    assert validate(condition, fields=FIELDS) == [problem]


def test_every_problem_in_a_rule_set_is_named_by_its_place_and_none_is_dropped():
    rules = [
        Rule(when=region.eq(user_region), then="include"),
        {
            "when": {
                "combinator": "or",
                "conditions": [
                    {"field": "sorce", "operator": "=", "value": "reports"},
                    {
                        "field": "region",
                        "operator": "=",
                        "value": {"ref": "user.teams"},
                    },
                ],
            },
            "then": "include",
        },
        {"then": "include"},
    ]
    assert validate_rules(rules, fields=FIELDS) == [
        "rules[1].when.conditions[0]: unknown field 'sorce'",
        "rules[1].when.conditions[1]: 'region' (select) cannot be compared with 'user.teams' (multi_select)",
        "rules[2]: has no 'when'",
    ]


def test_without_a_vocabulary_only_the_shape_is_checked_as_before():
    assert validate({"field": "anything", "operator": "=", "value": 1}) == []
    assert validate({"field": "anything", "operator": "~", "value": 1}) == [
        "when: unknown operator '~'"
    ]
    assert validate({"combinator": "xor", "conditions": []}) == [
        "when: unknown combinator 'xor'"
    ]


# --- codecs keep a reference whole ----------------------------------------------------------------


def test_a_reference_never_collapses_into_the_in_shorthand(tmp_path):
    leaf = Leaf("region", "in", ref("user.regions"))
    assert condition_to_simple_dict(leaf) is None
    path = tmp_path / "own.md"
    save_rule(Rule(when=leaf, then="show", name="own"), path)
    assert load_rule(path).when == leaf


# --- lookup exported, a reference inside a list of values -----------------------------------------


def test_lookup_is_exported_with_its_missing_marker():
    import hyperrules

    assert {"lookup", "MISSING"} <= set(hyperrules.__all__)
    context = {"user.region": "North", "user": {"team": "support"}}
    assert hyperrules.lookup(context, "user.region") == "North"
    assert hyperrules.lookup(context, "user.team") == "support"
    assert hyperrules.lookup(context, "user.channel") is hyperrules.MISSING


GLOBAL_OR_OWN = {"field": "region", "operator": "in", "value": ["Global", {"ref": "user.region"}]}


@pytest.mark.parametrize(
    ("context", "expected"),
    [
        ({**doc(region="North"), "user": {"region": "North"}}, True),  # the user's own region
        ({**doc(region="Global"), "user": {"region": "North"}}, True),  # the global one
        ({**doc(region="South"), "user": {"region": "North"}}, False),
        ({**doc(region="Global"), "user": {}}, True),  # no region of their own: only the global one
        ({**doc(region="North"), "user": {}}, False),
        ({**doc(region="North"), "user": {"region": None}}, False),
    ],
)
def test_a_reference_inside_a_list_of_values_is_read_from_the_context(context, expected):
    assert matches(GLOBAL_OR_OWN, context) is expected


def test_a_reference_to_a_list_inside_a_list_adds_each_of_its_values():
    rule = {"field": "teams", "operator": "in", "value": ["legal", {"ref": "user.teams"}]}
    assert matches(rule, {**doc(teams=["billing"]), "user": {"teams": ["support", "billing"]}})
    assert not matches(rule, {**doc(teams=["billing"]), "user": {"teams": ["support"]}})
    assert matches(rule, {**doc(teams=["legal"]), "user": {}})


def test_not_in_a_list_holding_a_missing_reference_never_holds():
    rule = {"field": "region", "operator": "not_in", "value": ["South", {"ref": "user.region"}]}
    assert matches(rule, {**doc(region="North"), "user": {"region": "Global"}})
    assert not matches(rule, {**doc(region="North"), "user": {"region": "North"}})
    assert not matches(rule, {**doc(region="North"), "user": {}})  # unknown: the user's region might be North


def test_a_field_spec_inside_a_list_of_values_is_a_reference_to_it():
    assert region.is_in(["Global", user_region]).to_dict() == GLOBAL_OR_OWN
    assert region.not_in(["Global", user_region]).value == ["Global", {"ref": "user.region"}]


REF = ref("user.region")


@pytest.mark.parametrize("reference", [REF, user_region], ids=["ref", "field spec"])
@pytest.mark.parametrize(
    ("build", "value"),
    [
        (region.eq, REF),
        (region.neq, REF),
        (region.is_in, REF),
        (region.not_in, REF),
        (pages.gt, REF),
        (pages.lt, REF),
        (tags.contains, REF),
    ],
)
def test_every_builder_keeps_a_reference_whole(build, value, reference):
    assert build(reference).value == value


@pytest.mark.parametrize("build", [region.eq, region.neq, teams.is_in, teams.not_in, tags.contains])
def test_every_builder_refers_to_a_field_spec_inside_a_list(build):
    assert build(["support", user_team]).value == ["support", ref("user.team")]


def test_an_exclusion_by_reference_excludes_the_referred_value():
    blocked = region.not_in(ref("user.blocked"))
    assert not matches(blocked, {**doc(region="North"), "user": {"blocked": "North"}})
    assert not matches(blocked, {**doc(region="North"), "user": {"blocked": ["South", "North"]}})
    assert not matches(blocked, {**doc(region="North"), "user": {}})
    assert matches(blocked, {**doc(region="North"), "user": {"blocked": "South"}})


@pytest.mark.parametrize("build", [region.is_in, region.not_in])
@pytest.mark.parametrize("values", ["North", b"North", {"North": 1}, {"reff": "user.region"}, 3, None])
def test_a_list_operator_refuses_a_value_that_is_no_list_or_reference(build, values):
    with pytest.raises(TypeError, match="region"):
        build(values)


@pytest.mark.parametrize("values", [("North",), {"North"}, (name for name in ["North"])])
def test_a_list_operator_takes_any_other_iterable_as_a_list(values):
    assert region.is_in(values).value == ["North"]


@pytest.mark.parametrize(
    ("condition", "problems"),
    [
        (GLOBAL_OR_OWN, []),
        (teams.is_in(["support", user_teams]), []),
        (
            {"field": "region", "operator": "in", "value": ["Global", {"ref": "user.regon"}]},
            ["when: 'region' refers to an unknown field 'user.regon'"],
        ),
        (
            {"field": "region", "operator": "in", "value": ["Nowhere", {"ref": "user.team"}]},
            [
                "when: 'Nowhere' is not one of 'region''s options (North, South, Global)",
            ],
        ),
        (
            {"field": "pages", "operator": "=", "value": {"ref": "user.region"}},
            ["when: 'pages' (int) cannot be compared with 'user.region' (select)"],
        ),
        (
            {"field": "region", "operator": "in", "value": [{"ref": "user.team"}, {"ref": "pages"}]},
            ["when: 'region' (select) cannot be compared with 'pages' (int)"],
        ),
    ],
)
def test_each_reference_inside_a_list_is_checked_like_one_alone(condition, problems):
    assert validate(condition, fields=FIELDS) == problems


def test_a_list_holding_a_reference_never_collapses_into_the_in_shorthand(tmp_path):
    leaf = Leaf("region", "in", ["Global", ref("user.region")])
    assert condition_to_simple_dict(leaf) is None
    path = tmp_path / "global-or-own.md"
    save_rule(Rule(when=leaf, then="show", name="global-or-own"), path)
    assert load_rule(path).when == leaf
