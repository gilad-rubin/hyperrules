# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- **Breaking:** a missing policy is refused instead of applying to everyone. `load_dir` raises `FileNotFoundError` for a missing folder (it returned `[]`). `RuleSet`, `load_dir` and `load_rule` refuse a rule whose `when` is missing, `None` or misspelled (it always matched). A rule that always applies says so: `{"combinator": "and", "conditions": []}`, or `when: {}` in a Markdown rule file.
- **Breaking:** `Schema` takes the field specs of `hyperrules.field`, so `validate(tree, fields=schema.fields)` works. `Field` is removed, with its second operator table and the types `enum`, `multi_enum`, `number` and `string`: use `field.select`, `field.multi_select`, `field.int`/`field.float` and `field.text`, with `description` for the label. `Schema.to_dict()` has no `operators` map; each field lists its own.
- **Breaking:** a builder raises `ValueError` for an operator its field's type does not offer (`field.text(name="x").gt(3)`), instead of failing at evaluation.
- **Breaking:** `save_rule` raises `TypeError` for a payload that is not text; a dict became the text `"{'k': 1}"`.
- `load_dir` reads `*.md` rule files beside `*.json`, so a Markdown file there that is no rule is refused.
- `RuleSet` takes `Rule` objects beside dicts and hands both back as dicts.
- `RuleSet` keeps its own copy of the list of rules it is given.
- `is_in` and `not_in` raise `TypeError` for a bare string or any other value that is neither a list nor a reference (`"North"` was split into letters).

### Added

- `py.typed`, the MIT licence, the project's metadata, and a `yaml` extra for the rule-file codecs.

### Removed

- The `audience_builder` example, which imported files that were never in the repository.

### Fixed

- `validate` checks a select's value, or a reference to or from it, by the options it declares: number and boolean options were always refused. `True` is not `1`.
- `load_rule` keeps the indentation of the payload's first line, which turned an indented code block into text.
- `save_rule` writes a tuple as a list (`load_rule` could not read the file), and a condition on a field named `field` or `combinator` whole.
- `Leaf.from_dict`, `Group.from_dict` and `Rule.from_dict` raise `ValueError` naming a missing key (it was a bare `KeyError`), and `load_rule` names the file.
- `is_in(ref(...))` and `not_in(ref(...))` keep the reference; it became the literal word `"ref"`, so an exclusion never excluded.
- A field spec inside a list given to `eq`, `neq` or `contains` is a reference to that field, as it is for `is_in`.
- `Group.from_dict` refuses `conditions` that are not a list; an empty mapping became a group that always matches.
- `load_rule` ends the frontmatter at a line that is exactly `---`; a `---` inside a value cut the conditions after it.

## [0.4.0] - 2026-11-09

### Added

- References: a leaf's value may name another field of the context, `{"ref": "user.region"}` (`ref()`, `ref_path()`), so a rule can compare a document with the requesting user's own values. A field spec given as a value is a reference to it (`region.eq(user_region)`).
- A reference may stand inside a list of values (`region.is_in(["Global", user_region])`). Inside an `in` list a missing reference is one value fewer; a reference to a list adds each of its values; inside a `not_in` list a missing reference makes the leaf false.
- Field names and references are paths: `user.region` reads the context's `"user.region"` key, else `context["user"]["region"]`. `lookup(context, path)` and its `MISSING` marker are exported.
- Typed save-time checks: `validate(tree, fields=...)` and `validate_rules(rules, fields=...)` take the declared fields (field specs or their dicts) and name, by place, an unknown field or reference, an operator the field's type does not offer, a value or reference of the wrong type, and a value outside a select's options. They accept hypster's leaves and groups too.

### Changed

- The `{field: [values]}` shorthand is never used for a condition holding a reference, so a saved rule keeps it whole; a one-field shorthand loads as an `and` group.

## [0.3.0] - 2026-06-21

### Added

- `matches(condition, context)` — renamed from `evaluate()` for readability (`if matches(rule.when, document)`)
- Duck-typed condition dispatch: `matches()` accepts any object with leaf attributes (`.field`, `.operator`, `.value`) or group attributes (`.combinator`, `.conditions`), not just hyperrules' own Leaf/Group classes. This removes the need to import types from hyperrules.
- Guard-first evaluation: missing or None context values return `False` for ALL operators (including `!=` and `is`), before operator dispatch. Previously `!=` on a missing field returned `True` and `is False` on a missing field returned `True`.

### Removed

- `evaluate()` — replaced by `matches()`.
- Legacy `rules` key for group children — use `conditions` instead.

## [0.2.0] - 2026-06-21

### Added

- FieldSpec builder API (`field.select()`, `field.multi_select()`, `field.bool()`, `field.text()`, `field.int()`, `field.float()`) for typed field declarations with operator-aware condition builders
- Builder methods on FieldSpec: `.eq()`, `.neq()`, `.is_in()`, `.not_in()`, `.is_true()`, `.is_false()`, `.gt()`, `.lt()`, `.contains()` that produce Leaf conditions
- `not_in` operator for exclusion matching on both scalar and collection fields
- `to_dict()` serialization on FieldSpec for schema transport
- `field` module namespace (`from hyperrules import field`)

### Fixed

- `not_in` operator returns False for missing fields instead of incorrectly matching
- `rule_from_dict()` in codecs now handles simple condition dicts (e.g. `{"doc_category": ["release_note"]}`) via `_condition_from_dict`
- `_get_children()` raises ValueError on missing conditions key instead of silently returning empty list
- NOT groups now enforce single-child constraint in `evaluate()`

### Changed

- Validation now checks for required leaf keys (`field`, `operator`, `value`) and detects ambiguous groups with both `conditions` and `rules`
- `condition_to_simple_dict()` returns None on duplicate fields instead of silently overwriting

## [0.1.0] - 2026-06-21

### Added

- Zero-dependency predicate-to-payload rule engine with AND/OR/NOT group evaluation
- Schema and Field declaration API for defining rule schemas
- Package renamed from `rules` to `hyperrules`
