# Source Evidence: [Document Title]

> **Document**: `[path to the spec/GDD this matrix backs]`
> **External system**: [what is being described — original game, library, protocol, platform]
> **Date**: [date]
> **Author**: [who wrote the claims]

Claims are classified, not asserted. A FACT without a row in this matrix is
an UNKNOWN. See `/process-verify:claim-check` for the discipline.

---

## How to Read This Matrix

- **One row = one clause.** Compound or symmetric statements are split —
  "probes at center±8" is two rows (left/right), because tidy symmetry often
  hides actual asymmetry.
- **Source is an artifact, not memory**: a dump, emulator measurement, log
  file, command output — with a path the reader can open. Page/line/offset
  references to primary sources count; the model's recollection does not.
- **Control example is numeric**: concrete input → concrete output, not a
  restatement of the claim.

## Claim Classes

| Class | Meaning |
|---|---|
| FACT | Objective behavior of the source system. Requires evidence |
| INFERENCE | Interpretation of behavior ("why", "how it feels"). Labeled, never proven |
| DECISION | Our project choice. Needs no source, but never masquerades as FACT |
| UNKNOWN | Not known. Legitimate content — must carry a probe |

## Statuses

| Status | Set by |
|---|---|
| unverified | author — claim written, evidence missing or unchecked |
| measured | instrument — a tool-produced artifact (emulator trace, probe run) |
| reviewed | independent reviewer — spec-vs-source review, not the author |
| disputed | anyone — contradiction found; blocks approval until resolved |
| open | author — no evidence yet; the probe in Details is mandatory |

`measured` and `reviewed` are never set by the author of the claim.

---

## Evidence Matrix

| ID | Class | Claim (single clause) | Source artifact | Status |
|----|-------|----------------------|-----------------|--------|
| EV-1 | FACT | Enemy collision probe across course: left sample at center − 8 px | `Logs/griever-probes/trace-center80.txt` | measured |
| EV-2 | FACT | Enemy collision probe across course: right sample at center + 7 px | `Logs/griever-probes/trace-center80.txt` | measured |
| EV-3 | UNKNOWN | Hitpoints of the heavy tank variant | — | open |

## Details by ID

### EV-1

- **Verification method**: emulator trace, Griever `Check_Obj` upward branch
- **Control example**: tank center x=80 → left probe at x=72
- **Edge case**: corridor exactly 16 px wide is passable
- **Probe**: —

### EV-2

- **Verification method**: same trace, downward branch — asymmetric with EV-1
- **Control example**: tank center x=80 → right probe at x=87
- **Edge case**: sprite flush against right wall does not clip
- **Probe**: —

### EV-3

- **Probe**: measure with a damage-counter hack in emulator: count hits to
  kill at point blank, log to `Logs/heavy-hp.txt`

*(The rows above are a filled example — replace with real claims.)*

---

## Contract-Critical Claims

List the IDs that become numeric contracts for implementation (collision
geometry, timers, tables, operation order):

- [EV-1, EV-2, ...]

**Readiness gate**: the backed document may not move to Approved while any
contract-critical FACT is `unverified` or `disputed`. A `refuted` verdict on
a contract-critical claim blocks approval regardless of everything else.

## Interpretation Layer

Sections of the backed document that describe purpose, feel, or design intent
are INFERENCE by definition. They must not be cited as the basis for numeric
contracts. This separation is the point of the matrix: mechanical truth in
the table, interpretation in prose, never mixed.

---

## Review Record

| Reviewer | Date | Sample checked | Verdicts (supported/refuted/unverifiable) | Result |
|---|---|---|---|---|
| [independent reviewer, not the author] | | [all contract-critical + 20–30% random sample] | [per-claim list] | gate passed/failed/pending |

---

*Used for: factual documents about external systems (reverse-engineering
specs, library behavior contracts, protocol descriptions)*
*Location: next to the backed document, e.g. `design/[name]-evidence.md`*
