#!/usr/bin/env python3
"""Validate this repository's schemas and examples.

    python3 validate.py

The repository README used to say "validate by hand" with a `json.load`
loop, which checks that the JSON parses and nothing else. This checks the
three things that actually matter here:

  1. every schema.json is a well-formed draft-07 schema;
  2. every example validates against the extension version it declares;
  3. the schema refuses declarations it is supposed to refuse -- a schema
     that accepts everything passes any "does it validate?" test.

It also pins the one promise a minor version makes: **additivity**. Every
v1.0.0 example is re-checked against the v1.1.0 schema with only its
extension URI swapped. If that ever fails, v1.1.0 is not a minor version.

What it cannot check is the thing the READMEs say twice: that an index
parquet is really sorted the way `gazetteer:sort` claims, by the
normalization `gazetteer:normalization` names. No JSON Schema expresses
that, and this script never opens a parquet file. Schema conformance is
necessary, not sufficient.

Needs `jsonschema` (`pip install jsonschema`). Exits non-zero on failure.
"""

import json
import pathlib
import sys

try:
    from jsonschema import Draft7Validator
except ImportError:  # pragma: no cover
    sys.exit("this needs the `jsonschema` package: pip install jsonschema")

ROOT = pathlib.Path(__file__).parent
FAILURES = []
CHECKS = 0


def check(ok, label, detail=""):
    global CHECKS
    CHECKS += 1
    if ok:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label}" + (f" -- {detail}" if detail else ""))
        FAILURES.append(label)


def first_error(schema, doc):
    errors = sorted(Draft7Validator(schema).iter_errors(doc), key=lambda e: list(e.path))
    return errors[0] if errors else None


def validates(schema, doc):
    return first_error(schema, doc) is None


def load(rel):
    return json.loads((ROOT / rel).read_text())


def schema_uri(schema):
    """The exact extension URI a document must declare to select this schema."""
    return schema["properties"]["stac_extensions"]["contains"]["const"]


def redeclare(doc, uri, prefix):
    """A copy of `doc` whose `prefix`-matching extension URI is `uri`."""
    out = json.loads(json.dumps(doc))
    out["stac_extensions"] = [uri if u.startswith(prefix) else u for u in out["stac_extensions"]]
    return out


def main():
    print("every .json file parses:")
    for path in sorted(ROOT.rglob("*.json")):
        if ".git" in path.parts:
            continue
        try:
            json.loads(path.read_text())
            check(True, str(path.relative_to(ROOT)))
        except json.JSONDecodeError as err:
            check(False, str(path.relative_to(ROOT)), str(err))

    schemas = {
        rel: load(rel)
        for rel in [
            "gazetteer/v1.0.0/schema.json",
            "gazetteer/v1.1.0/schema.json",
            "gazetteer-boundaries/v1.0.0/schema.json",
        ]
    }

    print("\nevery schema is a well-formed draft-07 schema:")
    for rel, schema in schemas.items():
        try:
            Draft7Validator.check_schema(schema)
            check(True, rel)
        except Exception as err:  # noqa: BLE001 -- report whatever it says
            check(False, rel, str(err))

    g10 = schemas["gazetteer/v1.0.0/schema.json"]
    g11 = schemas["gazetteer/v1.1.0/schema.json"]
    b10 = schemas["gazetteer-boundaries/v1.0.0/schema.json"]
    prefix = "https://cholmes.github.io/stac-gazetteer/gazetteer/v"

    print("\nevery example validates against the version it declares:")
    examples = {
        "examples/geoboundaries-cgaz-collection.json": [g10, b10],
        "examples/fieldmaps-index-only-collection.json": [g10],
        "examples/stlouis-addresses-collection.json": [g11],
    }
    for rel, against in examples.items():
        doc = load(rel)
        for schema in against:
            err = first_error(schema, doc)
            check(err is None, f"{rel} against {schema['$id']}", err.message[:200] if err else "")

    print("\nadditivity: v1.1.0 accepts every v1.0.0 example unchanged but its URI:")
    for rel in ["examples/geoboundaries-cgaz-collection.json", "examples/fieldmaps-index-only-collection.json"]:
        doc = redeclare(load(rel), schema_uri(g11), prefix)
        err = first_error(g11, doc)
        check(err is None, rel, err.message[:200] if err else "")

    print("\nthe v1.1.0 schema refuses what it should:")
    base = load("examples/stlouis-addresses-collection.json")

    def refuses(label, mutate):
        doc = json.loads(json.dumps(base))
        mutate(doc)
        check(not validates(g11, doc), label, "accepted a document it should refuse")

    refuses("range_encoding without `pattern`", lambda d: d.update({"gazetteer:range_encoding": {"separator": "-"}}))
    refuses("range_encoding with an unknown pattern", lambda d: d["gazetteer:range_encoding"].update({"pattern": "whatever"}))
    refuses("a negative max_span", lambda d: d["gazetteer:range_encoding"].update({"max_span": -1}))
    refuses("parity outside the enum", lambda d: d["gazetteer:range_encoding"].update({"parity": "sometimes"}))
    refuses("an unknown range_encoding field", lambda d: d["gazetteer:range_encoding"].update({"nope": 1}))
    refuses("postal_pattern that is not a string", lambda d: d.update({"gazetteer:postal_pattern": 5}))
    refuses("an empty postal_pattern", lambda d: d.update({"gazetteer:postal_pattern": ""}))
    refuses("duplicate entries in classes", lambda d: d.update({"gazetteer:classes": ["a", "a"]}))
    refuses("aliases with neither href nor a table", lambda d: d.update({"gazetteer:aliases": {}}))
    refuses("aliases with BOTH href and an inline table", lambda d: d.update({"gazetteer:aliases": {"href": "./a.json", "folding": {}}}))
    refuses("a non-integer key in labels.levels", lambda d: d["gazetteer:labels"].update({"levels": {"ground": {"en": "x"}}}))
    refuses("an equivalence with fewer than two members", lambda d: d["gazetteer:aliases"]["equivalences"].append(["solo"]))
    refuses("a Collection with no gazetteer-index asset", lambda d: d.update({"assets": {"data": {"href": "./x.parquet", "roles": ["data"]}}}))
    refuses("a gazetteer-index asset with no row_groups", lambda d: [a.pop("gazetteer:row_groups") for a in d["assets"].values() if "gazetteer-index" in a.get("roles", [])])
    refuses("sorting_columns that is not boolean", lambda d: [a.update({"gazetteer:sorting_columns": "yes"}) for a in d["assets"].values() if "gazetteer-index" in a.get("roles", [])])

    print("\ngazetteer:* is still forbidden in Item properties:")
    for label, schema in [("v1.0.0", g10), ("v1.1.0", g11)]:
        item = {"type": "Feature", "stac_extensions": [schema_uri(schema)], "properties": {"gazetteer:levels": [0]}}
        check(not validates(schema, item), f"{label} refuses gazetteer:levels on an Item")

    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed.")
    if FAILURES:
        print("FAILED:\n" + "\n".join(f" - {f}" for f in FAILURES), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
