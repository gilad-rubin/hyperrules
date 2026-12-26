from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from hyperrules.refs import ref, ref_path
from hyperrules.types import Leaf

DEFAULT_OPERATORS: dict[str, list[str]] = {
    "select": ["=", "!=", "in", "not_in"],
    "multi_select": ["in", "not_in"],
    "bool": ["is"],
    "multi_bool": ["in"],
    "int": [">", "<", "=", "!="],
    "multi_int": ["in", "contains"],
    "float": [">", "<", "=", "!="],
    "multi_float": ["in", "contains"],
    "text": ["=", "contains"],
    "multi_text": ["in", "contains"],
}


@dataclass(frozen=True)
class FieldSpec:
    type: str
    name: str | None = None
    description: str | None = None
    options: tuple[Any, ...] | None = None
    multiline: bool = False
    operators: tuple[str, ...] = ()

    def eq(self, value: Any) -> Leaf:
        return self._leaf("=", _operand(value))

    def neq(self, value: Any) -> Leaf:
        return self._leaf("!=", _operand(value))

    def is_in(self, values: Iterable[Any] | Mapping[str, str] | FieldSpec) -> Leaf:
        return self._list_leaf("in", values)

    def not_in(self, values: Iterable[Any] | Mapping[str, str] | FieldSpec) -> Leaf:
        return self._list_leaf("not_in", values)

    def is_true(self) -> Leaf:
        return self._leaf("is", True)

    def is_false(self) -> Leaf:
        return self._leaf("is", False)

    def gt(self, value: Any) -> Leaf:
        return self._leaf(">", _operand(value))

    def lt(self, value: Any) -> Leaf:
        return self._leaf("<", _operand(value))

    def contains(self, value: Any) -> Leaf:
        return self._leaf("contains", _operand(value))

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"type": self.type}
        if self.name is not None:
            result["name"] = self.name
        if self.description is not None:
            result["description"] = self.description
        if self.options is not None:
            result["options"] = list(self.options)
        if self.multiline:
            result["multiline"] = True
        result["operators"] = list(self.operators)
        return result

    def _list_leaf(self, operator: str, values: Any) -> Leaf:
        """A list of values, or one reference to a value or a list; a bare string is refused, never split."""
        name = self._require_name()
        operand = _operand(values)
        if ref_path(operand) is not None:
            return self._leaf(operator, operand)
        if isinstance(values, (str, bytes, Mapping)) or not isinstance(values, Iterable):
            raise TypeError(f"{name!r} {operator} takes a list of values or a reference, got {values!r}")
        return self._leaf(operator, [_operand(value) for value in values])

    def _leaf(self, operator: str, value: Any) -> Leaf:
        """A leaf on this field; a spec that declares no operators takes any, as in hypster."""
        name = self._require_name()
        if self.operators and operator not in self.operators:
            raise ValueError(f"operator {operator!r} does not apply to {name!r} ({self.type}); use {', '.join(self.operators)}")
        return Leaf(name, operator, value)

    def _require_name(self) -> str:
        if self.name is None:
            raise ValueError("FieldSpec must have a name to build conditions")
        return self.name


def _operand(value: Any) -> Any:
    """A field spec given as a value, or inside a list of values, is a reference to that field."""
    if isinstance(value, FieldSpec):
        return ref(value._require_name())
    if isinstance(value, (list, tuple)) and any(isinstance(item, FieldSpec) for item in value):
        return [_operand(item) for item in value]
    return value


def _make_spec(type_name: str, *, name: str | None, description: str | None, options: tuple | None = None, multiline: bool = False) -> FieldSpec:
    ops = tuple(DEFAULT_OPERATORS.get(type_name, []))
    return FieldSpec(type=type_name, name=name, description=description, options=options, multiline=multiline, operators=ops)
