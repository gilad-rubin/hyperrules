import pytest

from hyperrules import And, Leaf, Rule, load_rule, matches, save_rule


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
