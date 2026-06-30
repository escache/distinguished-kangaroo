import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { io, Socket } from "socket.io-client";
import { OnboardingScreen } from "./components/OnboardingScreen";
import { GroupMembersModal } from "./components/GroupMembersModal";
import { GroupTagList } from "./components/GroupTag";
import { CafePanel } from "./components/CafePanel";
import { GroupsPanel } from "./components/GroupsPanel";
import { OnlineUsers } from "./components/OnlineUsers";
import { ProfileSettings } from "./components/ProfileSettings";
import { UserAvatar } from "./components/UserAvatar";
import { useAuth } from "./hooks/useAuth";
import {
  ChatMessage,
  formatTime,
  getRoomFromHash,
  GroupTag,
  JoinResponse,
  PresenceUser,
  ROOM_CONFIG,
  TypingEvent,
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

function MessageBubble({
  message,
  isOwn,
  onTagClick,
}: {
  message: ChatMessage;
  isOwn: boolean;
  onTagClick?: (tag: GroupTag) => void;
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
        <UserAvatar
          name={message.userName ?? "?"}
          avatarUrl={message.avatarUrl}
          size="medium"
        />
      )}
      <div className="bubble">
        {!isOwn && (
          <span className="author">
            {message.userName}
            {message.isRegistered && <span className="verified-dot" title="Member" />}
          </span>
        )}
        {message.groupTags && message.groupTags.length > 0 && (
          <GroupTagList tags={message.groupTags} onTagClick={onTagClick} />
        )}
        <p>{message.text}</p>
        <time>{formatTime(message.timestamp)}</time>
      </div>
    </div>
  );
}

function mergeMessages(existing: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const byId = new Map<string, ChatMessage>();
  for (const message of existing) byId.set(message.id, message);
  for (const message of incoming) byId.set(message.id, message);
  return Array.from(byId.values()).sort((a, b) => a.timestamp - b.timestamp);
}

export default function App() {
  const roomId = useRoomFromHash();
  const room = ROOM_CONFIG[roomId];
  const auth = useAuth();

  const [socket, setSocket] = useState<Socket | null>(null);
  const [joined, setJoined] = useState(false);
  const [users, setUsers] = useState<PresenceUser[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [currentSocketId, setCurrentSocketId] = useState("");
  const [draft, setDraft] = useState("");
  const [chatError, setChatError] = useState<string | null>(null);
  const [isConnecting, setIsConnecting] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [showGroups, setShowGroups] = useState(false);
  const [showCafe, setShowCafe] = useState(false);
  const [selectedTag, setSelectedTag] = useState<GroupTag | null>(null);
  const [showOnline, setShowOnline] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [socketConnected, setSocketConnected] = useState(false);
  const [typingUsers, setTypingUsers] = useState<Map<string, string>>(new Map());
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const typingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isTypingRef = useRef(false);
  const joinTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const joiningRef = useRef(false);

  useEffect(() => {
    if (auth.loading) return;

    if (!auth.user) {
      setSocket((current) => {
        current?.disconnect();
        return null;
      });
      setJoined(false);
      return;
    }

    const newSocket = io(SOCKET_URL, {
      transports: ["websocket", "polling"],
      withCredentials: true,
    });

    newSocket.on("connect_error", (err) => {
      setChatError(`Could not connect to chat (${err.message}). Try refreshing.`);
      setIsConnecting(false);
    });

    newSocket.on("connect", () => setSocketConnected(true));
    newSocket.on("disconnect", () => {
      setSocketConnected(false);
      setCurrentSocketId("");
    });

    setSocket(newSocket);
    setJoined(false);
    setChatError(null);

    return () => {
      newSocket.disconnect();
    };
  }, [auth.user?.id, auth.loading]);

  useEffect(() => {
    if (!socket) return;

    const onMessage = (message: ChatMessage) => {
      setMessages((prev) => {
        if (prev.some((entry) => entry.id === message.id)) return prev;
        return [...prev, message];
      });
    };

    const onPresence = (nextUsers: PresenceUser[]) => {
      setUsers(nextUsers);
    };

    const onTyping = ({ userId, userName, isTyping }: TypingEvent) => {
      setTypingUsers((prev) => {
        const next = new Map(prev);
        if (isTyping) next.set(userId, userName);
        else next.delete(userId);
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

  const joinRoom = useCallback(() => {
    if (!socket || !auth.user || joiningRef.current) return;
    joiningRef.current = true;
    setIsConnecting(true);
    setChatError(null);

    if (joinTimeoutRef.current) clearTimeout(joinTimeoutRef.current);
    joinTimeoutRef.current = setTimeout(() => {
      joiningRef.current = false;
      setIsConnecting(false);
      setChatError("Timed out joining the room. Click Try again below.");
    }, 15000);

    socket.emit("join", { roomId }, (response: JoinResponse) => {
      joiningRef.current = false;
      if (joinTimeoutRef.current) clearTimeout(joinTimeoutRef.current);
      setIsConnecting(false);
      if (!response?.ok) {
        setChatError(response?.error ?? "Could not join room");
        setJoined(false);
        return;
      }
      setJoined(true);
      setCurrentSocketId(socket.id ?? "");
      setUsers(response.users ?? []);
      setMessages((prev) => mergeMessages(prev, response.messages ?? []));
    });
  }, [socket, auth.user, roomId]);

  useEffect(() => {
    setJoined(false);
    setUsers([]);
    setMessages([]);
    setChatError(null);
    setCurrentSocketId("");
    setTypingUsers(new Map());
  }, [roomId]);

  useEffect(() => {
    if (!auth.user || !socket || auth.loading) return;

    const attemptJoin = () => joinRoom();

    socket.on("connect", attemptJoin);
    if (socket.connected) {
      attemptJoin();
    }

    return () => {
      socket.off("connect", attemptJoin);
    };
  }, [auth.user, socket, auth.loading, roomId, joinRoom]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, typingUsers]);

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
    if (!socket || !joined || !draft.trim()) return;

    emitTyping(false);
    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);

    socket.emit("message", draft, (response: { ok: boolean; error?: string }) => {
      if (response.ok) {
        setDraft("");
        setSendError(null);
      } else if (response.error) {
        setSendError(response.error);
      }
    });
  };

  const typingLabel = useMemo(() => {
    const myName = auth.user?.displayName;
    const names = Array.from(typingUsers.values()).filter((name) => name !== myName);
    if (names.length === 0) return null;
    if (names.length === 1) return `${names[0]} is typing…`;
    if (names.length === 2) return `${names[0]} and ${names[1]} are typing…`;
    return "Several people are typing…";
  }, [typingUsers, auth.user]);

  const handleAnonymous = async (displayName: string) => {
    await auth.loginAnonymous(displayName);
  };

  const handleTagClick = (tag: GroupTag) => {
    setSelectedTag(tag);
  };

  const handleGroupsChanged = async () => {
    await auth.refresh();
  };

  const handleCafeUpdated = async () => {
    await auth.refresh();
  };

  const goToCafeRoom = () => {
    setShowCafe(false);
    window.location.hash = "cafe";
    setJoined(false);
  };

  if (auth.loading) {
    return (
      <div className="join-screen">
        <div className="join-card">
          <p className="subtitle">Loading…</p>
        </div>
      </div>
    );
  }

  if (!auth.user) {
    return (
      <OnboardingScreen
        roomId={roomId}
        authConfig={auth.authConfig}
        onAnonymous={handleAnonymous}
        loading={auth.loading}
        error={auth.error}
      />
    );
  }

  if (!joined) {
    return (
      <div className="join-screen">
        <div className="join-card">
          <UserAvatar
            name={auth.user.displayName}
            avatarUrl={auth.user.avatarUrl}
            size="large"
          />
          <h1>Joining {room.name}…</h1>
          {chatError && <p className="form-error">{chatError}</p>}
          {isConnecting && <p className="subtitle">Connecting to the room</p>}
          {!isConnecting && chatError && (
            <div className="form-actions" style={{ justifyContent: "center", marginTop: "1rem" }}>
              <button
                type="button"
                className="btn-primary"
                onClick={() => {
                  joiningRef.current = false;
                  if (socket && !socket.connected) socket.connect();
                  else joinRoom();
                }}
              >
                Try again
              </button>
              <button
                type="button"
                className="secondary-btn"
                onClick={async () => {
                  await auth.logout();
                  setJoined(false);
                  setChatError(null);
                }}
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="chat-app">
      <header className="chat-header">
        <div className="header-row">
          <div className="header-brand">
            <img
              src="/images/corgi-icon.png"
              alt=""
              className="brand-icon"
              width={36}
              height={36}
            />
            <div>
              <h1>{room.name}</h1>
              <p>Corgi Cafe · 24/7</p>
            </div>
          </div>

          <nav className="room-nav" aria-label="Chat rooms">
            {Object.values(ROOM_CONFIG).map((r) => (
              <a
                key={r.id}
                href={`#${r.id}`}
                className={r.id === roomId ? "active" : ""}
                onClick={() => setJoined(false)}
              >
                {r.name}
              </a>
            ))}
          </nav>
        </div>

        <div className="header-toolbar">
          <button type="button" className="groups-btn" onClick={() => setShowCafe(true)}>
            Cafe
          </button>
          <button type="button" className="groups-btn" onClick={() => setShowGroups(true)}>
            Groups
          </button>
          <button
            type="button"
            className="profile-chip"
            onClick={() => setShowSettings(true)}
          >
            <UserAvatar
              name={auth.user.displayName}
              avatarUrl={auth.user.avatarUrl}
              size="small"
            />
            <span>{auth.user.displayName}</span>
          </button>
        </div>
      </header>

      <div className="chat-body">
        <main className="chat-main">
          <div className="messages" role="log" aria-live="polite">
            {joined && !socketConnected && (
              <p className="reconnect-banner">Reconnecting to the room…</p>
            )}
            {messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={message}
                isOwn={message.userId === auth.user?.id}
                onTagClick={handleTagClick}
              />
            ))}
            <div ref={messagesEndRef} />
          </div>

          {typingLabel && <p className="typing-indicator">{typingLabel}</p>}
          {sendError && <p className="form-error composer-error">{sendError}</p>}

          <form className="composer" onSubmit={handleSend}>
            <input
              type="text"
              value={draft}
              onChange={(e) => handleDraftChange(e.target.value)}
              placeholder="Say something to the room…"
              maxLength={1000}
            />
            <button type="submit" disabled={!draft.trim()}>
              Send
            </button>
          </form>
        </main>

        <OnlineUsers
          users={users}
          currentSocketId={currentSocketId}
          currentUserId={auth.user.id}
          onTagClick={handleTagClick}
        />
      </div>

      <button
        type="button"
        className="mobile-online-fab"
        onClick={() => setShowOnline(true)}
        aria-label={`${users.length} people online`}
      >
        Online · {users.length}
      </button>

      {showOnline && (
        <div className="mobile-online-sheet">
          <div className="mobile-online-backdrop" onClick={() => setShowOnline(false)} />
          <div className="mobile-online-content">
            <div className="mobile-online-header">
              <h2>Online now</h2>
              <button type="button" onClick={() => setShowOnline(false)}>
                ×
              </button>
            </div>
            <OnlineUsers
              users={users}
              currentSocketId={currentSocketId}
              currentUserId={auth.user.id}
              onTagClick={(tag) => {
                setShowOnline(false);
                handleTagClick(tag);
              }}
              mobile
            />
          </div>
        </div>
      )}

      {showSettings && auth.user && (
        <ProfileSettings
          user={auth.user}
          onSave={auth.updateProfile}
          onClose={() => setShowSettings(false)}
          onLogout={auth.logout}
          onTagClick={handleTagClick}
        />
      )}

      {showGroups && auth.user && (
        <GroupsPanel
          user={auth.user}
          onClose={() => setShowGroups(false)}
          onGroupsChanged={handleGroupsChanged}
        />
      )}

      {showCafe && auth.user && (
        <CafePanel
          user={auth.user}
          onClose={() => setShowCafe(false)}
          onUpdated={handleCafeUpdated}
          onSuggestCafeRoom={goToCafeRoom}
        />
      )}

      {selectedTag && (
        <GroupMembersModal tag={selectedTag} onClose={() => setSelectedTag(null)} />
      )}
    </div>
  );
}
