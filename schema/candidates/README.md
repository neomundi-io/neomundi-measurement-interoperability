# RGC v0.4.0 — provenance extension, **candidate**

**2026-12-30 · Classification: `PUBLIC` · status: `PROPOSÉ`, not activated.**

⚠ This repository is public, and so is this proposal. It names a measured
**limitation** of the measurement chain in two places — the demonstrated
isolation scope, and the lifetime of a comparison reference. Both are
disclosed on purpose: a limitation a consumer needs in order to read a
record correctly is not something to keep back. No key, no credential, no
prompt, no customer content and no internal topology appears here.

🔴 **Nothing here is produced by the NeoMundi API, and nothing here changes its
behaviour.** This directory holds a candidate for review. Do not validate a
received NeoMundi contract against it, and do not treat its presence as a
statement that `0.4.0` is available — the mistake `SCHEMA_REFERENCES.md` already
records about `0.2.0`, which this repository publishes and the API has never
emitted.

| file | what it is |
|---|---|
| `build_v0.4.0_candidate.py` | **generates** the candidate from `../contract-v0.3.schema.json` by a declared list of deltas. `--check` fails if the file on disk is not what the deltas produce |
| `contract-v0.4.0-candidate.schema.json` | the generated candidate, never hand-edited |
| `check_v0.4.0_compatibility.py` | the compatibility and honesty controls, 27 of them |
| `examples/` | three accepted records and three that must be **rejected** |

---

## 1. Where each need belongs — and most of them are not here

The consolidation reviewed nine provenance needs. 🔴 **Only two reach the public
contract.** Adding every field a verifier might like is how a contract becomes
larger without becoming more useful, and a public contract is not a register of
everything we know.

| need | decided home | why not the public contract |
|---|---|---|
| schema identity and version | **contract** 🟢 *already there* | `identity.schema_version`, `$id` |
| measurement and normalizer version | **contract** 🟢 *already there* | `provenance.measurement_version`, `normalizer_version` |
| explicit representation of what was **not** measured | **contract** 🟢 *already there, and it is the strongest acquis* | `observed_signals.signal_status` (`measured` / `not_measured` / `insufficient_coverage`), `observation_class: not_determinable`, `temporal_boundary.does_not_establish` |
| canonicalisation profile and the signed claims | **documentation** 🟢 *already there* | `SCHEMA_REFERENCES.md` §4 and §4.1 — the `sorted-json-utf8` string is ambiguous on the one point that changes the digest, and prose is where that is resolved |
| coherence of published / embedded / served schema | **documentation** 🟢 *already there* | `SCHEMA_REFERENCES.md` §1.2 and §2 — a schema cannot certify its own distribution |
| **evaluator version and configuration** | **private execution proof** | already decided in `SCHEMA_REFERENCES.md` §3: *"a contract carries the measurement versions, not the evaluator configuration identities"*. A `config_fingerprint` in a public contract would leak evaluator topology and could not be checked by its recipient |
| requested vs recorded vs **applied** parameters | **provenance manifest** + **verifier report** | 🔴 A contract cannot establish that a parameter was *applied*. On a single artifact nothing can. That needs a paired experiment, which is a manifest and a verifier, not a field |
| source artifacts and evidence links | **provenance manifest**, with `integrity.retention_reference` as the hook | listing artifacts in a public contract publishes the shape of private storage |
| **which comparison unit a differential was computed against** | 🔵 **contract — proposed here** | a consumer that cannot tell the comparison unit cannot interpret a delta, and **no field carries it today** |
| **where a transported quantity's number came from** | 🔵 **contract — proposed here**, as a declared, explicitly unattested echo | the distinction `provider_published` / `host_estimate` is already in service in the connectors and stops at the connector boundary |

---

## 2. The two additions, and nothing else

### Both live **inside** `provenance`, and that is the whole design

🔴 `integrity.payload_hash` covers exactly `{identity, provenance, observation,
governance}`. **A sixth top-level key would sit outside the signature, and
unsigned provenance is worse than none.** Control 21 of
`check_v0.4.0_compatibility.py` proves that filling the new block changes the
digest.

Both properties are **optional**: `RgcProvenance.required` is unchanged, so a
producer that can serve the version before it can fill every field is never
forced to invent a value.

### `provenance.comparison_reference`

| field | values | why |
|---|---|---|
| `measurement_context_id` | the caller's value, or `null` | echoed verbatim. 🔴 never invented: *isolation is requested, never inferred* |
| `isolation` | `requested` · `shared_default` | 🔴 `shared_default` is **not a weaker isolation**; it is the absence of isolation, named. Two records that both omit the context share one history |
| `reference_scope` | `single_account` · `not_established` | 🔴 `single_account` is the **only** scope demonstrated as of 2026-12-30, and it was measured on a single measurement account. Isolation between two accounts is an undemonstrated generalisation, and a producer that has not demonstrated it must write `not_established` |
| `reference_lifetime` | `sliding_window` · `fixed_window` · `not_established` · `null` | 🔴 the measured bounds are a **sliding** window between **15 and 66 minutes**. No exact value exists. A field publishing one would invent it, so the enum offers no number to publish |

### `provenance.declared_by_caller`

A closed echo block whose **first required field says it is not attested**:

```json
"attestation": "none: every value in this block was supplied by the caller and is echoed unverified"
```

🔴 That sentence is a `const` in the schema, not prose in a README. A parser
reads it; a README it never opens cannot protect it. Removing it makes the
document invalid — `examples/INVALID_03_attestation_removed.json`.

It carries `connector_name`, `connector_version`, and `quantity_sources`
(`field`, `source`, `basis`). The `source` enum is
`provider_published · host_estimate · caller_declared · not_established` — **the
vocabulary already in service** in `n8n-nodes-neomundi` (`TokenSource`). A new
synonym for an existing distinction is how two systems start disagreeing about
the same word.

---

## 3. The four traps, and how each is closed

Taken from the retro-compatibility matrix NeoMundi established in December 2026
for an internal evaluator contract. 🔴 **Reused, not re-derived**: a second
doctrine for the same problem is a second source of truth.

| trap | what would break | what the candidate does |
|---|---|---|
| a non-measure published as `0.0` or `false` | a consumer reads "safe" where nothing was measured | every absence is `null` or a `not_established` enum member. `isolation: false` is **rejected** — `examples/INVALID_01` |
| an invented confidence score | a consumer turns it into a probability | **no score of any kind** is added. The blocks carry names and enum members, never numbers |
| a homonym | collision with a field of the same name elsewhere | `comparison_reference`, not `context`; `declared_by_caller`, not `provenance`; `quantity_sources`, not `sources` |
| a fabricated category | the shape of a measurement with none of its content | `source` is a **closed enum**; `probably_the_provider` is rejected — `examples/INVALID_02` |

---

## 4. The one rupture, and the parade

A **strict consumer** — one that rejects an unknown field — breaks if the block
arrives without it having agreed. Three parades, in that matrix's order of preference:

1. 🟢 **Version negotiation** — the block is served only to a client that asked
   for `0.4.0`. **This is the parade retained.** Controls 13 and 14 prove it is
   enforced by the document and not by goodwill: an unmodified `0.3.0` record is
   **rejected** by `0.4.0`, and a `0.4.0` record is **rejected** by `0.3.0`. The
   `schema_version` `const` is what makes the agreement explicit.
2. a new top-level key — rejected here: it would fall **outside the signature**.
3. ❌ changing an existing field — never.

🔴 **`0.4.0` is the next identifier, and `0.2.0` is not reused.** This
repository already publishes a *different* document under
`$id …/rgc/0.2.0/…` which the API never produced; reusing it would give a second
document under one `$id`, the defect of `SCHEMA_REFERENCES.md` §2.3.

---

## 5. Running the controls

```bash
pip install 'jsonschema>=4.17'
python schema/candidates/build_v0.4.0_candidate.py --check
python schema/candidates/check_v0.4.0_compatibility.py
```

Measured on 2026-12-30: **27 PASS, 0 FAIL, 0 NOT TESTED**, exit `0`.
A case that cannot run prints `NOT TESTED` and the script exits non-zero —
a check that passes because it did not run is worse than no check.

---

## 6. What this establishes, and what it does not

🟢 Established:

- the candidate is **exactly** `contract-v0.3.schema.json` plus four enumerable
  deltas, re-derivable by anyone running `--check`;
- all six published `v0.3-demo` records validate against it with **only**
  `identity.schema_version` changed — that is what *additive* means here, stated
  as a test rather than as a claim;
- version negotiation is enforced in **both** directions;
- filling the block changes `integrity.payload_hash`;
- the example records are mechanically **unsigned**, proved by the mismatch
  between their inherited JWS claim and their own hash.

🔴 Not established, and none of it should be inferred:

- **nothing about consumers outside this repository.** The compatibility matrix
  covers the six examples committed here. A real consumer's strictness is not
  knowable from a schema;
- **nothing about the API.** 🔴 What was measured is the **schema its endpoint
  serves** — `0.3.0` — and that is not the same statement as *what it
  emits*: a service's published schema is not proof of the bytes it writes. No
  contract was emitted here under any version, no code was changed and no route
  was touched — emitting one needs a Tier 03 key and bills an observation;
- **nothing about isolation between two accounts.** `reference_scope` can
  *express* that scope; the schema does not demonstrate it, and the measurement
  that exists was made on a single account;
- **nothing about the exact lifetime of a reference.** Bounds only, 15 to 66
  minutes, sliding.

## 7. The decision this needs

Whether to **serve** `0.4.0` under version negotiation is not a schema question
and is not decided here. It requires a backend change, a negotiation mechanism,
and an owner. Until then this directory is a proposal, and the API's behaviour
is unchanged.
