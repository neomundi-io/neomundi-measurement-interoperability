"""Consumer reference — runnable end-to-end demo.

Usage:
    # Fully offline, zero network calls, zero live server needed:
    #   - the two signed 0.1.0 contracts under examples/, against
    #     schema/contract-v0.1.schema.json and the production public JWKS
    #     (fixtures/public_jwks.json);
    #   - the six 0.3.0 demo contracts under examples/v0.3-demo/, against
    #     schema/contract-v0.3.schema.json and the DEMO public JWKS
    #     (fixtures/demo_jwks_v0.3.json). Those six are signed with a
    #     throwaway demo key, never with a production key.
    python -m rgc_consumer_demo.cli --offline

    # Live, against a running NeoMundi instance, for an already-emitted
    # contract (fetched schema/jwks over the network):
    python -m rgc_consumer_demo.cli --base-url https://api.neomundi.io --contract-file my_contract.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .connector import ContractRejected, process_contract
from .storage import ReceiptStore
from .validate import fetch_schema

_PKG_DIR = Path(__file__).resolve().parent
_FIXTURES_DIR = _PKG_DIR / "fixtures"
# consumer-reference/rgc_consumer_demo/cli.py -> repo root -> examples/ | schema/
_REPO_ROOT = _PKG_DIR.parent.parent
_EXAMPLES_DIR = _REPO_ROOT / "examples"
_V03_DEMO_DIR = _EXAMPLES_DIR / "v0.3-demo"
_SCHEMA_DIR = _REPO_ROOT / "schema"
_JWKS_PATH = _FIXTURES_DIR / "public_jwks.json"
_DEMO_JWKS_V03_PATH = _FIXTURES_DIR / "demo_jwks_v0.3.json"

# Contract versions the NeoMundi API has actually emitted, and the schema
# file of this repository that matches each one. 0.2.0 is deliberately
# absent: schema/contract-v0.2.schema.json was published here but the API
# never produced a 0.2.0 contract (see SCHEMA_REFERENCES.md).
_SCHEMA_PATHS = {
    "0.1.0": _SCHEMA_DIR / "contract-v0.1.schema.json",
    "0.3.0": _SCHEMA_DIR / "contract-v0.3.schema.json",
}


def _read_json(path: Path) -> dict:
    # utf-8-sig: real NeoMundi-emitted contract files may carry a UTF-8 BOM
    # (observed on the published examples); plain utf-8 would fail to parse
    # them. This does not touch contract content in any way.
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _declared_version(contract: dict) -> object:
    return (contract.get("identity") or {}).get("schema_version")


def _local_schema_for(contract: dict) -> dict | None:
    path = _SCHEMA_PATHS.get(_declared_version(contract))
    return _read_json(path) if path is not None else None


def _load_offline_batches() -> list[tuple[list[dict], dict]]:
    """(contracts, jwks) batches. Each contract is validated against the
    schema of the version it declares; the demo key never verifies the
    production examples, and the production key never verifies the demo."""
    return [
        (
            [_read_json(p) for p in sorted(_EXAMPLES_DIR.glob("*.json"))],
            _read_json(_JWKS_PATH),
        ),
        (
            [_read_json(p) for p in sorted(_V03_DEMO_DIR.glob("*.json"))],
            _read_json(_DEMO_JWKS_V03_PATH),
        ),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NeoMundi Measurement Interoperability Contract (RGC 0.1.0 / 0.3.0) — consumer reference demo")
    parser.add_argument(
        "--base-url", default="http://localhost:8000",
        help="NeoMundi base URL (public endpoints only, no API key)",
    )
    parser.add_argument(
        "--offline", action="store_true",
        help="Run fully offline: bundled public examples + local schema/JWKS, no network",
    )
    parser.add_argument("--contract-file", help="Path to a single contract JSON file to process")
    parser.add_argument("--schema-file", help="Local JSON Schema file (skip fetching from base-url)")
    parser.add_argument("--jwks-file", help="Local JWKS file (skip fetching from base-url)")
    parser.add_argument("--db", default="rgc_consumer_receipts.db", help="Receipt store path")
    args = parser.parse_args(argv)

    store = ReceiptStore(args.db)

    if args.offline:
        batches = _load_offline_batches()
        base_url = None
    elif args.contract_file:
        contract = _read_json(Path(args.contract_file))
        jwks = _read_json(Path(args.jwks_file)) if args.jwks_file else None
        base_url = args.base_url
        batches = [([contract], jwks)]
    else:
        parser.error("Pass --offline, or --contract-file <path> to a real emitted contract.")
        return 2

    exit_code = 0
    for contracts, jwks in batches:
        for contract in contracts:
            exit_code |= _process_one(contract, args, base_url, jwks, store)

    print(f"\n{len(store.all())} receipt(s) stored in {args.db}")
    return exit_code


def _select_schema(contract: dict, args: argparse.Namespace, base_url: str | None) -> dict | None:
    """The schema a contract is validated against.

    --schema-file wins. Offline, the repository schema matching the declared
    version is used. Live, the served schema is fetched; the API serves only
    its CURRENT version, so a contract signed under an earlier version
    (0.1.0 once 0.3.0 is deployed) falls back to the repository schema of
    the version it declares. No fallback for an unknown version: the
    connector then rejects it on the version check.
    """
    if args.schema_file:
        return _read_json(Path(args.schema_file))
    if base_url is None:
        return _local_schema_for(contract)
    served = fetch_schema(base_url)
    declared = _declared_version(contract)
    if served.get("version") != declared:
        local = _local_schema_for(contract)
        if local is not None:
            print(
                f"[note] served schema is {served.get('version')!r}, contract declares "
                f"{declared!r}: validating against schema/{_SCHEMA_PATHS[declared].name}"
            )
            return local
    return served


def _process_one(contract, args, base_url, jwks, store) -> int:
    rid = contract.get("identity", {}).get("request_id", "?")
    try:
        schema = _select_schema(contract, args, base_url)
        if schema is None:
            raise ContractRejected(
                f"No schema known for declared schema_version {_declared_version(contract)!r}."
            )
        result = process_contract(
            contract, base_url=base_url, schema=schema, jwks=jwks, store=store
        )
        print(
            f"[OK] {rid} (schema {result.receipt.schema_version}): "
            f"hash_match={result.receipt.hash_match} "
            f"signature_valid={result.receipt.signature_valid} "
            f"-> routing={result.routing.action.value} ({result.routing.reason})"
        )
        return 0
    except ContractRejected as exc:
        print(f"[REJECTED] {rid}: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
