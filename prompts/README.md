# Qualification pack

[V1](qualification_v1.txt) specifies extraction units and a JSON contract. [V2](qualification_v2.txt) adds multilingual examples of units, verbatim evidence, explicit uncertainty, buying intent and hostile-input handling. [Live comparison](../docs/evaluation_report.md) supports V2 for routing.

Both versions use [the same schema](qualification_schema.json), generated from backend.models.Facts. Every key is required. Unknown scalar facts are null. Python checks types and bounds, requires at least one evidence substring for live automation, and computes scores separately. One matching quote cannot prove every field. Review surprising amounts and conflicting turns. Both prompts receive serialized data separately from instructions. The shared repair instruction in backend/qualification.py requests all required keys and JSON types once.
