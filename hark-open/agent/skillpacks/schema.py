"""Tiny stdlib JSON-schema subset validator for skills/catalog.schema.json.

Supports: type, required, enum, properties, items, pattern, minLength, $ref to
#/definitions/<name>. Enough for the catalog; no third-party jsonschema needed."""
import re

_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float),
          "boolean": bool}


def validate(instance, schema, root=None, path="$"):
    """Return a list of error strings (empty when valid)."""
    root = root or schema
    errs = []
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/definitions/"):
            return [f"{path}: unsupported $ref {ref}"]
        return validate(instance, root["definitions"][ref.split("/")[-1]], root, path)
    t = schema.get("type")
    if t:
        py = _TYPES[t]
        if t == "integer" and isinstance(instance, bool) or not isinstance(instance, py):
            return [f"{path}: expected {t}, got {type(instance).__name__}"]
    if "enum" in schema and instance not in schema["enum"]:
        errs.append(f"{path}: {instance!r} not in {schema['enum']}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errs.append(f"{path}: shorter than {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errs.append(f"{path}: {instance!r} does not match {schema['pattern']}")
    if isinstance(instance, dict):
        for k in schema.get("required", []):
            if k not in instance:
                errs.append(f"{path}: missing required '{k}'")
        for k, sub in schema.get("properties", {}).items():
            if k in instance:
                errs.extend(validate(instance[k], sub, root, f"{path}.{k}"))
    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            errs.extend(validate(item, schema["items"], root, f"{path}[{i}]"))
    return errs
