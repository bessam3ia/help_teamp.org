export const CREATE_REQUESTS_TABLE = 
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    plus_code TEXT,
    landmark_desc TEXT,
    immediate_danger INTEGER NOT NULL DEFAULT 0,
    household_size INTEGER NOT NULL DEFAULT 1,
    has_elderly INTEGER NOT NULL DEFAULT 0,
    has_infants INTEGER NOT NULL DEFAULT 0,
    has_pregnant INTEGER NOT NULL DEFAULT 0,
    has_disabled INTEGER NOT NULL DEFAULT 0,
    triage_score INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    incident_id INTEGER,
    incident_name TEXT,
    organization_id INTEGER,
    assigned_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    is_anonymized INTEGER NOT NULL DEFAULT 0,
    raw_payload TEXT
);
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS idx_requests_triage ON requests(triage_score DESC);
CREATE INDEX IF NOT EXISTS idx_requests_incident ON requests(incident_id);
;

export const CREATE_REQUEST_NEEDS_TABLE = 
CREATE TABLE IF NOT EXISTS request_needs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    food_storage_type TEXT DEFAULT 'non_perishable',
    quantity_needed INTEGER DEFAULT 1,
    status TEXT DEFAULT 'unmet',
    FOREIGN KEY(request_id) REFERENCES requests(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_needs_request ON request_needs(request_id);
;

export const CREATE_INCIDENTS_TABLE = 
CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    landmark_desc TEXT,
    request_count INTEGER DEFAULT 1,
    total_headcount INTEGER DEFAULT 1,
    highest_triage_score INTEGER DEFAULT 0,
    active INTEGER DEFAULT 1
);
;

export const CREATE_OUTBOX_TRANSITIONS_TABLE = 
CREATE TABLE IF NOT EXISTS outbox_transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,
    request_id INTEGER NOT NULL,
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    reason_code TEXT,
    notes TEXT,
    latitude REAL,
    longitude REAL,
    gps_accuracy REAL,
    captured_at TEXT NOT NULL,
    sync_state TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_outbox_sync_state ON outbox_transitions(sync_state, captured_at ASC);
;

export const CREATE_RESPONDER_PROFILE_TABLE = 
CREATE TABLE IF NOT EXISTS responder_profile (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    org_id INTEGER NOT NULL,
    org_name TEXT NOT NULL,
    org_code TEXT,
    availability_status TEXT DEFAULT 'available',
    capabilities TEXT DEFAULT 'general',
    last_sync_time TEXT
);
;

export const CREATE_APP_METADATA_TABLE = 
CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
;

export const PRAGMA_SQLCIPHER_INIT = 
PRAGMA cipher_compatibility = 4;
PRAGMA kdf_iter = 64000;
PRAGMA cipher_page_size = 4096;
;
