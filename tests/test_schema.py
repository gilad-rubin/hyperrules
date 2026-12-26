import json

import pytest

import hyperrules
from hyperrules import Schema, field, validate, validate_rules

team = field.select(["support", "billing"], name="team", description="Document team")
category = field.multi_select(["release_note", "catalog"], name="doc_category")
diagram = field.bool(name="has_diagram")
pages = field.int(name="pages")
schema = Schema([team, category, diagram, pages])


def test_a_schema_is_the_vocabulary_rules_are_checked_against():
    condition = team.eq("support") & category.is_in(["catalog"]) & diagram.is_true() & pages.gt(2)
    assert validate(condition, fields=schema.fields) == []
    assert validate_rules([condition.then("x")], fields=schema.fields) == []
    assert validate({"field": "team", "operator": "=", "value": "legal"}, fields=schema.fields) != []


def test_the_form_sent_to_an_editor_checks_rules_too():
    data = json.loads(json.dumps(schema.to_dict()))
    assert data["fields"][0] == {
        "type": "select",
        "name": "team",
        "description": "Document team",
        "options": ["support", "billing"],
        "operators": ["=", "!=", "in", "not_in"],
    }
    assert validate(category.is_in(["catalog"]).to_dict(), fields=data["fields"]) == []


def test_a_schema_refuses_a_field_without_a_name():
    with pytest.raises(ValueError, match="name"):
        Schema([team, field.text()])


def test_one_field_vocabulary_is_exported():
    assert "Field" not in hyperrules.__all__
    assert not hasattr(hyperrules.schema, "DEFAULT_OPERATORS")
