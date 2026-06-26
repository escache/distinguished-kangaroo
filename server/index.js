import cors from "cors";
import express from "express";
import { createServer } from "http";
import { Server } from "socket.io";
import path from "path";
import { fileURLToPath } from "url";
import {
  attachUser,
  profileFromUser,
  registerAuthRoutes,
  sessionMiddleware,
} from "./auth.js";
import { getUserById, publicProfile } from "./db.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = process.env.PORT || 3001;
const MAX_HISTORY = 200;
const MAX_MESSAGE_LENGTH = 1000;

const ROOMS = {
  host: {
    id: "host",
    name: "Host Lounge",
    description: "Connect with fellow event hosts at Corgi Cafe",
  },
  cafe: {
    id: "cafe",
    name: "Cafe Floor",
    description: "Chat with builders and customers at the cafe",
  },
};

const roomHistory = new Map(Object.keys(ROOMS).map((id) => [id, []]));
const roomUsers = new Map(Object.keys(ROOMS).map((id) => [id, new Map()]));
const socketToUserId = new Map();

function serializePresenceUser(socketId, sessionUser) {
  const profile = publicProfile(sessionUser);
  return {
    socketId,
    userId: profile.id,
    displayName: profile.displayName,
    avatarUrl: profile.avatarUrl,
    bio: profile.bio,
    provider: profile.provider,
    isAnonymous: profile.isAnonymous,
    isRegistered: profile.isRegistered,
    links: profile.links,
    joinedAt: roomUsers
      .values()
      .next()
      .value?.get(socketId)?.joinedAt ?? Date.now(),
  };
}

function getPresenceUsers(roomId) {
  const users = roomUsers.get(roomId);
  return Array.from(users.entries()).map(([socketId, entry]) => {
    const sessionUser = getUserById(entry.userId);
    if (!sessionUser) return null;
    return {
      socketId,
      userId: entry.userId,
      displayName: sessionUser.display_name,
      avatarUrl: sessionUser.avatar_url,
      bio: sessionUser.bio || "",
      provider: sessionUser.provider,
      isAnonymous: sessionUser.provider === "anonymous",
      isRegistered: sessionUser.provider !== "anonymous",
      links: publicProfile(sessionUser).links,
      joinedAt: entry.joinedAt,
    };
  }).filter(Boolean);
}

function getRoomSnapshot(roomId) {
  return {
    users: getPresenceUsers(roomId),
    messages: roomHistory.get(roomId) ?? [],
    room: ROOMS[roomId],
  };
}

function addSystemMessage(roomId, text) {
  const message = {
    id: crypto.randomUUID(),
    type: "system",
    text,
    timestamp: Date.now(),
  };
  const history = roomHistory.get(roomId);
  history.push(message);
  if (history.length > MAX_HISTORY) {
    history.splice(0, history.length - MAX_HISTORY);
  }
  return message;
}

function broadcastPresence(roomId) {
  io.to(roomId).emit("presence", getPresenceUsers(roomId));
}

function broadcastProfileUpdate(userId) {
  for (const [roomId, users] of roomUsers.entries()) {
    let changed = false;
    for (const [, entry] of users.entries()) {
      if (entry.userId === userId) changed = true;
    }
    if (changed) broadcastPresence(roomId);
  }
}

const app = express();
app.use(cors({ origin: true, credentials: true }));
app.use(express.json());
app.use(sessionMiddleware);
app.use(attachUser);

registerAuthRoutes(app);

app.get("/api/health", (_req, res) => {
  res.json({ ok: true, rooms: Object.values(ROOMS) });
});

app.get("/api/rooms/:roomId", (req, res) => {
  const roomId = req.params.roomId;
  if (!ROOMS[roomId]) {
    return res.status(404).json({ error: "Room not found" });
  }
  res.json(getRoomSnapshot(roomId));
});

app.post("/api/profile/refresh-presence", (req, res) => {
  if (!req.session?.userId) {
    return res.status(401).json({ error: "Not authenticated" });
  }
  broadcastProfileUpdate(req.session.userId);
  res.json({ ok: true });
});

if (process.env.NODE_ENV === "production") {
  const clientDist = path.join(__dirname, "../client/dist");
  app.use(express.static(clientDist));
  app.get("*", (_req, res) => {
    res.sendFile(path.join(clientDist, "index.html"));
  });
}

const httpServer = createServer(app);
const io = new Server(httpServer, {
  cors: { origin: true, credentials: true },
});

io.engine.use(sessionMiddleware);

io.on("connection", (socket) => {
  let currentRoom = null;
  let currentEntry = null;

  socket.on("join", ({ roomId }, callback) => {
    const session = socket.request.session;
    const sessionUser = session?.userId ? getUserById(session.userId) : null;
    const room = ROOMS[roomId];

    if (!sessionUser) {
      callback?.({ ok: false, error: "Please sign in or continue as guest first" });
      return;
    }
    if (!room) {
      callback?.({ ok: false, error: "Unknown room" });
      return;
    }

    if (currentRoom) {
      socket.leave(currentRoom);
      roomUsers.get(currentRoom).delete(socket.id);
      broadcastPresence(currentRoom);
    }

    currentRoom = roomId;
    currentEntry = {
      userId: sessionUser.id,
      joinedAt: Date.now(),
    };

    socketToUserId.set(socket.id, sessionUser.id);
    roomUsers.get(roomId).set(socket.id, currentEntry);
    socket.join(roomId);

    const displayName = sessionUser.display_name;
    const systemMessage = addSystemMessage(roomId, `${displayName} joined the chat`);
    io.to(roomId).emit("message", systemMessage);
    broadcastPresence(roomId);

    callback?.({
      ok: true,
      ...getRoomSnapshot(roomId),
      me: profileFromUser(sessionUser),
    });
  });

  socket.on("message", (text, callback) => {
    if (!currentRoom || !currentEntry) {
      callback?.({ ok: false, error: "Not in a room" });
      return;
    }

    const sessionUser = getUserById(currentEntry.userId);
    if (!sessionUser) {
      callback?.({ ok: false, error: "User not found" });
      return;
    }

    const trimmed = text?.trim().slice(0, MAX_MESSAGE_LENGTH);
    if (!trimmed) {
      callback?.({ ok: false, error: "Message cannot be empty" });
      return;
    }

    const profile = publicProfile(sessionUser);
    const message = {
      id: crypto.randomUUID(),
      type: "chat",
      userId: profile.id,
      socketId: socket.id,
      userName: profile.displayName,
      avatarUrl: profile.avatarUrl,
      isRegistered: profile.isRegistered,
      text: trimmed,
      timestamp: Date.now(),
    };

    const history = roomHistory.get(currentRoom);
    history.push(message);
    if (history.length > MAX_HISTORY) {
      history.splice(0, history.length - MAX_HISTORY);
    }

    io.to(currentRoom).emit("message", message);
    callback?.({ ok: true });
  });

  socket.on("typing", (isTyping) => {
    if (!currentRoom || !currentEntry) return;
    const sessionUser = getUserById(currentEntry.userId);
    if (!sessionUser) return;
    socket.to(currentRoom).emit("typing", {
      userId: currentEntry.userId,
      socketId: socket.id,
      userName: sessionUser.display_name,
      isTyping: Boolean(isTyping),
    });
  });

  socket.on("disconnect", () => {
    socketToUserId.delete(socket.id);
    if (!currentRoom || !currentEntry) return;

    const sessionUser = getUserById(currentEntry.userId);
    roomUsers.get(currentRoom).delete(socket.id);

    if (sessionUser) {
      const systemMessage = addSystemMessage(
        currentRoom,
        `${sessionUser.display_name} left the chat`
      );
      io.to(currentRoom).emit("message", systemMessage);
    }
    broadcastPresence(currentRoom);
  });
});

httpServer.listen(PORT, () => {
  console.log(`Corgi Cafe chat server listening on port ${PORT}`);
});

export { broadcastProfileUpdate };
