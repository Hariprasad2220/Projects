CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT NOT NULL,
    address       TEXT NOT NULL DEFAULT '',
    role          TEXT NOT NULL CHECK (role IN ('donor','receiver','admin')),
    password_hash TEXT NOT NULL,
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS food_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id        INTEGER NOT NULL REFERENCES users(id),
    name            TEXT NOT NULL,
    category        TEXT NOT NULL,
    quantity        REAL NOT NULL CHECK (quantity >= 0),
    unit            TEXT NOT NULL,
    expiry_date     TEXT NOT NULL,
    pickup_location TEXT NOT NULL,
    notes           TEXT NOT NULL DEFAULT '',
    is_deleted      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS donation_requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    food_id     INTEGER NOT NULL REFERENCES food_items(id),
    receiver_id INTEGER NOT NULL REFERENCES users(id),
    quantity    REAL NOT NULL CHECK (quantity > 0),
    message     TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','approved','rejected','cancelled','completed')),
    rating      INTEGER CHECK (rating BETWEEN 1 AND 5),
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Every quantity that leaves the inventory is recorded here.
CREATE TABLE IF NOT EXISTS food_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    food_id    INTEGER NOT NULL REFERENCES food_items(id),
    donor_id   INTEGER NOT NULL REFERENCES users(id),
    action     TEXT NOT NULL CHECK (action IN ('donated','used','wasted')),
    quantity   REAL NOT NULL,
    unit       TEXT NOT NULL,
    category   TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    message    TEXT NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_food_donor ON food_items(donor_id);
CREATE INDEX IF NOT EXISTS idx_food_expiry ON food_items(expiry_date);
CREATE INDEX IF NOT EXISTS idx_req_food ON donation_requests(food_id);
CREATE INDEX IF NOT EXISTS idx_req_receiver ON donation_requests(receiver_id);
-- A receiver can have only one open request per food item.
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_open_request
    ON donation_requests(food_id, receiver_id) WHERE status IN ('pending','approved');
