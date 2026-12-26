"""Rule-level codecs: markdown with frontmatter, YAML dicts, JSON dicts."""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from hyperrules.refs import has_ref
from hyperrules.types import And, Group, Leaf, Rule, _node_from_dict, _require_keys


def rule_to_dict(rule: Rule) -> dict[str, Any]:
    return rule.to_dict()


def rule_from_dict(data: dict[str, Any]) -> Rule:
    _require_keys(data, ("when", "then"), "rule")
    return Rule(
        when=_condition_from_dict(data["when"]),
        then=data["then"],
        name=data.get("name"),
    )


def condition_to_simple_dict(condition: Leaf | Group) -> dict[str, Any] | None:
    """The ``{field: [values]}`` shorthand of an all-``in`` condition, or None when it has none.

    A reference, a repeated field and a field named like a condition's own key have none.
    """
    leaves = [condition] if isinstance(condition, Leaf) else list(getattr(condition, "conditions", ()))
    if any(isinstance(leaf, Leaf) and (has_ref(leaf.value) or leaf.field in ("combinator", "field")) for leaf in leaves):
        return None
    if isinstance(condition, Leaf) and condition.operator == "in":
        return {condition.field: condition.value}
    if isinstance(condition, Group) and condition.combinator == "and":
        if all(isinstance(c, Leaf) and c.operator == "in" for c in condition.conditions):
            fields = [c.field for c in condition.conditions]
            if len(fields) != len(set(fields)):
                return None
            return {c.field: c.value for c in condition.conditions}
    return None


def condition_from_simple_dict(data: dict[str, Any]) -> Group:
    leaves = [Leaf(field=k, operator="in", value=list(v) if isinstance(v, (list, tuple, set)) else [v]) for k, v in data.items()]
    return And(*leaves) if len(leaves) != 1 else Group(combinator="and", conditions=tuple(leaves))


def _condition_from_dict(data: dict[str, Any]) -> Leaf | Group:
    if not isinstance(data, Mapping) or "combinator" in data or "field" in data:
        return _node_from_dict(data)
    return condition_from_simple_dict(data)


def _normalize_body(text: str) -> str:
    """``text`` with ``\\n`` line ends, no blank lines before it and no blank space after it."""
    return re.sub(r"\A\s*\n", "", text.replace("\r\n", "\n").replace("\r", "\n").rstrip())


def load_rule(path: str | Path) -> Rule:
    """Load a Rule from a markdown file with YAML frontmatter.

    A file without a ``name`` gives the rule its own. Raises: ``ValueError``
    when the frontmatter is not closed or has no ``when``; a rule that always
    applies says so with ``when: {}``.
    """
    try:
        import yaml
    except ImportError:
        raise ImportError("PyYAML is required for loading rule files: pip install pyyaml")

    first, *lines = Path(path).read_text(encoding="utf-8").split("\n")
    end = next((index for index, line in enumerate(lines) if line.rstrip() == "---"), None)
    if first.rstrip() != "---" or end is None:
        raise ValueError(f"Expected YAML frontmatter between two '---' lines in {path}")

    meta = yaml.safe_load("\n".join(lines[:end]))
    when_data = meta.get("when") if isinstance(meta, dict) else None
    if not isinstance(when_data, dict):
        raise ValueError(f"{path}: frontmatter has no 'when' condition; a rule that always applies says so with 'when: {{}}'")
    try:
        when = _condition_from_dict(when_data)
    except (TypeError, ValueError) as error:
        raise type(error)(f"{path}: {error}") from error
    return Rule(
        when=when,
        then=_normalize_body("\n".join(lines[end + 1:])),
        name=meta.get("name", Path(path).stem),
    )


def save_rule(rule: Rule, path: str | Path) -> None:
    """Save a Rule to a markdown file with YAML frontmatter.

    Tuples are saved as lists, and the payload without blank lines around it.
    Raises: ``TypeError`` for a payload that is not text.
    """
    try:
        import yaml
    except ImportError:
        raise ImportError("PyYAML is required for saving rule files: pip install pyyaml")

    if not isinstance(rule.then, str):
        raise TypeError(f"{path}: a Markdown rule file holds a text payload, got {type(rule.then).__name__}")

    meta: dict[str, Any] = {}
    if rule.name is not None:
        meta["name"] = rule.name

    simple = condition_to_simple_dict(rule.when)
    meta["when"] = simple if simple is not None else rule.when.to_dict()

    frontmatter = yaml.safe_dump(meta, default_flow_style=False, allow_unicode=True, sort_keys=False)
    Path(path).write_text(f"---\n{frontmatter}---\n{_normalize_body(rule.then)}\n", encoding="utf-8")
