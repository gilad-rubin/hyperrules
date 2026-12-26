"""Declare a field vocabulary once: check rules against it, and hand the UI the schema it renders from.

This is the rule engine's "talk to it" surface, the analog of hypster's
``explore``: a host declares its closed vocabulary as ``field.*`` specs, checks
rules with ``validate(tree, fields=schema.fields)``, and sends
``schema.to_dict()``, where each field lists its own operators, to a
condition-builder UI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hyperrules.field_spec import FieldSpec


@dataclass
class Schema:
    """A closed field vocabulary: the ``field.*`` specs a rule may name."""

    fields: list[FieldSpec]

    def __post_init__(self) -> None:
        for index, spec in enumerate(self.fields):
            if spec.name is None:
                raise ValueError(f"fields[{index}] ({spec.type}) has no name")

    def to_dict(self) -> dict[str, Any]:
        return {"fields": [spec.to_dict() for spec in self.fields]}
