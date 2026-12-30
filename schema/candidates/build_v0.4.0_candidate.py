"""Derive the RGC v0.4.0 CANDIDATE schema from the published v0.3.0 document.

    python schema/candidates/build_v0.4.0_candidate.py --check
    python schema/candidates/build_v0.4.0_candidate.py --write

🔴 **The candidate is generated, never hand-edited.** v0.3.0 is 105 KB; a
hand-written "almost the same" document is how two different schemas end up
sharing one `$id` -- the defect recorded in `SCHEMA_REFERENCES.md` §2.3. This
script applies a *declared, enumerable* list of deltas and nothing else, and
`--check` fails if the file on disk is not what the deltas produce.

The deltas, in full:

1. `$id`, `version` and `identity.schema_version.const` move to `0.4.0`.
2. `$defs.RgcProvenance` gains **two optional properties**, and nothing is
   removed, renamed or retyped.
3. `$defs` gains the two definitions those properties reference.
4. The top-level `description` names the candidate status.

Everything else -- `additionalProperties: false` everywhere, the `allOf`
cross-field constraints, the five signed claims, the canonicalisation profile,
every existing field and its type -- is carried over untouched.

🔴 Why the extension goes INSIDE `provenance` and not at the top level:
`integrity.payload_hash` covers exactly `{identity, provenance, observation,
governance}`. A sixth top-level key would be **outside the signature**, and
unsigned provenance is worse than none.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "contract-v0.3.schema.json"
TARGET = HERE / "contract-v0.4.0-candidate.schema.json"

CANDIDATE_VERSION = "0.4.0"

#: 🔴 The vocabulary is the one already in service in the connectors
#: (`TokenSource` in `n8n-nodes-neomundi`: provider_published / n8n_estimate /
#: caller_declared). A new synonym for an existing distinction is how two
#: systems start disagreeing about the same word.
QUANTITY_SOURCE = [
    "provider_published",
    "host_estimate",
    "caller_declared",
    "not_established",
]

COMPARISON_REFERENCE = {
    "type": ["object", "null"],
    "additionalProperties": False,
    "required": ["isolation", "reference_scope"],
    "description": (
        "Which comparison unit a differential signal in this record was computed "
        "against. `null` when the producing service does not publish one. A "
        "consumer that cannot tell the comparison unit cannot interpret a delta, "
        "and today no field carries it."
    ),
    "properties": {
        "measurement_context_id": {
            "type": ["string", "null"],
            "maxLength": 200,
            "description": (
                "The value the CALLER supplied on the request, echoed verbatim. "
                "`null` when the caller supplied none. 🔴 Never a value this "
                "service invented: isolation is requested, never inferred."
            ),
        },
        "isolation": {
            "type": "string",
            "enum": ["requested", "shared_default"],
            "description": (
                "`requested` when the caller supplied a context identifier. "
                "`shared_default` when it did not, and this record therefore "
                "shares one history with every other record that also omitted "
                "it. 🔴 `shared_default` is NOT a weaker form of isolation; it "
                "is the absence of isolation, named."
            ),
        },
        "reference_scope": {
            "type": "string",
            "enum": ["single_account", "not_established"],
            "description": (
                "The scope over which the isolation holds. 🔴 `single_account` "
                "is the ONLY scope demonstrated as of 2026-12-30, on one "
                "measurement account; isolation between two accounts is an "
                "undemonstrated generalisation, and a producer that has not "
                "demonstrated it must write `not_established`."
            ),
        },
        "reference_lifetime": {
            "type": ["string", "null"],
            "enum": ["sliding_window", "fixed_window", "not_established", None],
            "description": (
                "How the reference expires. 🔴 `not_established` is the honest "
                "value when only bounds are known. As of 2026-12-30 the "
                "measured bounds are a SLIDING window between 15 and 66 "
                "minutes; no exact value exists, and any field publishing one "
                "would be inventing it."
            ),
        },
    },
}

DECLARED_BY_CALLER = {
    "type": ["object", "null"],
    "additionalProperties": False,
    "required": ["attestation"],
    "description": (
        "Values the CALLER declared, echoed so a consumer can see them -- and "
        "named so no consumer can read them as attested. 🔴 This block is "
        "deliberately not a provenance guarantee: `attestation` says so in the "
        "document itself rather than in prose a parser never reads."
    ),
    "properties": {
        "attestation": {
            "type": "string",
            "const": "none: every value in this block was supplied by the caller and is echoed unverified",
        },
        "connector_name": {
            "type": ["string", "null"],
            "maxLength": 200,
            "description": "As declared by the caller. Not installed, not resolved, not checked.",
        },
        "connector_version": {
            "type": ["string", "null"],
            "maxLength": 100,
            "description": (
                "As declared by the caller. 🔴 A declared version is not the "
                "content installed: a catalogue declaring 0.1.0 while the index "
                "served 0.1.1 is a real, measured case."
            ),
        },
        "quantity_sources": {
            "type": ["array", "null"],
            "description": (
                "Per transported quantity, where its number came from. 🔴 The "
                "distinction that matters is `provider_published` against "
                "`host_estimate`: an estimate presented as a provider count is "
                "the defect this block exists to make visible."
            ),
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["field", "source"],
                "properties": {
                    "field": {"type": "string", "maxLength": 200},
                    "source": {"type": "string", "enum": QUANTITY_SOURCE},
                    "basis": {
                        "type": ["string", "null"],
                        "maxLength": 500,
                        "description": (
                            "The field name the number was read from, where the "
                            "caller knows it. A field name is machine-readable; "
                            "a judgement is not."
                        ),
                    },
                },
            },
        },
    },
}

CANDIDATE_DESCRIPTION_SUFFIX = (
    " ⚠ CANDIDATE, version 0.4.0: published for review and NEVER produced by the "
    "NeoMundi API. Do not validate a received NeoMundi contract against this "
    "document, and do not treat its presence as a statement that 0.4.0 is "
    "available. It is served, if ever, only under explicit version negotiation."
)


def build() -> dict:
    schema = json.loads(SOURCE.read_text(encoding="utf-8"))

    schema["$id"] = f"https://schemas.neomundi.io/rgc/{CANDIDATE_VERSION}/contract.schema.json"
    schema["version"] = CANDIDATE_VERSION
    schema["description"] = schema["description"] + CANDIDATE_DESCRIPTION_SUFFIX
    schema["$defs"]["RgcIdentity"]["properties"]["schema_version"]["const"] = CANDIDATE_VERSION

    provenance = schema["$defs"]["RgcProvenance"]
    # Additive only: `required` is NOT extended, so a 0.4.0 contract that
    # carries neither block is still valid. A producer able to serve the
    # version before it can fill every field must not be forced to invent one.
    provenance["properties"]["comparison_reference"] = {
        "$ref": "#/$defs/RgcComparisonReference"
    }
    provenance["properties"]["declared_by_caller"] = {"$ref": "#/$defs/RgcDeclaredByCaller"}

    schema["$defs"]["RgcComparisonReference"] = COMPARISON_REFERENCE
    schema["$defs"]["RgcDeclaredByCaller"] = DECLARED_BY_CALLER

    return schema


def serialise(schema: dict) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="write the candidate file")
    group.add_argument("--check", action="store_true", help="fail if the file is not current")
    arguments = parser.parse_args(argv)

    produced = serialise(build())

    if arguments.write:
        TARGET.write_text(produced, encoding="utf-8", newline="\n")
        print(f"written: {TARGET}")
        return 0

    if not TARGET.is_file():
        print(f"MISSING: {TARGET}", file=sys.stderr)
        return 1
    if TARGET.read_text(encoding="utf-8") != produced:
        print(
            f"STALE: {TARGET} is not what the declared deltas produce from "
            f"{SOURCE.name}. Re-run with --write.",
            file=sys.stderr,
        )
        return 1
    print(f"ok: {TARGET.name} is exactly v0.3.0 plus the declared deltas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
