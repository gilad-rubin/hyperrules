import pytest

from hyperrules import And, Leaf, Not, Or, Rule, load_rule, matches, save_rule
from hyperrules.codecs import rule_from_dict


def _load(tmp_path, front, body="BODY"):
    path = tmp_path / "rule.md"
    path.write_text(f"---\n{front}---\n{body}\n", encoding="utf-8")
    return load_rule(path)


@pytest.mark.parametrize(
    "front",
    [
        "name: x\n",
        "name: x\nwen:\n  region: [North]\n",
        "name: x\nwhen:\n",
        "name: x\nwhen:\nregion: [North]\n",
        "",
        "- when\n",
        "when: []\n",
        "when: ''\n",
        "when: false\n",
    ],
)
def test_a_rule_file_without_its_condition_is_refused_by_name(tmp_path, front):
    with pytest.raises(ValueError, match=r"rule\.md.*'when'"):
        _load(tmp_path, front)


def test_a_group_whose_conditions_are_no_list_is_refused(tmp_path):
    with pytest.raises(TypeError, match="must be a list"):
        _load(tmp_path, "when:\n  combinator: and\n  conditions: {}\n")


def test_a_rule_file_that_always_applies_says_so(tmp_path):
    assert matches(_load(tmp_path, "when: {}\n").when, {}) is True
    path = tmp_path / "always.md"
    save_rule(Rule(when=And(), then="show"), path)
    assert load_rule(path).when == And()


def test_a_dash_run_inside_a_value_drops_no_condition(tmp_path):
    rule = Rule(when=And(Leaf("region", "in", ["North---1"]), Leaf("team", "in", ["billing"])), then="a\n---\nb", name="x---y")
    path = tmp_path / "dashes.md"
    save_rule(rule, path)
    assert load_rule(path) == rule


def test_frontmatter_that_never_ends_is_refused(tmp_path):
    path = tmp_path / "open.md"
    path.write_text("---\nwhen: {}\nBODY --- more\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"open\.md"):
        load_rule(path)


def _reload(tmp_path, rule):
    path = tmp_path / "saved.md"
    save_rule(rule, path)
    return load_rule(path)


@pytest.mark.parametrize("payload", [{"k": 1}, ["a"], 3, True, None, b"text"])
def test_a_payload_that_is_no_text_is_refused_before_anything_is_written(tmp_path, payload):
    path = tmp_path / "rule.md"
    path.write_text("before", encoding="utf-8")
    with pytest.raises(TypeError, match=r"rule\.md.*text"):
        save_rule(Rule(when=And(), then=payload), path)
    assert path.read_text(encoding="utf-8") == "before"


@pytest.mark.parametrize(
    ("payload", "loaded"),
    [
        ("text\n", "text"),
        ("\n# Title\n\nBody.\n", "# Title\n\nBody."),
        ("a\r\nb\rc", "a\nb\nc"),
        ("\r\n \t\n    indented\n  \n", "    indented"),
        (" \n", ""),
    ],
)
def test_a_text_payload_is_saved_without_the_blank_lines_around_it(tmp_path, payload, loaded):
    rule = _reload(tmp_path, Rule(when=And(), then=payload, name="x"))
    assert rule.then == loaded
    assert _reload(tmp_path, rule) == rule


def test_a_body_written_by_hand_keeps_its_first_lines_indentation(tmp_path):
    assert _load(tmp_path, "when: {}\n", "\n    code\n\ntext  \n").then == "    code\n\ntext"


@pytest.mark.parametrize("payload", ["", "one line", "    indented\nnot", "first\n\n  second\n---\nthird", "when: {}", "café — ✓"])
def test_a_text_payload_is_kept_as_it_is(tmp_path, payload):
    assert _reload(tmp_path, Rule(when=And(), then=payload)).then == payload


@pytest.mark.parametrize(
    ("condition", "loaded"),
    [
        (Leaf("team", "in", ("support", "billing")), And(Leaf("team", "in", ["support", "billing"]))),
        (Leaf("team", "not_in", ("support",)), Leaf("team", "not_in", ["support"])),
        (Or(Leaf("team", "=", "support"), Not(Leaf("range", "=", ((1, 2), 3)))), Or(Leaf("team", "=", "support"), Not(Leaf("range", "=", [[1, 2], 3])))),
    ],
)
def test_a_tuple_is_saved_as_a_list(tmp_path, condition, loaded):
    assert _reload(tmp_path, Rule(when=condition, then="x")).when == loaded


@pytest.mark.parametrize("name", ["field", "combinator"])
def test_a_field_named_like_a_condition_key_is_saved_whole(tmp_path, name):
    when = And(Leaf(name, "in", ["a"]))
    assert _reload(tmp_path, Rule(when=when, then="x")).when == when


def test_a_set_of_values_still_matches_after_a_round_trip(tmp_path):
    when = _reload(tmp_path, Rule(when=Leaf("team", "in", {"support", "billing"}), then="x")).when
    assert matches(when, {"team": "billing"})
    assert not matches(when, {"team": "legal"})


def test_a_tuple_in_the_shorthand_is_a_list_of_values():
    assert rule_from_dict({"when": {"team": ("a", "b")}, "then": "x"}).when == And(Leaf("team", "in", ["a", "b"]))


@pytest.mark.parametrize("data", [{"then": "x"}, {"when": {"team": ["a"]}}, {"when": {"field": "team"}, "then": "x"}])
def test_a_malformed_rule_dict_is_refused_by_the_missing_key(data):
    with pytest.raises(ValueError, match="missing"):
        rule_from_dict(data)


def test_a_malformed_condition_in_a_file_names_the_file(tmp_path):
    with pytest.raises(ValueError, match=r"rule\.md.*'operator'"):
        _load(tmp_path, "when:\n  field: team\n")
