# hyperrules

Tiny, zero-dependency predicate->payload rule engine. Python 3.11 or newer.

Start a project with `uv` (in a project you already have, run only `uv add`):

```sh
uv init --python 3.13 hyperrules-demo && cd hyperrules-demo
uv add git+https://github.com/gilad-rubin/hyperrules.git
```

Or use `pip`, in a virtual environment:

```sh
pip install "git+https://github.com/gilad-rubin/hyperrules.git"
```

To load Markdown rule files, add the `yaml` extra:

```sh
uv add "hyperrules[yaml] @ git+https://github.com/gilad-rubin/hyperrules.git"
```

A **rule** is a plain dict with a `when` key holding a nestable boolean condition
tree, plus opaque payload keys (`text`, `then`/`else`, …) the engine never reads:

- **leaf** — `{"field": "...", "operator": "...", "value": ...}`
- **group** — `{"combinator": "and" | "or" | "not", "conditions": [ ...nodes... ]}`

The engine checks a rule's `when` against a **context**, a dict of field values. This example checks one condition,
then collects the text of every rule that matches. Save it as `quickstart.py` and run it with
`uv run python quickstart.py`, or `python quickstart.py` if you used `pip`:

```python
from hyperrules import RuleSet, matches

tree = {"combinator": "and", "conditions": [
    {"field": "doc_category", "operator": "in", "value": ["release_note", "catalog"]},
]}
context = {"doc_category": ["release_note"]}
print(matches(tree, context))

rules = RuleSet([{"when": tree, "text": "RELEASE"}])
text = rules.concat(context, key="text")
print(text)
print(rules.first({"doc_category": ["invoice"]}))
```

It prints:

```text
True
RELEASE
None
```

`concat` joins the `text` of every matching rule, with a blank line between them. `first` returns the first matching
rule, or `None` when no rule matches, as for the invoice here.

## Next

- Keep rules in files: [Loading rules from a folder](#loading-rules-from-a-folder).
- See what a condition can say: [Operators and missing values](#operators-and-missing-values), then the Python API in [Building rules in Python](#building-rules-in-python).

## Loading rules from a folder

`RuleSet.load_dir` reads every `*.json` and `*.md` file in a folder, ordered by file name. This example writes the rule
above to `rules/release.json` and loads it back:

```python
import json
from pathlib import Path

Path("rules").mkdir(exist_ok=True)
Path("rules/release.json").write_text(json.dumps(rules.rules[0]), encoding="utf-8")

loaded = RuleSet.load_dir("rules")
loaded.concat(context, key="text")   # -> "RELEASE"
```

`RuleSet` takes rule dicts and `Rule` objects (below) alike and hands back dicts. A Markdown rule file or a `Rule`
gives its payload under `then`; a JSON file keeps the keys it has. Every `.md` file in the folder is a rule: one
without a condition, such as a readme, is refused.

A missing policy is an error, never an open door: `load_dir` raises when the folder does not exist, and `RuleSet`
and `load_dir` refuse a rule whose `when` is missing, `None` or misspelled, naming the file or its place. A rule that
always applies says so with an empty `and` group: `"when": {"combinator": "and", "conditions": []}`.

## Operators and missing values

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
list of values or one reference, and refuse a bare string. A builder refuses an operator its field's type does not
offer: `team.gt(2)` raises `ValueError`.

`load_rule` and `save_rule` need PyYAML (the `yaml` extra). `save_rule` takes text payloads and refuses any
other. Both drop blank lines before the text and blank space after it, and keep the first line's indentation. A tuple
of values comes back as a list, and a rule without a name takes its file's. A rule file without a `when` is refused;
one that always applies says `when: {}`.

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
value outside a select's options. Options may be text, numbers or booleans, and `True` is not `1`. A host refuses the rule set when the list is not empty; a condition is never dropped.

```python
from hyperrules import validate, validate_rules

validate({"field": "regon", "operator": "=", "value": "North"}, fields=[region, user_region])
# ["when: unknown field 'regon'"]
validate_rules([own.then("show")], fields=[region, user_region])   # [] (valid): Rule objects or dicts, by rules[i].when
```

Without `fields`, only the tree's shape (operators, combinators, keys) is checked.

## Talking to the UI: declare a field schema

The "talk to it" surface (the analog of hypster's `explore`): declare your closed field vocabulary once, as the same
`field.*` specs. `schema.fields` is what `validate` checks rules against, and `Schema.to_dict()` is the JSON a
condition-builder UI (not part of this package) renders an editor from. Each field lists the operators it offers, so
hosts don't re-derive them.

```python
from hyperrules import Schema, field, validate

schema = Schema([
    field.multi_select(["release_note", "catalog"], name="doc_category", description="Document category"),
    field.select(["support", "billing"], name="document_team", description="Document team"),
    field.bool(name="vision_page_presence", description="Has diagram page"),
])
schema.to_dict()
# {"fields": [{"type": "multi_select", "name": "doc_category", "description": "Document category",
#              "options": ["release_note", "catalog"], "operators": ["in", "not_in"]}, ...]}
validate(tree, fields=schema.fields)   # [] (valid)
```

Field types: `select`, `multi_select`, `bool`, `multi_bool`, `int`, `multi_int`, `float`, `multi_float`, `text`,
`multi_text`.
