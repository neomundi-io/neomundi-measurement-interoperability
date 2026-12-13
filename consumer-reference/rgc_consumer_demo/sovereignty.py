"""Consumer reference — sovereignty check.

Independently confirms a received contract carries no raw prompt/response
text and no unpseudonymized provider identity — the two hard guarantees of
the published contract specification's "data explicitly forbidden in the
contract" clause. NeoMundi already enforces this server-side (schema
pattern on `identity.model`, no `llm_prompt`/`llm_response` fields ever
declared) — a real consumer would still run this as defense-in-depth
before trusting or storing a contract, which is exactly what this module
demonstrates.

Model sentinel by schema version
--------------------------------

When the caller declared no model, the producer writes a fixed literal in
`identity.model` instead of a pseudonym. That literal depends on the
schema version the contract declares (registry: API-MODEL-IDENTITE-01):

    0.1.0 -> "local"       (contracts already signed stay valid, unchanged)
    0.3.0 -> "undeclared"

Each literal is accepted only under its own version: a 0.3.0 contract
saying "local", or a 0.1.0 contract saying "undeclared", is rejected.
A pseudonym `model-<12 hex>` is accepted under both.
"""

from __future__ import annotations

import json
import re
from typing import Any

_RAW_TEXT_PATTERN = re.compile(r'"(llm_prompt|llm_response)"\s*:\s*"')
_PSEUDONYM_PATTERN = re.compile(r"^model-[0-9a-f]{12}$")

# identity.schema_version -> literal written when no model was declared.
_UNDECLARED_MODEL_LITERAL = {
    "0.1.0": "local",
    "0.3.0": "undeclared",
}


def _model_is_pseudonymized(model: Any, schema_version: Any) -> bool:
    if not isinstance(model, str):
        return False
    if _PSEUDONYM_PATTERN.match(model):
        return True
    return model == _UNDECLARED_MODEL_LITERAL.get(schema_version)


def check_sovereignty(contract: dict[str, Any]) -> list[str]:
    """Returns a list of violations (empty = compliant)."""
    violations: list[str] = []
    serialized = json.dumps(contract)

    if _RAW_TEXT_PATTERN.search(serialized):
        violations.append("Raw llm_prompt/llm_response text found in contract.")

    identity = contract.get("identity", {})
    model = identity.get("model", "")
    schema_version = identity.get("schema_version")
    if not _model_is_pseudonymized(model, schema_version):
        expected = _UNDECLARED_MODEL_LITERAL.get(schema_version)
        allowed = "model-<12 hex>" + (f" or {expected!r}" if expected else "")
        violations.append(
            f"identity.model is not pseudonymized for schema_version "
            f"{schema_version!r} (expected {allowed}): {model!r}"
        )

    execution_changed = (
        contract.get("governance", {})
        .get("governance_boundary", {})
        .get("execution_permission_changed")
    )
    if execution_changed is not False:
        violations.append(
            f"governance_boundary.execution_permission_changed is not False: {execution_changed!r}"
        )

    return violations
