from hyperrules import Field, Schema


def test_schema_to_dict_emits_fields_and_the_operator_map():
    schema = Schema([
        Field("doc_category", "Document category", "multi_enum", options=["release_note", "catalog"]),
        Field("vision_page_presence", "Has diagram page", "bool"),
    ])

    data = schema.to_dict()

    fields = {f["id"]: f for f in data["fields"]}
    assert fields["doc_category"]["type"] == "multi_enum"
    assert fields["doc_category"]["options"] == ["release_note", "catalog"]
    assert "options" not in fields["vision_page_presence"]
    assert data["operators"]["multi_enum"] == ["in"]
    assert data["operators"]["bool"] == ["is"]
