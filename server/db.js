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
`);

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
