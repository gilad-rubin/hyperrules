# hyperrules

Tiny, zero-dependency predicate->payload rule engine. Python 3.11 or newer.

```sh
uv add git+https://github.com/gilad-rubin/hyperrules
```

A **rule** is a plain dict with a `when` key holding a nestable boolean condition
tree, plus opaque payload keys (`text`, `then`/`else`, …) the engine never reads:

- **leaf** — `{"field": "...", "operator": "...", "value": ...}`
- **group** — `{"combinator": "and" | "or" | "not", "conditions": [ ...nodes... ]}`

```python
from hyperrules import matches, validate, RuleSet

tree = {"combinator": "and", "conditions": [
    {"field": "doc_category", "operator": "in", "value": ["release_note", "catalog"]},
]}
matches(tree, {"doc_category": ["release_note"]})   # -> True

rules = RuleSet.load_dir("rules")                    # reads *.json
text = rules.concat({"doc_category": ["release_note"]}, key="text")
rules.first({"doc_category": ["release_note"]})     # the first matching rule, or None
```

A missing policy is an error, never an open door: `load_dir` raises when the folder does not exist, and `RuleSet`
and `load_dir` refuse a rule whose `when` is missing, `None` or misspelled, naming the file or its place. A rule that
always applies says so with an empty `and` group: `"when": {"combinator": "and", "conditions": []}`.

Operators: `=`, `!=`, `in`, `not_in`, `is`, `>`, `<`, `contains`. Combinators: `and`, `or`, `not`.
A leaf is false when its field is missing or `None`; a `not` group inverts it, as it inverts any leaf. For access
rules prefer `not_in` or `!=` to `not`: they stay false when the value is unknown, while `not` turns true.
The engine depends on nothing; validation (`validate`) is a separate save-time
concern, never on the evaluation hot path.

## Building rules in Python

Declare each field once, combine its conditions with `&`, `|` and `~`, and attach a payload with `.then()`:

```python
from hyperrules import field, load_rule, matches, save_rule

team = field.select(["support", "billing"], name="team")
pages = field.int(name="pages")

rule = (team.is_in(["support"]) & pages.gt(2)).then("Answer briefly.")
matches(rule.when, {"team": "support", "pages": 3})   # -> True

save_rule(rule, "brief.md")                            # Markdown: `when` in the frontmatter, the payload as its body
load_rule("brief.md").then                             # "Answer briefly."
```

Builders: `eq`, `neq`, `is_in`, `not_in`, `gt`, `lt`, `contains`, `is_true`, `is_false`. `is_in` and `not_in` take a
list of values or one reference, and refuse a bare string.

`load_rule` and `save_rule` need PyYAML (`uv add pyyaml`) and take text payloads. A rule file without a `when` is
refused; one that always applies says `when: {}`.

## The user's own context — references

A leaf's value may name another field of the context instead of a fixed value:
`{"ref": "user.region"}`. "Show a document of the user's own region" is

```python
from hyperrules import field, matches, ref

region = field.select(["North", "South", "Global"], name="region")
user_region = field.select(["North", "South"], name="user.region")

own = region.eq(user_region)              # a field spec as a value is a reference to it, as ref("user.region") is
own.to_dict()                             # {"field": "region", "operator": "=", "value": {"ref": "user.region"}}
matches(own, {"region": "North", "user": {"region": "North"}})   # -> True
matches(own, {"region": "North", "user": {}})                      # -> False: a missing value never matches
```

A reference is plain JSON, so it lives in YAML, rule files and hypster's recorded `hp.rules` values as it is
(`hypster.field` specs take `ref("user.region")`). Field names and references are paths: `user.region` reads the
context's `"user.region"` key when it has one, else `context["user"]["region"]`.

A reference may stand inside a list of values too. "Global documents, and the user's own region" is

```python
global_or_own = region.is_in(["Global", user_region])
# {"field": "region", "operator": "in", "value": ["Global", {"ref": "user.region"}]}
matches(global_or_own, {"region": "Global", "user": {}})       # -> True: a missing reference is one value fewer
```

`is_in` and `not_in` take a reference alone too: `region.not_in(ref("user.blocked"))` excludes the user's blocked
region, or each of them when `user.blocked` is a list, and is false when it is missing.

Inside an `in` list, a missing reference is one value fewer and the others still match; a reference to a list adds
each of its values. Inside a `not_in` list, a missing reference makes the leaf false, since the unknown value might be
the document's. `lookup(context, path)` reads a path the same way the engine does, and returns `MISSING` when the
context lacks it.

## Checking rules when they are saved

Given the fields a rule may name (field specs from `hyperrules.field` or `hypster.field`, or their `to_dict()` form;
dotted names declare the context a reference reads), `validate` and `validate_rules` name every problem by its place:
an unknown field or reference, an operator the field's type does not offer, a value or reference of the wrong type, a
value outside a select's options. A host refuses the rule set when the list is not empty; a condition is never dropped.

```python
from hyperrules import validate, validate_rules

validate({"field": "regon", "operator": "=", "value": "North"}, fields=[region, user_region])
# ["when: unknown field 'regon'"]
validate_rules([own.then("show")], fields=[region, user_region])   # [] (valid): Rule objects or dicts, by rules[i].when
```

Without `fields`, only the tree's shape (operators, combinators, keys) is checked.

## Talking to the UI — declare a field schema

The "talk to it" surface (the analog of hypster's `explore`): declare your closed
field vocabulary once, and `Schema.to_dict()` is the JSON a condition-builder UI
(not part of this package) renders an editor from. The package owns the
field-type → operators map, so hosts don't re-derive it.

```python
from hyperrules import Field, Schema

schema = Schema([
    Field("doc_category", "Document category", "multi_enum", options=["release_note", "catalog"]),
    Field("document_team", "Document team", "enum", options=["support", "billing"]),
    Field("vision_page_presence", "Has diagram page", "bool"),
])
schema.to_dict()
# {"fields": [...], "operators": {"multi_enum": ["in"], "enum": ["=", "!="], "bool": ["is"], ...}}
```

Field types: `enum`, `multi_enum`, `bool`, `number`, `string`. A `Field` describes the editor only: `validate(fields=...)`
takes the field specs of `hyperrules.field`, whose types are named differently (`select`, `multi_select`, ...).
