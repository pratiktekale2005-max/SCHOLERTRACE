from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "scholartrace.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS scholarships (
    scholarship_id TEXT PRIMARY KEY NOT NULL,
    name TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS office_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scholarship_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    official_fee TEXT NOT NULL,
    official_deadline TEXT NOT NULL,
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    change_reason TEXT,
    created_by TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (scholarship_id, version),
    FOREIGN KEY (scholarship_id) REFERENCES scholarships (scholarship_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_office_active_unique
    ON office_records (scholarship_id) WHERE is_active = 1;

CREATE TABLE IF NOT EXISTS analysis_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    scholarship_id TEXT,
    office_record_id INTEGER,
    trigger_type TEXT NOT NULL CHECK (trigger_type IN ('INITIAL_IMPORT', 'MANUAL_ANALYZE', 'OFFICE_UPDATE')),
    summary_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (scholarship_id) REFERENCES scholarships (scholarship_id),
    FOREIGN KEY (office_record_id) REFERENCES office_records (id)
);

CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY NOT NULL,
    scholarship_id TEXT NOT NULL,
    parent_message_id TEXT,
    is_root INTEGER NOT NULL CHECK (is_root IN (0, 1)),
    raw_payload_json TEXT,
    structural_status TEXT NOT NULL CHECK (structural_status IN ('VALID', 'REQUIRES_REVIEW')),
    structural_reason TEXT,
    imported_at TEXT NOT NULL,
    FOREIGN KEY (scholarship_id) REFERENCES scholarships (scholarship_id)
);

CREATE INDEX IF NOT EXISTS idx_messages_scholarship_status
    ON messages (scholarship_id, structural_status);

CREATE INDEX IF NOT EXISTS idx_messages_parent
    ON messages (parent_message_id);

CREATE TABLE IF NOT EXISTS field_edits (
    edit_id TEXT PRIMARY KEY NOT NULL,
    message_id TEXT NOT NULL,
    field_name TEXT NOT NULL CHECK (field_name IN ('fee', 'deadline')),
    operation TEXT NOT NULL CHECK (operation IN ('SET', 'DELETE')),
    new_value TEXT,
    raw_value TEXT,
    edit_sequence INTEGER NOT NULL DEFAULT 1,
    UNIQUE (message_id, field_name, edit_sequence),
    CHECK ((operation = 'SET' AND new_value IS NOT NULL) OR (operation = 'DELETE' AND new_value IS NULL)),
    FOREIGN KEY (message_id) REFERENCES messages (message_id)
);

CREATE INDEX IF NOT EXISTS idx_field_edits_msg_field
    ON field_edits (message_id, field_name);

CREATE TABLE IF NOT EXISTS field_states (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    message_id TEXT NOT NULL,
    field_name TEXT NOT NULL CHECK (field_name IN ('fee', 'deadline')),
    effective_value TEXT,
    knowledge_status TEXT NOT NULL CHECK (knowledge_status IN ('KNOWN', 'UNKNOWN', 'UNDETERMINED')),
    originating_edit_id TEXT,
    last_changing_message_id TEXT,
    official_value_snapshot TEXT,
    evaluation_status TEXT NOT NULL CHECK (evaluation_status IN ('CORRECT', 'INCORRECT', 'UNKNOWN', 'REQUIRES_REVIEW')),
    explanation TEXT NOT NULL,
    UNIQUE (run_id, message_id, field_name),
    FOREIGN KEY (run_id) REFERENCES analysis_runs (run_id),
    FOREIGN KEY (message_id) REFERENCES messages (message_id)
);

CREATE INDEX IF NOT EXISTS idx_field_states_run_status
    ON field_states (run_id, evaluation_status);

CREATE TABLE IF NOT EXISTS correction_groups (
    group_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    group_key TEXT NOT NULL,
    scholarship_id TEXT NOT NULL,
    field_name TEXT NOT NULL CHECK (field_name IN ('fee', 'deadline')),
    originating_edit_id TEXT NOT NULL,
    originating_message_id TEXT NOT NULL,
    status_category TEXT NOT NULL CHECK (status_category IN ('INCORRECT', 'UNKNOWN')),
    effective_value TEXT,
    official_value_snapshot TEXT NOT NULL,
    office_record_id INTEGER NOT NULL,
    affected_count INTEGER NOT NULL,
    UNIQUE (run_id, group_key),
    FOREIGN KEY (run_id) REFERENCES analysis_runs (run_id),
    FOREIGN KEY (scholarship_id) REFERENCES scholarships (scholarship_id),
    FOREIGN KEY (office_record_id) REFERENCES office_records (id)
);

CREATE INDEX IF NOT EXISTS idx_groups_sch_run_cat
    ON correction_groups (scholarship_id, run_id, status_category);

CREATE TABLE IF NOT EXISTS correction_group_members (
    group_id INTEGER NOT NULL,
    message_id TEXT NOT NULL,
    PRIMARY KEY (group_id, message_id),
    FOREIGN KEY (group_id) REFERENCES correction_groups (group_id),
    FOREIGN KEY (message_id) REFERENCES messages (message_id)
);

CREATE INDEX IF NOT EXISTS idx_group_members_msg
    ON correction_group_members (message_id);

CREATE TABLE IF NOT EXISTS correction_notes (
    note_id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_key TEXT NOT NULL,
    group_id INTEGER NOT NULL,
    scholarship_id TEXT NOT NULL,
    field_name TEXT NOT NULL CHECK (field_name IN ('fee', 'deadline')),
    note_category TEXT NOT NULL CHECK (note_category IN ('INCORRECT_CORRECTION', 'UNKNOWN_CLARIFICATION')),
    note_text TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'WITHDRAWN')),
    created_office_version INTEGER NOT NULL,
    withdrawn_office_version INTEGER,
    withdrawal_reason TEXT,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    FOREIGN KEY (group_id) REFERENCES correction_groups (group_id),
    FOREIGN KEY (scholarship_id) REFERENCES scholarships (scholarship_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_active_note_group_key
    ON correction_notes (group_key) WHERE status = 'ACTIVE';

CREATE INDEX IF NOT EXISTS idx_notes_sch_status_cat
    ON correction_notes (scholarship_id, status, note_category);

CREATE TABLE IF NOT EXISTS review_cases (
    case_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    scholarship_id TEXT,
    case_type TEXT NOT NULL,
    root_message_id TEXT NOT NULL,
    affected_message_ids_json TEXT NOT NULL,
    details TEXT NOT NULL,
    raw_variants_json TEXT,
    resolution_status TEXT NOT NULL DEFAULT 'OPEN' CHECK (resolution_status IN ('OPEN', 'REVIEWED')),
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES analysis_runs (run_id)
);

CREATE INDEX IF NOT EXISTS idx_review_cases_sch
    ON review_cases (scholarship_id, case_type);

CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    scholarship_id TEXT,
    event_type TEXT NOT NULL,
    entity_type TEXT,
    entity_id TEXT,
    previous_state_json TEXT,
    new_state_json TEXT,
    reason TEXT NOT NULL,
    actor TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_sch_created
    ON audit_logs (scholarship_id, created_at);
"""


def get_db_path() -> Path:
    env_path = os.environ.get("SCHOLARTRACE_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    target = Path(db_path) if db_path is not None else get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path | str | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
    finally:
        conn.close()
