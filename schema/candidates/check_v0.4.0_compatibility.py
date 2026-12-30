"""Prove what the v0.4.0 candidate does and does not do to existing consumers.

    python schema/candidates/check_v0.4.0_compatibility.py

Exit `0` only if every case below reports the outcome recorded with it. No case
is skipped silently: a case that cannot run prints `NOT TESTED` and the script
exits non-zero, because a check that passes because it did not run is worse
than no check.

🔴 Validation uses `jsonschema` (Draft 2020-12), an established library. No
schema-validation logic is written here.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA_DIR = HERE.parent
REPO = SCHEMA_DIR.parent

V03 = SCHEMA_DIR / "contract-v0.3.schema.json"
V04 = HERE / "contract-v0.4.0-candidate.schema.json"
V03_EXAMPLES = sorted((REPO / "examples" / "v0.3-demo").glob("*.json"))
V04_EXAMPLES = sorted((HERE / "examples").glob("*.json"))

PASS, FAIL, NOT_TESTED = "PASS", "FAIL", "NOT TESTED"


class Bilan:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str, str]] = []

    def say(self, state: str, case: str, detail: str = "") -> None:
        self.lines.append((state, case, detail))
        print(f"[{state:<10}] {case}" + (f" - {detail}" if detail else ""))

    def code(self) -> int:
        return 0 if all(state == PASS for state, _, _ in self.lines) else 1


def _validator(path: Path):
    import jsonschema

    schema = json.loads(path.read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema)


def _errors(validator, document: dict) -> list[str]:
    return [e.message for e in validator.iter_errors(document)]


def _to_candidate_version(document: dict) -> dict:
    """The ONLY change a producer must make to move a record to 0.4.0."""
    moved = copy.deepcopy(document)
    moved["identity"]["schema_version"] = "0.4.0"
    return moved


def main() -> int:
    bilan = Bilan()

    try:
        import jsonschema  # noqa: F401
    except ImportError:
        bilan.say(NOT_TESTED, "jsonschema is not installed", "pip install 'jsonschema>=4.17'")
        return bilan.code()

    if not V04.is_file():
        bilan.say(NOT_TESTED, "the candidate file is absent", "run build_v0.4.0_candidate.py --write")
        return bilan.code()
    if not V03_EXAMPLES:
        bilan.say(NOT_TESTED, "no v0.3 example found", "examples/v0.3-demo/ is empty")
        return bilan.code()

    v03 = _validator(V03)
    v04 = _validator(V04)

    # ---- 1. The published v0.3 examples are still valid v0.3 ---------------
    # If this fails, nothing below means anything: the baseline moved.
    for path in V03_EXAMPLES:
        document = json.loads(path.read_text(encoding="utf-8"))
        errors = _errors(v03, document)
        bilan.say(
            PASS if not errors else FAIL,
            f"baseline: {path.name} validates against v0.3.0",
            "" if not errors else "; ".join(errors[:2]),
        )

    # ---- 2. Each one, version bumped and NOTHING else, validates as 0.4.0 --
    # This is what "additive" means, stated as a test rather than as a claim.
    for path in V03_EXAMPLES:
        document = _to_candidate_version(json.loads(path.read_text(encoding="utf-8")))
        errors = _errors(v04, document)
        bilan.say(
            PASS if not errors else FAIL,
            f"additive: {path.name} with only schema_version bumped validates against 0.4.0",
            "" if not errors else "; ".join(errors[:2]),
        )

    # ---- 3. Version negotiation is REQUIRED, not optional ------------------
    # A 0.3.0 record must NOT validate against 0.4.0, and the reverse. Were it
    # otherwise, a strict consumer could be handed the new block without ever
    # having agreed to it -- the only rupture this extension can cause.
    sample = json.loads(V03_EXAMPLES[0].read_text(encoding="utf-8"))
    bilan.say(
        PASS if _errors(v04, sample) else FAIL,
        "negotiation: an unmodified 0.3.0 record is REJECTED by 0.4.0",
        "the schema_version const is what forces an explicit version agreement",
    )
    bilan.say(
        PASS if _errors(v03, _to_candidate_version(sample)) else FAIL,
        "negotiation: a 0.4.0 record is REJECTED by 0.3.0",
    )

    # ---- 4. The candidate examples ----------------------------------------
    if not V04_EXAMPLES:
        bilan.say(NOT_TESTED, "no candidate example found", "schema/candidates/examples/ is empty")
    for path in V04_EXAMPLES:
        document = json.loads(path.read_text(encoding="utf-8"))
        errors = _errors(v04, document)
        expect_valid = not path.name.startswith("INVALID_")
        ok = (not errors) if expect_valid else bool(errors)
        bilan.say(
            PASS if ok else FAIL,
            f"example: {path.name} is {'accepted' if expect_valid else 'REJECTED'} by 0.4.0",
            "" if ok else ("unexpectedly rejected: " + "; ".join(errors[:2]) if expect_valid else "unexpectedly accepted"),
        )

    # ---- 5. The signed payload still covers the new block ------------------
    # `integrity.payload_hash` covers {identity, provenance, observation,
    # governance}. The extension lives inside `provenance`, so changing it MUST
    # change the digest. A field outside the signature would not.
    import hashlib

    def digest(document: dict) -> str:
        sections = {k: document[k] for k in ("identity", "provenance", "observation", "governance")}
        return hashlib.sha256(
            json.dumps(sections, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    base = _to_candidate_version(sample)
    altered = copy.deepcopy(base)
    altered["provenance"]["comparison_reference"] = {
        "measurement_context_id": "nma-pub-demo",
        "isolation": "requested",
        "reference_scope": "single_account",
        "reference_lifetime": "not_established",
    }
    bilan.say(
        PASS if digest(base) != digest(altered) else FAIL,
        "signature: adding the block CHANGES integrity.payload_hash",
        "unsigned provenance would be worse than none, which is why the block is "
        "inside `provenance` and not a sixth top-level key",
    )

    # ---- 6. The candidate examples are mechanically UNSIGNED ---------------
    # 🔴 They carry a JWS INHERITED from the v0.3 demo so they stay
    # schema-valid. That is a trap unless it is proved, not merely written in a
    # README: the inherited `payload_hash` claim cannot match a document whose
    # hash was recomputed. Anyone treating these as signed is contradicted here.
    import base64

    for path in V04_EXAMPLES:
        document = json.loads(path.read_text(encoding="utf-8"))
        signature = document.get("integrity", {}).get("signature", "")
        parts = signature.split(".")
        if len(parts) != 3:
            bilan.say(NOT_TESTED, f"unsigned: {path.name} carries no three-part JWS")
            continue
        raw = parts[1]
        claims = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        mismatched = claims.get("payload_hash") != document["integrity"]["payload_hash"]
        bilan.say(
            PASS if mismatched else FAIL,
            f"unsigned: {path.name}'s inherited JWS does NOT cover this document",
            "its payload_hash claim differs from the document's -- the signature is "
            "decorative and must never be read as one",
        )

    print()
    counts = {state: sum(1 for s, _, _ in bilan.lines if s == state) for state in (PASS, FAIL, NOT_TESTED)}
    print("  ".join(f"{state}={n}" for state, n in counts.items()))
    print()
    print(
        "This establishes compatibility OF THE SCHEMA with the examples in this "
        "repository. It establishes nothing about consumers outside it, and "
        "nothing about an API that does not emit 0.4.0."
    )
    return bilan.code()


if __name__ == "__main__":
    sys.exit(main())
