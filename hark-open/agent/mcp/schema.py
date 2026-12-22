"""Small JSON Schema validator for MCP tool inputSchema (stdlib only).

Supports: type (single or list), required, properties, additionalProperties (bool or
schema), items, enum, const, minLength/maxLength, minimum/maximum,
exclusiveMinimum/exclusiveMaximum, minItems/maxItems, anyOf/oneOf (any match).
Unknown keywords are ignored (permissive), which matches how servers use them."""

_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "integer": lambda v: (isinstance(v, int) and not isinstance(v, bool))
    or (isinstance(v, float) and v.is_integer()),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
}


def errors(value, schema, path="$"):
    """Return a list of human-readable problems; empty list means valid."""
    if not isinstance(schema, dict) or not schema:
        return []
    out = []
    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        known = [x for x in types if x in _TYPES]
        if known and not any(_TYPES[x](value) for x in known):
            return [f"{path}: expected {'/'.join(known)}, got {type(value).__name__}"]
    if "const" in schema and value != schema["const"]:
        out.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{path}: must be one of {schema['enum']!r}")
    for key in ("anyOf", "oneOf"):
        if isinstance(schema.get(key), list) and schema[key]:
            if not any(not errors(value, s, path) for s in schema[key]):
                out.append(f"{path}: matches none of {key}")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            out.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            out.append(f"{path}: longer than {schema['maxLength']}")
    if _TYPES["number"](value):
        if "minimum" in schema and value < schema["minimum"]:
            out.append(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            out.append(f"{path}: above maximum {schema['maximum']}")
        em, eM = schema.get("exclusiveMinimum"), schema.get("exclusiveMaximum")
        if isinstance(em, (int, float)) and not isinstance(em, bool) and value <= em:
            out.append(f"{path}: must be > {em}")
        if isinstance(eM, (int, float)) and not isinstance(eM, bool) and value >= eM:
            out.append(f"{path}: must be < {eM}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            out.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            out.append(f"{path}: more than {schema['maxItems']} items")
        if isinstance(schema.get("items"), dict):
            for i, item in enumerate(value):
                out.extend(errors(item, schema["items"], f"{path}[{i}]"))
    if isinstance(value, dict):
        props = schema.get("properties") or {}
        for req in schema.get("required") or []:
            if req not in value:
                out.append(f"{path}: missing required property '{req}'")
        addl = schema.get("additionalProperties", True)
        for k, v in value.items():
            if k in props:
                out.extend(errors(v, props[k], f"{path}.{k}"))
            elif addl is False:
                out.append(f"{path}: unexpected property '{k}'")
            elif isinstance(addl, dict):
                out.extend(errors(v, addl, f"{path}.{k}"))
    return out


def validate(value, schema):
    """Raise McpValidationError listing every problem."""
    from .protocol import McpValidationError
    probs = errors(value, schema)
    if probs:
        raise McpValidationError("invalid tool arguments: " + "; ".join(probs[:10]))
    return True
