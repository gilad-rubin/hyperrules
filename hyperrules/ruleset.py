from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from hyperrules.engine import matches


def load_dir(path: str | Path, *, when_key: str = "when") -> list[dict]:
    """Read every ``*.json`` rule file in ``path`` (sorted) into a list of dicts.

    Raises: ``FileNotFoundError`` or ``NotADirectoryError`` when ``path`` is no
    folder; ``ValueError`` naming the file whose rule has no ``when_key``.
    """
    files = sorted(p for p in Path(path).iterdir() if p.suffix == ".json")
    return [_require_when(json.loads(p.read_text(encoding="utf-8")), when_key, str(p)) for p in files]


def _require_when(rule: Any, when_key: str, place: str) -> dict:
    if not isinstance(rule, Mapping):
        raise TypeError(f"{place}: expected a rule dict, got {type(rule).__name__}")
    if rule.get(when_key) is None:
        raise ValueError(
            f"{place}: has no {when_key!r} (keys: {', '.join(map(repr, rule))}); a rule that always applies "
            f"says so with an empty 'and' group: {{'combinator': 'and', 'conditions': []}}"
        )
    return rule


class RuleSet:
    """A collection of rule dicts. A rule is matched when its ``when`` subtree
    evaluates true; one without a ``when`` is refused, never applied to everyone."""

    def __init__(self, rules: list[dict], *, when_key: str = "when") -> None:
        self.rules = [_require_when(rule, when_key, f"rules[{index}]") for index, rule in enumerate(rules)]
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
