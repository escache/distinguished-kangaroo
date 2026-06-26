import cors from "cors";
import express from "express";
import { createServer } from "http";
import { Server } from "socket.io";
import path from "path";
import { fileURLToPath } from "url";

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

function getRoomSnapshot(roomId) {
  const users = roomUsers.get(roomId);
  return {
    users: Array.from(users.values()).map(({ id, name, joinedAt }) => ({
      id,
      name,
      joinedAt,
    })),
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

const app = express();
app.use(cors({ origin: true }));
app.use(express.json());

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

if (process.env.NODE_ENV === "production") {
  const clientDist = path.join(__dirname, "../client/dist");
  app.use(express.static(clientDist));
  app.get("*", (_req, res) => {
    res.sendFile(path.join(clientDist, "index.html"));
  });
}

const httpServer = createServer(app);
const io = new Server(httpServer, {
  cors: { origin: true },
});

io.on("connection", (socket) => {
  let currentRoom = null;
  let currentUser = null;

  socket.on("join", ({ roomId, name }, callback) => {
    const trimmedName = name?.trim().slice(0, 32);
    const room = ROOMS[roomId];

    if (!room) {
      callback?.({ ok: false, error: "Unknown room" });
      return;
    }
    if (!trimmedName || trimmedName.length < 2) {
      callback?.({ ok: false, error: "Name must be at least 2 characters" });
      return;
    }

    if (currentRoom) {
      socket.leave(currentRoom);
      const users = roomUsers.get(currentRoom);
      users.delete(socket.id);
      io.to(currentRoom).emit("presence", getRoomSnapshot(currentRoom).users);
    }

    currentRoom = roomId;
    currentUser = {
      id: socket.id,
      name: trimmedName,
      joinedAt: Date.now(),
    };

    roomUsers.get(roomId).set(socket.id, currentUser);
    socket.join(roomId);

    const systemMessage = addSystemMessage(roomId, `${trimmedName} joined the chat`);
    io.to(roomId).emit("message", systemMessage);
    io.to(roomId).emit("presence", getRoomSnapshot(roomId).users);

    callback?.({ ok: true, ...getRoomSnapshot(roomId) });
  });

  socket.on("message", (text, callback) => {
    if (!currentRoom || !currentUser) {
      callback?.({ ok: false, error: "Not in a room" });
      return;
    }

    const trimmed = text?.trim().slice(0, MAX_MESSAGE_LENGTH);
    if (!trimmed) {
      callback?.({ ok: false, error: "Message cannot be empty" });
      return;
    }

    const message = {
      id: crypto.randomUUID(),
      type: "chat",
      userId: currentUser.id,
      userName: currentUser.name,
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
    if (!currentRoom || !currentUser) return;
    socket.to(currentRoom).emit("typing", {
      userId: currentUser.id,
      userName: currentUser.name,
      isTyping: Boolean(isTyping),
    });
  });

  socket.on("disconnect", () => {
    if (!currentRoom || !currentUser) return;

    const users = roomUsers.get(currentRoom);
    users.delete(socket.id);

    const systemMessage = addSystemMessage(
      currentRoom,
      `${currentUser.name} left the chat`
    );
    io.to(currentRoom).emit("message", systemMessage);
    io.to(currentRoom).emit("presence", getRoomSnapshot(currentRoom).users);
  });
});

httpServer.listen(PORT, () => {
  console.log(`Corgi Cafe chat server listening on port ${PORT}`);
});
