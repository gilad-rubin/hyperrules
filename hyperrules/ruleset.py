from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from hyperrules.codecs import load_rule
from hyperrules.engine import matches
from hyperrules.types import Rule


def load_dir(path: str | Path, *, when_key: str = "when") -> list[dict]:
    """Read every ``*.json`` and ``*.md`` rule file in ``path`` (sorted) into a list of dicts.

    A Markdown file is read by ``load_rule``: its condition lands under
    ``when_key`` and its body under ``then``. Raises: ``FileNotFoundError`` or ``NotADirectoryError`` when ``path`` is no
    folder; ``ValueError`` naming the file whose rule has no condition.
    """
    files = sorted(p for p in Path(path).iterdir() if p.suffix in (".json", ".md"))
    return [
        _rule_dict(load_rule(p) if p.suffix == ".md" else json.loads(p.read_text(encoding="utf-8")), when_key, str(p))
        for p in files
    ]


def _rule_dict(rule: Any, when_key: str, place: str) -> dict:
    """The dict form of a rule dict or ``Rule`` object (hyperrules' or hypster's), refused without a condition."""
    if hasattr(rule, "when") and hasattr(rule, "to_dict"):
        data = rule.to_dict()
        return {when_key: data.pop("when"), **data}
    if not isinstance(rule, Mapping):
        raise TypeError(f"{place}: expected a Rule or a rule dict, got {type(rule).__name__}")
    if rule.get(when_key) is None:
        raise ValueError(
            f"{place}: has no {when_key!r} (keys: {', '.join(map(repr, rule))}); a rule that always applies "
            f"says so with an empty 'and' group: {{'combinator': 'and', 'conditions': []}}"
        )
    return rule


class RuleSet:
    """A collection of rules, given as dicts or ``Rule`` objects and kept as dicts. A rule is matched when its
    ``when`` subtree evaluates true; one without a ``when`` is refused, never applied to everyone."""

    def __init__(self, rules: Iterable[Mapping[str, Any] | Rule], *, when_key: str = "when") -> None:
        self.rules = [_rule_dict(rule, when_key, f"rules[{index}]") for index, rule in enumerate(rules)]
        self.when_key = when_key

    @classmethod
    def load_dir(cls, path: str | Path, *, when_key: str = "when") -> "RuleSet":
        return cls(load_dir(path, when_key=when_key), when_key=when_key)

    def matching(self, context: Mapping[str, Any]) -> list[dict]:
        return [rule for rule in self.rules if matches(rule[self.when_key], context)]

    def concat(self, context: Mapping[str, Any], *, key: str, sep: str = "\n\n") -> str:
        """Join the ``key`` payload of every matching rule (additive append)."""
        return sep.join(rule[key] for rule in self.matching(context) if rule.get(key))

    def first(self, context: Mapping[str, Any]) -> dict | None:
        """The first matching rule dict, or ``None`` (first-match-wins hosts)."""
        matched = self.matching(context)
        return matched[0] if matched else None
