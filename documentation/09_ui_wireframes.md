# 09 — UI Wireframes & Component Specifications: SCHOLARTRACE

**Design Style:** Professional, modern, trustworthy institutional aesthetic.  
**Compliance Note:** Wireframes and component specifications only — no React/JSX/CSS source code generated.

---

## 1. Visual Identity & Design Tokens

| Role | Color Spec | Usage |
|---|---|---|
| **Primary (Royal Blue)** | `#1D4ED8` (hover `#1E40AF`) | Primary buttons, active navigation, key headers, selected node border |
| **Background** | `#FFFFFF` | Page canvas, cards |
| **Text (Navy)** | `#0F172A` (muted `#475569`) | Headings, body copy, table data |
| **Subtle Surface** | `#F1F5F9` / `#F8FAFC` | Sidebar, table headers, detail drawers, subtle borders (`#E2E8F0`) |
| **Status: `CORRECT`** | Text `#15803D` / Bg `#DCFCE7` | Badge: `✓ Correct` |
| **Status: `INCORRECT`** | Text `#B91C1C` / Bg `#FEE2E2` | Badge: `✕ Incorrect` |
| **Status: `UNKNOWN`** | Text `#B45309` / Bg `#FEF3C7` | Badge: `? Unknown` *(distinct from Incorrect!)* |
| **Status: `REQUIRES_REVIEW`** | Text `#6D28D9` / Bg `#EDE9FE` | Badge: `⚠ Needs Review` |
| **Status: `WITHDRAWN`** | Text `#475569` / Bg `#E2E8F0` | Badge: `↩ Withdrawn` (strikethrough optional) |
| **Typography** | System UI font stack (`system-ui, Segoe UI, sans-serif`) | **Zero external font CDNs** — 100% offline |

**Persistent App Shell:**
- Left sidebar navigation (6 screens + active scholarship selector dropdown)
- Top header bar showing `SCHOLARTRACE` wordmark, tagline snippet, and local offline indicator pill (`● Offline Local DB`)

---

## 2. Screen 1 — Dashboard

```text
+------------------------------------------------------------------------------+
| [Sidebar]        |  SCHOLARTRACE Dashboard              [Scholarship: All v] |
|                  |-----------------------------------------------------------|
| > Dashboard      |  [Scholarships] [Messages]  [Incorrect]   [Unknown]       |
|   Data Import    |  [     3      ] [   48   ]  [   14    ]   [   6   ]       |
|   Forwarding Tree|                                                           |
|   Disputes       |  [Invalid Chains] [Active Notes] [Unknown Notes] [W/drawn]|
|   Corrections    |  [      6       ] [     4      ] [      2      ] [   1   ]|
|   Office & Audit |-----------------------------------------------------------|
|                  |  Scholarship Overview Table                               |
| ● Offline Local  |  ID     | Name         | Office v# | Fee  | Deadln | Stat |
|                  |  SCH-01 | Merit Aid    | v2        | 6000 | Jun 30 | [>]  |
|                  |  SCH-02 | Tech Grant   | v1        | 2500 | Jul 15 | [>]  |
+------------------------------------------------------------------------------+
```
- **Components:** `KpiCardGrid`, `ScholarshipSummaryTable`, `StatusBadge`, `ScholarshipSelector`.
- **Key Rule:** `Incorrect Fields` and `Unknown Fields` **always** occupy separate KPI cards — never summed together.
- **Data Source:** `GET /api/scholarships`.

---

## 3. Screen 2 — Data Import

```text
+------------------------------------------------------------------------------+
| Data Import & Validation                                                     |
|------------------------------------------------------------------------------|
|  [ Drop local JSON/CSV file(s) here or click Browse Local Files ]            |
|  Office Record File: [ office.json   ]   Messages File: [ messages.json ]    |
|  [ ] Auto-run analysis after import                                          |
|                                   [ Import Dataset ]   [ Run Analysis ]      |
|------------------------------------------------------------------------------|
|  Processing Status: IMPORTED -> ANALYZED (Run #1)                            |
|  +--------------+  +--------------+  +---------------+  +-----------------+  |
|  | Accepted: 48 |  | Rejected: 2  |  | Duplicates: 1 |  | Quarantined: 1  |  |
|  +--------------+  +--------------+  +---------------+  +-----------------+  |
|------------------------------------------------------------------------------|
|  Validation Errors & Warnings                                                |
|  Ref     | Code                | Message                                     |
|  row 17  | INVALID_OPERATION   | Expected SET or DELETE                      |
|  M19     | CONFLICTING_DUP_ID  | Quarantined into Review Cases               |
+------------------------------------------------------------------------------+
```
- **Components:** `LocalFileDropzone`, `ImportActionBar`, `ValidationSummaryCards`, `ImportErrorsTable`.
- **Data Source:** `POST /api/import`, `POST /api/analyze`.

---

## 4. Screen 3 — Forwarding Tree (React Flow)

```text
+------------------------------------------------------------------------------+
| Forwarding Tree — [SCH-01 v]    Office v1: Fee 5000 | Deadline 2026-06-30    |
|------------------------------------------------------------------------------|
| [Legend: ✓ Correct | ✕ Incorrect | ? Unknown | ⚠ Needs Review | Dashed=Edit] |
|                                                                              |
|  +----------------------------------+          +---------------------------+ |
|  |   [M0 (ROOT)]                    |          | Selected Node Inspector   | |
|  |   Fee: 5000 ✓ | DL: Jun 30 ✓     |          | ------------------------- | |
|  +----------------+-----------------+          | Message: M1               | |
|        |                  |                    | Parent: M0                | |
|        v                  v                    | Structural: VALID         | |
|  +------------+     +---------------+          |                           | |
|  | M1 (SET)   |     | M7 (DELETE)   |          | FEE: INCORRECT            | |
|  | Fee:6000 ✕ |     | Fee:5000 ✓    |          |   Effective: 6000         | |
|  | DL:Jun30 ✓ |     | DL:UNKWN ?    |          |   Official:  5000 (v1)    | |
|  +-----+------+     +---------------+          |   Origin Edit: M1:fee     | |
|    |       |                                   |                           | |
|    v       v                                   | DEADLINE: CORRECT         | |
| +------+ +-----------+                         |   Effective: 2026-06-30   | |
| | M2   | | M4 (SET)  |    [Isolated Review]    |   Inherited from: M0      | |
| | 6000✕| | Fee:5000✓ |    +---------------+    |                           | |
| | (M1) | | RESTORED! |    | M10 ⇄ M11 ⚠   |    +---------------------------+ |
| +------+ +-----------+    | CIRCULAR CHAIN|                                  |
|                           +---------------+                                  |
+------------------------------------------------------------------------------+
```
- **Components:** `ForwardingFlowCanvas` (`@xyflow/react`), `CustomMessageNode` (shows ID, Fee badge, Deadline badge, explicit-edit tag), `NodeInspectorDrawer`, `IsolatedReviewPanel`, `TreeLegend`.
- **Interaction:** Click any node to open the right inspector drawer showing effective value, knowledge status, originating edit ID, and whether the field was edited here or inherited. Zoom/pan/fit-view controls work locally.
- **Data Source:** `GET /api/tree/{scholarship_id}`.

---

## 5. Screen 4 — Dispute Analysis

```text
+------------------------------------------------------------------------------+
| Dispute Analysis — [SCH-01 v]        Tabs: [Incorrect (1)] [Unknown (1)] [⚠] |
|------------------------------------------------------------------------------|
| Filter Field: [All v]   Search Message/Origin ID: [_____________]            |
|------------------------------------------------------------------------------|
| Field | Originating Edit | Official | Effective | Affected IDs | Status      |
| fee   | M1:fee (at M1)   | 5000     | 6000      | M1, M2, M3   | ✕ Incorrect |
|                                                                              |
| Explanation Drawer (expanded):                                               |
|   Effective fee (6000) differs from official fee (5000) in office record v1. |
|   Last changed by message M1 (edit M1:fee). Restored branch M4 is excluded.  |
+------------------------------------------------------------------------------+
```
- **Tabs:**
  1. `Incorrect Disputes` (`incorrect_disputes`)
  2. `Unknown / Missing Fields` (`unknown_items`) — **strictly separated tab!**
  3. `Requires Review (Broken / Circular)` (`requires_review`)
- **Components:** `DisputeTabs`, `DisputeFilterBar`, `DisputeTable`, `ExplanationCard`.
- **Data Source:** `GET /api/disputes/{scholarship_id}`.

---

## 6. Screen 5 — Correction Notes

```text
+------------------------------------------------------------------------------+
| Correction Notes — [SCH-01 v]     [Export JSON] [Export CSV]                 |
| Tabs: [Active Corrections (1)] [Unknown Clarifications (1)] [Withdrawn (1)]  |
|------------------------------------------------------------------------------|
| +--------------------------------------------------------------------------+ |
| | [ACTIVE]  [INCORRECT_CORRECTION]   Group: SCH-01|fee|M1:fee              | |
| | Field: fee   | Origin: M1 (M1:fee) | Affected (3): M1, M2, M3            | |
| | Note: "CORRECTION [SCH-01 | fee]: Messages [M1, M2, M3] state fee 6000   | |
| |        (last changed at M1). Official fee (v1) is 5000."                 | |
| +--------------------------------------------------------------------------+ |
|                                                                              |
| +--------------------------------------------------------------------------+ |
| | [WITHDRAWN] [INCORRECT_CORRECTION] Group: SCH-01|fee|M1:fee  (v1 -> v2)  | |
| | Withdrawal Reason: Office record updated v1 -> v2: fee changed from 5000 | |
| |                    to 6000; effective value 6000 now matches official.   | |
| +--------------------------------------------------------------------------+ |
+------------------------------------------------------------------------------+
```
- **Components:** `NoteCategoryTabs`, `NoteCard`, `AffectedIdsChipList`, `WithdrawalReasonCallout`, `LocalExportButtons`.
- **Key Rule:** Displays exactly **one card per unique group**; `WITHDRAWN` notes remain clearly visible with explicit withdrawal reasons.
- **Data Source:** `GET /api/corrections/{scholarship_id}`.

---

## 7. Screen 6 — Office Updates & Audit History

```text
+------------------------------------------------------------------------------+
| Office Updates & Audit — [SCH-01 v]                                          |
|------------------------------------------------------------------------------|
|  Current Official Record (v1 - ACTIVE)    |  Submit New Official Version     |
|  Fee:      5000                           |  New Fee:      [ 6000         ]  |
|  Deadline: 2026-06-30                     |  New Deadline: [ 2026-06-30   ]  |
|                                           |  Reason:       [ Circular #4  ]  |
|                                           |  Operator:     [ Office Admin ]  |
|                                           |  [ Apply Update & Re-evaluate ]  |
|------------------------------------------------------------------------------|
|  Last Recalculation Summary (v1 -> v2)                                       |
|  [Withdrawn: 1]   [Kept Active: 1]   [New Notes: 2]   [Changed Decisions: 6] |
|  Message M1 (fee):  INCORRECT -> CORRECT                                     |
|  Message M4 (fee):  CORRECT   -> INCORRECT                                   |
|------------------------------------------------------------------------------|
|  Audit Timeline (Newest First)                                               |
|  • 06:15  NOTE_WITHDRAWN         Note #12 withdrawn (v1 -> v2 fee match)     |
|  • 06:15  OFFICE_UPDATE_APPLIED  SCH-01 updated to v2 by Office Admin        |
|  • 06:00  ANALYSIS_COMPLETED     Run #1 completed (4 active, 2 unknown)      |
|  • 05:59  DATA_IMPORTED          48 messages imported                        |
+------------------------------------------------------------------------------+
```
- **Components:** `CurrentOfficeCard`, `OfficeUpdateForm`, `RecalculationDiffBanner`, `ChangedDecisionsTable`, `AuditTimeline`, `OfficeVersionHistoryTable`.
- **Data Source:** `POST /api/office-update`, `GET /api/audit/{scholarship_id}`.

---

## 8. Responsive & Accessibility Notes
- Desktop-first layout tuned for judge demos (`1280×720` and `1920×1080`) with responsive stacking below `1024px`.
- Every status indicator combines **icon + text label + color** (never color alone).
- Keyboard-accessible buttons, tabs, and forms; clear empty states when no dataset is imported yet.
- Zero correctness computation inside any frontend component — render backend fields verbatim.

---

## 9. Consistency Check Against Official Problem Statement

- [x] All 6 required screens specified cleanly.
- [x] Royal blue / white / navy / subtle grey palette applied.
- [x] Unknown details visually & structurally separated from incorrect details.
- [x] Originating edit, affected message IDs, withdrawn notes, withdrawal reasons, and audit trail prominently visible.
- [x] Offline-safe (system fonts, zero external assets/CDNs).
