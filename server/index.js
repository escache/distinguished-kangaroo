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
  requireUser,
  sessionMiddleware,
} from "./auth.js";
import { registerCafeRoutes } from "./cafe.js";
import { getUserById, publicProfile } from "./db.js";
import { registerGroupRoutes } from "./groups.js";
import { getRoomMessages, saveMessage } from "./messages.js";
import { rateLimit } from "./rateLimit.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = process.env.PORT || 3001;
const MAX_MESSAGE_LENGTH = 1000;
const MESSAGES_PER_MINUTE = 30;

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
  builders: {
    id: "builders",
    name: "Builder Desk",
    description: "Ship, debug, and collab with fellow builders — open 24/7",
  },
};

const roomUsers = new Map(Object.keys(ROOMS).map((id) => [id, new Map()]));

function getPresenceUsers(roomId) {
  const users = roomUsers.get(roomId);
  return Array.from(users.entries()).map(([socketId, entry]) => {
    const sessionUser = getUserById(entry.userId);
    if (!sessionUser) return null;
    const profile = publicProfile(sessionUser);
    return {
      socketId,
      userId: entry.userId,
      displayName: profile.displayName,
      avatarUrl: profile.avatarUrl,
      bio: profile.bio,
      provider: profile.provider,
      isAnonymous: profile.isAnonymous,
      isRegistered: profile.isRegistered,
      links: profile.links,
      groupTags: profile.groupTags,
      checkin: profile.checkin,
      joinedAt: entry.joinedAt,
    };
  }).filter(Boolean);
}

function getRoomSnapshot(roomId) {
  return {
    users: getPresenceUsers(roomId),
    messages: getRoomMessages(roomId),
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
  saveMessage(roomId, message);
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
app.set("trust proxy", process.env.TRUST_PROXY !== "false");
app.use(cors({ origin: true, credentials: true }));
app.use(express.json());
app.use(sessionMiddleware);
app.use(attachUser);

registerAuthRoutes(app);
registerGroupRoutes(app, { requireUser, broadcastProfileUpdate });
registerCafeRoutes(app, { requireUser, broadcastProfileUpdate });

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
  app.use(
    express.static(clientDist, {
      index: false,
      setHeaders(res, filePath) {
        if (filePath.endsWith("index.html")) {
          res.setHeader("Cache-Control", "no-cache, no-store, must-revalidate");
        }
      },
    })
  );
  app.get("*", (_req, res) => {
    res.setHeader("Cache-Control", "no-cache, no-store, must-revalidate");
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

  function withSessionUser(handler) {
    const req = socket.request;
    if (!req.session) {
      handler(null);
      return;
    }
    req.session.reload((err) => {
      if (err) {
        console.error("Socket session reload failed:", err);
        handler(null);
        return;
      }
      const sessionUser = req.session.userId ? getUserById(req.session.userId) : null;
      handler(sessionUser);
    });
  }

  socket.on("join", ({ roomId }, callback) => {
    withSessionUser((sessionUser) => {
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
  });

  socket.on("message", (text, callback) => {
    if (!currentRoom || !currentEntry) {
      callback?.({ ok: false, error: "Not in a room" });
      return;
    }

    const limit = rateLimit(`msg:${currentEntry.userId}`, {
      max: MESSAGES_PER_MINUTE,
      windowMs: 60_000,
    });
    if (!limit.ok) {
      callback?.({ ok: false, error: "Slow down — too many messages" });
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
      groupTags: profile.groupTags,
      text: trimmed,
      timestamp: Date.now(),
    };

    saveMessage(currentRoom, message);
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
