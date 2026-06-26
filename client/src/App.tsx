import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { io, Socket } from "socket.io-client";
import {
  avatarColor,
  ChatMessage,
  formatTime,
  getInitials,
  getRoomFromHash,
  JoinResponse,
  ROOM_CONFIG,
  TypingEvent,
  User,
} from "./types";

const SOCKET_URL =
  import.meta.env.VITE_SOCKET_URL ||
  (import.meta.env.DEV ? "http://localhost:3001" : window.location.origin);

function useRoomFromHash() {
  const [roomId, setRoomId] = useState(getRoomFromHash);

  useEffect(() => {
    const onHashChange = () => setRoomId(getRoomFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  return roomId;
}

function JoinScreen({
  roomId,
  onJoin,
  error,
  isConnecting,
}: {
  roomId: string;
  onJoin: (name: string) => void;
  error: string | null;
  isConnecting: boolean;
}) {
  const [name, setName] = useState(() => {
    return localStorage.getItem("corgi-chat-name") ?? "";
  });
  const room = ROOM_CONFIG[roomId];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length >= 2) {
      localStorage.setItem("corgi-chat-name", trimmed);
      onJoin(trimmed);
    }
  };

  return (
    <div className="join-screen">
      <div className="join-card">
        <div className="logo-mark" aria-hidden="true">
          🐕
        </div>
        <p className="eyebrow">Corgi Cafe · San Francisco</p>
        <h1>{room.name}</h1>
        <p className="subtitle">{room.description}</p>

        <form onSubmit={handleSubmit} className="join-form">
          <label htmlFor="display-name">Your display name</label>
          <input
            id="display-name"
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Alex the Builder"
            maxLength={32}
            autoFocus
            disabled={isConnecting}
          />
          {error && <p className="form-error">{error}</p>}
          <button type="submit" disabled={isConnecting || name.trim().length < 2}>
            {isConnecting ? "Connecting…" : "Enter the chat"}
          </button>
        </form>

        <div className="room-switch">
          <span>Also available:</span>
          {Object.values(ROOM_CONFIG)
            .filter((r) => r.id !== roomId)
            .map((r) => (
              <a key={r.id} href={`#${r.id}`}>
                {r.name}
              </a>
            ))}
        </div>

        <p className="cafe-note">
          9 Claude Ln · Open 24/7 for the builders
        </p>
      </div>
    </div>
  );
}

function MessageBubble({
  message,
  isOwn,
}: {
  message: ChatMessage;
  isOwn: boolean;
}) {
  if (message.type === "system") {
    return (
      <div className="message system">
        <span>{message.text}</span>
        <time>{formatTime(message.timestamp)}</time>
      </div>
    );
  }

  return (
    <div className={`message chat ${isOwn ? "own" : ""}`}>
      {!isOwn && (
        <div
          className="avatar"
          style={{ backgroundColor: avatarColor(message.userName ?? "") }}
          aria-hidden="true"
        >
          {getInitials(message.userName ?? "?")}
        </div>
      )}
      <div className="bubble">
        {!isOwn && <span className="author">{message.userName}</span>}
        <p>{message.text}</p>
        <time>{formatTime(message.timestamp)}</time>
      </div>
    </div>
  );
}

function OnlineUsers({ users, currentUserId }: { users: User[]; currentUserId: string }) {
  return (
    <aside className="sidebar">
      <h2>
        Online <span className="count">{users.length}</span>
      </h2>
      <ul>
        {users.map((user) => (
          <li key={user.id} className={user.id === currentUserId ? "you" : ""}>
            <div
              className="avatar small"
              style={{ backgroundColor: avatarColor(user.name) }}
              aria-hidden="true"
            >
              {getInitials(user.name)}
            </div>
            <span>
              {user.name}
              {user.id === currentUserId && " (you)"}
            </span>
          </li>
        ))}
      </ul>
    </aside>
  );
}

export default function App() {
  const roomId = useRoomFromHash();
  const room = ROOM_CONFIG[roomId];
  const [socket, setSocket] = useState<Socket | null>(null);
  const [joined, setJoined] = useState(false);
  const [users, setUsers] = useState<User[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [currentUserId, setCurrentUserId] = useState("");
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isConnecting, setIsConnecting] = useState(false);
  const [typingUsers, setTypingUsers] = useState<Map<string, string>>(new Map());
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const typingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isTypingRef = useRef(false);

  useEffect(() => {
    const newSocket = io(SOCKET_URL, { transports: ["websocket", "polling"] });
    setSocket(newSocket);
    return () => {
      newSocket.disconnect();
    };
  }, []);

  useEffect(() => {
    if (!socket) return;

    const onMessage = (message: ChatMessage) => {
      setMessages((prev) => [...prev, message]);
    };

    const onPresence = (nextUsers: User[]) => {
      setUsers(nextUsers);
    };

    const onTyping = ({ userId, userName, isTyping }: TypingEvent) => {
      setTypingUsers((prev) => {
        const next = new Map(prev);
        if (isTyping) {
          next.set(userId, userName);
        } else {
          next.delete(userId);
        }
        return next;
      });
    };

    socket.on("message", onMessage);
    socket.on("presence", onPresence);
    socket.on("typing", onTyping);

    return () => {
      socket.off("message", onMessage);
      socket.off("presence", onPresence);
      socket.off("typing", onTyping);
    };
  }, [socket]);

  useEffect(() => {
    setJoined(false);
    setUsers([]);
    setMessages([]);
    setError(null);
    setCurrentUserId("");
    setTypingUsers(new Map());
  }, [roomId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, typingUsers]);

  const handleJoin = useCallback(
    (name: string) => {
      if (!socket) return;
      setIsConnecting(true);
      setError(null);

      socket.emit("join", { roomId, name }, (response: JoinResponse) => {
        setIsConnecting(false);
        if (!response.ok) {
          setError(response.error ?? "Could not join room");
          return;
        }
        setJoined(true);
        setCurrentUserId(socket.id ?? "");
        setUsers(response.users ?? []);
        setMessages(response.messages ?? []);
      });
    },
    [socket, roomId]
  );

  const emitTyping = useCallback(
    (isTyping: boolean) => {
      if (!socket || !joined) return;
      if (isTypingRef.current === isTyping) return;
      isTypingRef.current = isTyping;
      socket.emit("typing", isTyping);
    },
    [socket, joined]
  );

  const handleDraftChange = (value: string) => {
    setDraft(value);
    emitTyping(true);
    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    typingTimeoutRef.current = setTimeout(() => emitTyping(false), 1500);
  };

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    if (!socket || !draft.trim()) return;

    emitTyping(false);
    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);

    socket.emit("message", draft, (response: { ok: boolean; error?: string }) => {
      if (response.ok) {
        setDraft("");
      }
    });
  };

  const typingLabel = useMemo(() => {
    const names = Array.from(typingUsers.values()).filter(
      (name) => name !== users.find((u) => u.id === currentUserId)?.name
    );
    if (names.length === 0) return null;
    if (names.length === 1) return `${names[0]} is typing…`;
    if (names.length === 2) return `${names[0]} and ${names[1]} are typing…`;
    return "Several people are typing…";
  }, [typingUsers, users, currentUserId]);

  if (!joined) {
    return (
      <JoinScreen
        roomId={roomId}
        onJoin={handleJoin}
        error={error}
        isConnecting={isConnecting}
      />
    );
  }

  return (
    <div className="chat-app">
      <header className="chat-header">
        <div className="header-brand">
          <span className="logo-mark small" aria-hidden="true">
            🐕
          </span>
          <div>
            <h1>{room.name}</h1>
            <p>Corgi Cafe · 24/7</p>
          </div>
        </div>
        <nav className="room-nav">
          {Object.values(ROOM_CONFIG).map((r) => (
            <a
              key={r.id}
              href={`#${r.id}`}
              className={r.id === roomId ? "active" : ""}
              onClick={() => {
                setJoined(false);
              }}
            >
              {r.name}
            </a>
          ))}
        </nav>
      </header>

      <div className="chat-body">
        <main className="chat-main">
          <div className="messages" role="log" aria-live="polite">
            {messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={message}
                isOwn={message.userId === currentUserId}
              />
            ))}
            <div ref={messagesEndRef} />
          </div>

          {typingLabel && <p className="typing-indicator">{typingLabel}</p>}

          <form className="composer" onSubmit={handleSend}>
            <input
              type="text"
              value={draft}
              onChange={(e) => handleDraftChange(e.target.value)}
              placeholder="Say something to the room…"
              maxLength={1000}
              autoFocus
            />
            <button type="submit" disabled={!draft.trim()}>
              Send
            </button>
          </form>
        </main>

        <OnlineUsers users={users} currentUserId={currentUserId} />
      </div>
    </div>
  );
}
