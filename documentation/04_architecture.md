# 04 — System Architecture: SCHOLARTRACE

**Architectural Style:** Simple Modular Monolith (Offline-First, Single-Machine Deployment)  
**Authoritative Logic Owner:** FastAPI Python Backend (the React frontend never decides correctness independently).

---

## 1. High-Level Architecture Diagram

```mermaid
flowchart TD
    User(["User / Analyst / Judge"])
    UI["React + Vite Frontend\n(Tailwind CSS, React Flow, Axios)"]
    API["FastAPI REST API Layer\n(Pydantic Validation & Routing)"]

    subgraph Core["Modular Monolith Core Engine (Python)"]
        M1["Module A: Input Validation\n& Event Format Adapter"]
        M2["Module B: Message Graph Builder\n& Cycle/Orphan Isolation"]
        M3["Module C: Field-State Engine\n(Independent fee & deadline)"]
        M4["Module D: Discrepancy Detection\n(Compare vs Active Office Version)"]
        M5["Module E: Correction Grouping\n& Minimal Note Generator"]
        M6["Module F: Office Update &\nNote Withdrawal Manager"]
    end

    Repo["Repository / Persistence Layer\n(sqlite3 or SQLAlchemy)"]
    DB[("Local SQLite Database\nPRAGMA foreign_keys = ON")]

    User --> UI
    UI <-->|"Local REST (127.0.0.1)"| API
    API --> M1
    M1 --> M2
    M2 --> M3
    M3 --> M4
    M4 --> M5
    API --> M6
    M6 --> M3
    M1 & M2 & M3 & M4 & M5 & M6 <--> Repo
    Repo <--> DB
```

---

## 2. Component Diagram & Responsibilities

| Layer / Module | Responsibility | Owns Business Rules? | Key Inputs | Key Outputs |
|---|---|---|---|---|
| **Frontend (`React` + `Vite`)** | File upload UI, dashboards, React Flow tree rendering, dispute/note tables, office-update form, audit timeline, local report download. | **No** (display & interaction only) | User actions, JSON API responses | HTTP requests, rendered views |
| **API Layer (`FastAPI` + `Pydantic`)** | HTTP routing, request parsing, DTO schema checks, structured error translation, transaction boundary orchestration. | Routing/contract validation only | HTTP requests, uploaded files | Typed JSON responses, HTTP codes |
| **Ingestion Adapter** | Maps event-issued JSON/CSV format into canonical internal domain records without leaking raw file quirks downstream. | Format translation only | Raw JSON/CSV bytes | Canonical office records, messages, edits |
| **Module A: Input Validation** | Validates required IDs, types, edit operations (`SET`/`DELETE`), duplicate IDs, conflicting duplicates, scholarship existence. | **Yes** | Canonical records | Validated records, rejection errors, duplicate review cases |
| **Module B: Graph Builder** | Builds directed parent→child adjacency lists per scholarship; identifies roots, missing parents, self-loops, cycles, cross-scholarship links, and poisoned subtrees. | **Yes** | Validated messages | Valid topological order per scholarship, isolated `review_cases` |
| **Module C: Field-State Engine** | Propagates `fee` and `deadline` states independently along valid trees honoring inheritance, explicit `SET`, explicit `DELETE`, and origin tracking. | **Yes** | Valid topo order, `field_edits` | Complete `field_states` per `(message_id, field_name)` |
| **Module D: Discrepancy Detection** | Compares effective field state against active `office_records` version; assigns `CORRECT`, `INCORRECT`, `UNKNOWN`, or `REQUIRES_REVIEW`. | **Yes** | `field_states`, active office record | Classified field evaluations + explanations |
| **Module E: Correction Grouping** | Groups valid affected message IDs by `(scholarship_id, field_name, originating_edit_id, status_category)` and produces 1 minimal note per group. | **Yes** | Classified field evaluations | `correction_groups`, `correction_notes` |
| **Module F: Office Update Manager** | Appends new immutable `office_records` version, triggers deterministic re-evaluation, diffs prior active notes vs new groups, marks obsolete notes `WITHDRAWN` with reason, logs audit events. | **Yes** | Office update request, DB history | New version, updated states, withdrawn/kept/created notes, audit logs |
| **Persistence Layer (`SQLite`)** | ACID transactions, foreign keys, unique constraints, historical versioning, deterministic reads. | Data integrity constraints | Domain entities | Persisted rows |

---

## 3. Data-Flow Diagram (End-to-End Processing Lifecycle)

```mermaid
flowchart LR
    A["1. Upload Local\nEvent File(s)"] --> B["2. Adapter & Validation\n(Canonicalize + Dedupe)"]
    B -->|"Rejected rows"| E1["Import Error Report"]
    B -->|"Duplicate conflicts"| R1["Review Cases"]
    B -->|"Valid records"| DB1[("Persist Raw &\nOffice v1")]

    DB1 --> C["3. Graph Reconstruction\n(Per Scholarship)"]
    C -->|"Missing parent /\nCycle / Cross-sch."| R2["Review Cases\n(REQUIRES_REVIEW)"]
    C -->|"Valid Trees\n(Sorted Topo Order)"| D["4. Field-State Engine\n(fee & deadline)"]

    D --> F["5. Discrepancy Detection\n(vs Active Office Version)"]
    F --> G["6. Correction Grouping\n(1 Note per Origin+Field)"]
    G --> H[("Persist States, Groups,\nNotes & Audit Logs")]
    H --> I["7. Serve UI Views\n& Local Exports"]

    J["8. Office Update Request"] --> K["Append Office v(n+1)"]
    K --> D
    G -->|"Diff vs Prior\nActive Notes"| L["Withdraw Obsolete Notes\n+ Log Reasons"]
    L --> H
```

---

## 4. Processing Lifecycle States

### 4.1 Import & Analysis Lifecycle
1. **`IMPORTED`:** Raw office records, messages, and explicit field edits persisted; validation errors recorded.
2. **`ANALYZED`:** Graph built, invalid components isolated into `review_cases`, valid `field_states` computed, discrepancies classified, minimal `correction_groups` and `correction_notes` generated, audit event recorded.
3. **`RE_EVALUATED` (Office Update):** New immutable `office_records` version appended; Modules C–E re-run deterministically; obsolete `ACTIVE` notes transitioned to `WITHDRAWN` with explicit reason; unchanged active notes retained; newly failing origins receive new `ACTIVE` notes; audit entries appended.

### 4.2 Correction Note Lifecycle
```mermaid
stateDiagram-v2
    [*] --> ACTIVE: New qualifying discrepancy / unknown group
    ACTIVE --> ACTIVE: Still valid after office update (official value ref updated if needed)
    ACTIVE --> WITHDRAWN: Office update resolves effective value to CORRECT
    WITHDRAWN --> [*]: Immutable historical record preserved
```
*(If a later office update v3 reverts the official value back so the same origin becomes incorrect again, see AMB-11: recommended safe design creates a **new** `ACTIVE` note linked to v3 rather than erasing the v2 withdrawal record.)*

---

## 5. Error-Handling & Resilience Design

| Failure Category | Example | Handling Strategy | Transaction Effect |
|---|---|---|---|
| **Malformed File / Payload** | Invalid JSON syntax, missing required headers | Return HTTP `400` / `422` with clear error code & message; zero DB writes. | Full rollback |
| **Row-Level Validation Error** | Blank `message_id`, invalid `operation` | Collect structured row error; skip invalid record cleanly per event rule; show in Import Summary. | Valid rows saved only if batch mode allows; clarify policy during event |
| **Conflicting Duplicate `message_id`** | Two rows share `M12` with different fee/parent | Do not pick first/last; quarantine all variants into `review_cases` (`REQUIRES_REVIEW`). | Persisted in review queue |
| **Broken / Circular Graph Component** | Missing parent `M99`, cycle `A→B→A`, cross-scholarship edge | Isolate affected nodes and reachable descendants as `REQUIRES_REVIEW`; continue valid trees. | Persisted; analysis succeeds |
| **Unknown `scholarship_id` on Query** | `GET /api/tree/UNKNOWN` | Return HTTP `404` JSON error. | Read-only |
| **Invalid Office Update** | Negative/non-numeric fee, no changed fields, missing scholarship | Return HTTP `404` or `422`; do not bump office record version. | No DB mutation |
| **Unexpected Internal Error** | Disk full, SQLite lock | Catch at API boundary; rollback active transaction; return HTTP `500` with safe message and log internally. | Full rollback |

---

## 6. Architectural Guardrails (Anti-Patterns to Avoid)

1. **No frontend correctness logic:** React only renders backend-computed statuses, counts, groups, and note text.
2. **No implicit `NULL` overloading:** Never store omitted inheritance and explicit deletion identically.
3. **No recursive DFS without cycle guards:** Always use iterative BFS/Kahn's topological sorting so large trees or cycles cannot crash Python's recursion limit.
4. **No in-place mutation of official records or withdrawn notes:** Every office change creates a new version row.
5. **No reliance on upload/set iteration order:** Sort every list deterministically by canonical IDs.
6. **No tight coupling to guessed file columns:** Keep all event-format parsing inside a single thin Adapter module so event-day adjustments take minutes.

---

## 7. Consistency Check Against Official Problem Statement

- [x] Matches requested modular monolith flow (`User → React → REST → FastAPI → Validation → Graph → Field-State → Discrepancy → Grouping → SQLite`).
- [x] Backend owns 100% of authoritative decisions.
- [x] Broken/circular chains isolated without stopping valid scholarships/components.
- [x] Offline, deterministic, auditable, minimal-complexity design suited for a 3-member Codeathon team.
