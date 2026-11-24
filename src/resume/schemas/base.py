from pydantic import BaseModel, ConfigDict


class StructuredModel(BaseModel):
    """Base for every schema sent to Claude as structured output.

    Claude's JSON output mode allows at most 24 optional properties and
    16 union-typed properties per schema. To stay well under both limits:

    - Every field keeps a Python default (so code can build partial
      models), but the JSON schema sent to the model marks every field
      as required (serialization mode + defaults_required).
    - Missing text is an empty string "" rather than null, so plain
      string fields are not `anyOf[string, null]` unions.
    """

    model_config = ConfigDict(
        json_schema_mode_override="serialization",
        json_schema_serialization_defaults_required=True,
    )
