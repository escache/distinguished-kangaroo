import Database from "better-sqlite3";
import path from "path";
import { fileURLToPath } from "url";
import session from "express-session";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DB_PATH = process.env.DATABASE_PATH || path.join(__dirname, "../data/corgi-chat.db");

import fs from "fs";
fs.mkdirSync(path.dirname(DB_PATH), { recursive: true });

const db = new Database(DB_PATH);
db.pragma("journal_mode = WAL");

db.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    provider_id TEXT,
    display_name TEXT NOT NULL,
    avatar_url TEXT,
    bio TEXT DEFAULT '',
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    UNIQUE(provider, provider_id)
  );

  CREATE TABLE IF NOT EXISTS user_links (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    url TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
  );

  CREATE TABLE IF NOT EXISTS sessions (
    sid TEXT PRIMARY KEY,
    sess TEXT NOT NULL,
    expired INTEGER NOT NULL
  );

  CREATE INDEX IF NOT EXISTS idx_sessions_expired ON sessions(expired);
  CREATE INDEX IF NOT EXISTS idx_user_links_user ON user_links(user_id);

  CREATE TABLE IF NOT EXISTS groups (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    tag TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    creator_id TEXT NOT NULL REFERENCES users(id),
    tags_enabled INTEGER NOT NULL DEFAULT 1,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
  );

  CREATE TABLE IF NOT EXISTS group_members (
    group_id TEXT NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'member',
    tag_allowed INTEGER NOT NULL DEFAULT 0,
    joined_at INTEGER NOT NULL,
    PRIMARY KEY (group_id, user_id)
  );

  CREATE INDEX IF NOT EXISTS idx_group_members_user ON group_members(user_id);
  CREATE INDEX IF NOT EXISTS idx_groups_tag ON groups(tag);

  CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    timezone TEXT NOT NULL DEFAULT 'America/Los_Angeles',
    is_active INTEGER NOT NULL DEFAULT 1
  );

  CREATE TABLE IF NOT EXISTS checkins (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    location_id TEXT NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    message TEXT DEFAULT '',
    checked_in_at INTEGER NOT NULL,
    checked_out_at INTEGER
  );

  CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    location_id TEXT NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    creator_id TEXT NOT NULL REFERENCES users(id),
    starts_at INTEGER NOT NULL,
    ends_at INTEGER,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
  );

  CREATE TABLE IF NOT EXISTS event_rsvps (
    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'going',
    created_at INTEGER NOT NULL,
    PRIMARY KEY (event_id, user_id)
  );

  CREATE INDEX IF NOT EXISTS idx_checkins_location ON checkins(location_id, checked_out_at);
  CREATE INDEX IF NOT EXISTS idx_checkins_user ON checkins(user_id);
  CREATE INDEX IF NOT EXISTS idx_events_location ON events(location_id, starts_at);
  CREATE INDEX IF NOT EXISTS idx_events_starts ON events(starts_at);

  CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL,
    type TEXT NOT NULL,
    user_id TEXT,
    user_name TEXT,
    avatar_url TEXT,
    is_registered INTEGER,
    group_tags TEXT,
    text TEXT NOT NULL,
    timestamp INTEGER NOT NULL
  );

  CREATE INDEX IF NOT EXISTS idx_messages_room ON messages(room_id, timestamp);

  CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    payload TEXT NOT NULL,
    expires_at INTEGER NOT NULL
  );

  CREATE INDEX IF NOT EXISTS idx_oauth_states_expires ON oauth_states(expires_at);
`);

runMigrations();
seedLocations();

function runMigrations() {
  const groupCols = db.prepare("PRAGMA table_info(groups)").all();
  if (!groupCols.some((c) => c.name === "invite_code")) {
    db.exec("ALTER TABLE groups ADD COLUMN invite_code TEXT");
    db.exec(
      "CREATE UNIQUE INDEX IF NOT EXISTS idx_groups_invite_code ON groups(invite_code) WHERE invite_code IS NOT NULL"
    );
  }

  db.exec(`
    CREATE TABLE IF NOT EXISTS oauth_states (
      state TEXT PRIMARY KEY,
      provider TEXT NOT NULL,
      payload TEXT NOT NULL,
      expires_at INTEGER NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_oauth_states_expires ON oauth_states(expires_at);
  `);
}

export function purgeExpiredOAuthStates() {
  db.prepare("DELETE FROM oauth_states WHERE expires_at <= ?").run(Date.now());
}

export function saveOAuthState(state, provider, payload, ttlMs = 600000) {
  purgeExpiredOAuthStates();
  db.prepare(
    `INSERT OR REPLACE INTO oauth_states (state, provider, payload, expires_at)
     VALUES (?, ?, ?, ?)`
  ).run(state, provider, JSON.stringify(payload), Date.now() + ttlMs);
}

export function consumeOAuthState(state) {
  purgeExpiredOAuthStates();
  const row = db
    .prepare(
      `SELECT provider, payload FROM oauth_states
       WHERE state = ? AND expires_at > ?`
    )
    .get(state, Date.now());
  if (!row) return null;
  db.prepare("DELETE FROM oauth_states WHERE state = ?").run(state);
  return { provider: row.provider, ...JSON.parse(row.payload) };
}

function seedLocations() {
  const existing = db.prepare("SELECT COUNT(*) as c FROM locations").get().c;
  if (existing > 0) return;

  db.prepare(
    `INSERT INTO locations (id, name, address, city, slug, timezone, is_active)
     VALUES (?, ?, ?, ?, ?, ?, 1)`
  ).run(
    "claude-lane-sf",
    "Corgi Cafe",
    "9 Claude Ln",
    "San Francisco, CA 94108",
    "san-francisco",
    "America/Los_Angeles"
  );
}

export function expireStaleCheckins() {
  const cutoff = Date.now() - 12 * 60 * 60 * 1000;
  db.prepare(
    "UPDATE checkins SET checked_out_at = ? WHERE checked_out_at IS NULL AND checked_in_at < ?"
  ).run(Date.now(), cutoff);
}

export function getUserCheckin(userId) {
  expireStaleCheckins();
  const row = db
    .prepare(
      `SELECT c.id, c.message, c.checked_in_at, l.id as location_id, l.name as location_name,
              l.address, l.city, l.slug
       FROM checkins c
       JOIN locations l ON l.id = c.location_id
       WHERE c.user_id = ? AND c.checked_out_at IS NULL
       ORDER BY c.checked_in_at DESC
       LIMIT 1`
    )
    .get(userId);

  if (!row) return null;

  return {
    id: row.id,
    message: row.message || "",
    checkedInAt: row.checked_in_at,
    location: {
      id: row.location_id,
      name: row.location_name,
      address: row.address,
      city: row.city,
      slug: row.slug,
    },
  };
}

export function getUserGroupTags(userId) {
  return db
    .prepare(
      `SELECT g.id, g.name, g.tag, g.is_public
       FROM groups g
       JOIN group_members gm ON gm.group_id = g.id
       WHERE gm.user_id = ? AND gm.tag_allowed = 1 AND g.tags_enabled = 1
       ORDER BY g.name ASC`
    )
    .all(userId)
    .map((row) => ({
      id: row.id,
      name: row.name,
      tag: row.tag,
      isPublic: Boolean(row.is_public),
    }));
}

export function publicProfile(user) {
  if (!user) return null;
  return {
    id: user.id,
    displayName: user.display_name,
    avatarUrl: user.avatar_url || null,
    bio: user.bio || "",
    provider: user.provider,
    isAnonymous: user.provider === "anonymous",
    isRegistered: user.provider !== "anonymous",
    links: getUserLinks(user.id),
    groupTags: getUserGroupTags(user.id),
    checkin: getUserCheckin(user.id),
  };
}

export function getUserById(id) {
  return db.prepare("SELECT * FROM users WHERE id = ?").get(id);
}

export function getUserLinks(userId) {
  return db
    .prepare(
      "SELECT id, label, url FROM user_links WHERE user_id = ? ORDER BY sort_order ASC"
    )
    .all(userId)
    .map((row) => ({ id: row.id, label: row.label, url: row.url }));
}

export function createUser({ provider, providerId, displayName, avatarUrl, bio = "" }) {
  const id = crypto.randomUUID();
  const now = Date.now();
  db.prepare(
    `INSERT INTO users (id, provider, provider_id, display_name, avatar_url, bio, created_at, updated_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?)`
  ).run(id, provider, providerId ?? null, displayName, avatarUrl ?? null, bio, now, now);
  return getUserById(id);
}

export function findUserByProvider(provider, providerId) {
  return db
    .prepare("SELECT * FROM users WHERE provider = ? AND provider_id = ?")
    .get(provider, providerId);
}

export function upsertOAuthUser({ provider, providerId, displayName, avatarUrl, bio }) {
  const existing = findUserByProvider(provider, providerId);
  if (existing) {
    const now = Date.now();
    db.prepare(
      `UPDATE users SET display_name = ?, avatar_url = COALESCE(?, avatar_url),
       bio = COALESCE(?, bio), updated_at = ? WHERE id = ?`
    ).run(displayName, avatarUrl, bio ?? null, now, existing.id);
    return getUserById(existing.id);
  }
  return createUser({ provider, providerId, displayName, avatarUrl, bio });
}

export function updateUserProfile(userId, { displayName, avatarUrl, bio, links }) {
  const user = getUserById(userId);
  if (!user) return null;

  const now = Date.now();
  db.prepare(
    `UPDATE users SET display_name = ?, avatar_url = ?, bio = ?, updated_at = ? WHERE id = ?`
  ).run(
    displayName ?? user.display_name,
    avatarUrl ?? user.avatar_url,
    bio ?? user.bio,
    now,
    userId
  );

  if (Array.isArray(links)) {
    db.prepare("DELETE FROM user_links WHERE user_id = ?").run(userId);
    const insert = db.prepare(
      "INSERT INTO user_links (id, user_id, label, url, sort_order) VALUES (?, ?, ?, ?, ?)"
    );
    links.slice(0, 8).forEach((link, index) => {
      const label = link.label?.trim().slice(0, 40);
      const url = link.url?.trim().slice(0, 500);
      if (label && url) {
        insert.run(crypto.randomUUID(), userId, label, url, index);
      }
    });
  }

  return getUserById(userId);
}

export function mergeGuestIntoUser(guestId, registeredUserId) {
  if (guestId === registeredUserId) return getUserById(registeredUserId);

  const guest = getUserById(guestId);
  const registered = getUserById(registeredUserId);
  if (!guest || guest.provider !== "anonymous") return registered;
  if (!registered || registered.provider === "anonymous") return registered;

  const merge = db.transaction(() => {
    if (!registered.bio && guest.bio) {
      db.prepare("UPDATE users SET bio = ? WHERE id = ?").run(guest.bio, registeredUserId);
    }

    const guestLinks = getUserLinks(guestId);
    const regLinks = getUserLinks(registeredUserId);
    if (guestLinks.length > 0 && regLinks.length === 0) {
      db.prepare("UPDATE user_links SET user_id = ? WHERE user_id = ?").run(
        registeredUserId,
        guestId
      );
    }

    for (const row of db
      .prepare("SELECT group_id, role, tag_allowed, joined_at FROM group_members WHERE user_id = ?")
      .all(guestId)) {
      const exists = db
        .prepare("SELECT 1 FROM group_members WHERE group_id = ? AND user_id = ?")
        .get(row.group_id, registeredUserId);
      if (!exists) {
        db.prepare(
          `INSERT INTO group_members (group_id, user_id, role, tag_allowed, joined_at)
           VALUES (?, ?, ?, ?, ?)`
        ).run(row.group_id, registeredUserId, row.role, row.tag_allowed, row.joined_at);
      }
    }

    db.prepare("UPDATE checkins SET user_id = ? WHERE user_id = ?").run(
      registeredUserId,
      guestId
    );
    db.prepare("UPDATE event_rsvps SET user_id = ? WHERE user_id = ?").run(
      registeredUserId,
      guestId
    );
    db.prepare("UPDATE events SET creator_id = ? WHERE creator_id = ?").run(
      registeredUserId,
      guestId
    );

    db.prepare("DELETE FROM group_members WHERE user_id = ?").run(guestId);
    db.prepare("DELETE FROM user_links WHERE user_id = ?").run(guestId);
    db.prepare("DELETE FROM users WHERE id = ?").run(guestId);
  });

  merge();
  return getUserById(registeredUserId);
}

export class SqliteSessionStore extends session.Store {
  constructor(ttlMs = 1000 * 60 * 60 * 24 * 30) {
    super();
    this.ttlMs = ttlMs;
    this._get = db.prepare("SELECT sess FROM sessions WHERE sid = ? AND expired > ?");
    this._set = db.prepare(
      "INSERT INTO sessions (sid, sess, expired) VALUES (?, ?, ?) ON CONFLICT(sid) DO UPDATE SET sess = excluded.sess, expired = excluded.expired"
    );
    this._destroy = db.prepare("DELETE FROM sessions WHERE sid = ?");
    this._cleanup = db.prepare("DELETE FROM sessions WHERE expired <= ?");
  }

  get(sid, callback) {
    try {
      const row = this._get.get(sid, Date.now());
      callback(null, row ? JSON.parse(row.sess) : null);
    } catch (err) {
      callback(err);
    }
  }

  set(sid, sess, callback) {
    try {
      this._set.run(sid, JSON.stringify(sess), Date.now() + this.ttlMs);
      callback(null);
    } catch (err) {
      callback(err);
    }
  }

  destroy(sid, callback) {
    try {
      this._destroy.run(sid);
      callback(null);
    } catch (err) {
      callback(err);
    }
  }

  touch(sid, sess, callback) {
    this.set(sid, sess, callback);
  }

  prune() {
    this._cleanup.run(Date.now());
  }
}

export default db;
