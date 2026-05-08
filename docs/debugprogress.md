# Debug Progress — Step 15 Bug Bash

Updated after every fix. Reference `debuglist.md` for the full plan for each bug.
Fix order follows Group A → B → C → D (dependencies flow downward).

---

## Status legend

| Symbol | Meaning |
|--------|---------|
| `[ ]` | Not started |
| `[~]` | In progress |
| `[x]` | Fixed and verified |

---

## Group A — Backend principle violations

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-10 | Shadow mode must block `POST /workloads/{id}/runs` (principle #3) | `[ ]` | — |
| BUG-12 | Auto-demotion writes `user_id = NULL` in ModeChange audit row | `[ ]` | — |

---

## Group B — Backend API gaps

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-01 | `recommendation/apply` endpoint missing | `[ ]` | — |
| BUG-11 | No GET endpoint for mode-change history | `[ ]` | — |

---

## Group C — Reporting and validation correctness

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-09 | Rolling variance only 7-day; 30d and 90d never computed | `[ ]` | — |
| BUG-06 | CSV export omits variance columns (principle #4) | `[ ]` | — |
| BUG-07 | PDF export omits actual variance data (principle #4) | `[ ]` | — |
| BUG-08 | JSON export silently falls back to CSV (no error, no implementation) | `[ ]` | — |

---

## Group D — SDK and CLI alignment

> Do not start Group D until Group A–C backend contracts are stable.

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-02 | SDK `WorkloadSubmit` marks required backend fields as Optional | `[ ]` | — |
| BUG-03 | SDK `RunReport` missing `started_at`; wrong field names | `[ ]` | — |
| BUG-05 | SDK `ShadowSavingsReport` all field names wrong → CLI crash | `[ ]` | — |
| BUG-04 | No `carbonctl run-report` command | `[ ]` | — |

---

## Summary

```
Total bugs : 12
Fixed      : 0
In progress: 0
Remaining  : 12
```

---

## Fix log

_Entries added here as each bug is resolved._

<!--
Format:
### BUG-XX — <one-liner>
- **Fixed**: YYYY-MM-DD
- **Commit**: <hash> <message>
- **What changed**: one sentence on root cause + fix
- **Verified by**: test name(s) that now pass
-->
