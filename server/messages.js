import db from "./db.js";

const MAX_STORED = 500;

function rowToMessage(row) {
  const msg = {
    id: row.id,
    type: row.type,
    text: row.text,
    timestamp: row.timestamp,
  };
  if (row.type === "chat") {
    msg.userId = row.user_id;
    msg.userName = row.user_name;
    msg.avatarUrl = row.avatar_url;
    msg.isRegistered = Boolean(row.is_registered);
    try {
      msg.groupTags = row.group_tags ? JSON.parse(row.group_tags) : [];
    } catch {
      msg.groupTags = [];
    }
  }
  return msg;
}

export function getRoomMessages(roomId, limit = 200) {
  return db
    .prepare(
      `SELECT * FROM messages WHERE room_id = ? ORDER BY timestamp DESC LIMIT ?`
    )
    .all(roomId, limit)
    .reverse()
    .map(rowToMessage);
}

export function saveMessage(roomId, message) {
  const groupTags =
    message.type === "chat" && message.groupTags
      ? JSON.stringify(message.groupTags)
      : null;

  db.prepare(
    `INSERT INTO messages (id, room_id, type, user_id, user_name, avatar_url, is_registered, group_tags, text, timestamp)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
  ).run(
    message.id,
    roomId,
    message.type,
    message.userId ?? null,
    message.userName ?? null,
    message.avatarUrl ?? null,
    message.isRegistered ? 1 : 0,
    groupTags,
    message.text,
    message.timestamp
  );

  const count = db
    .prepare("SELECT COUNT(*) as c FROM messages WHERE room_id = ?")
    .get(roomId).c;
  if (count > MAX_STORED) {
    db.prepare(
      `DELETE FROM messages WHERE room_id = ? AND id NOT IN (
        SELECT id FROM messages WHERE room_id = ? ORDER BY timestamp DESC LIMIT ?
      )`
    ).run(roomId, roomId, MAX_STORED);
  }

  return message;
}
