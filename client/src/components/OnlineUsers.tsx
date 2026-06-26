import { useState } from "react";
import { PresenceUser } from "../types";
import { UserAvatar } from "./UserAvatar";
import { UserProfileCard } from "./UserProfileCard";

export function OnlineUsers({
  users,
  currentSocketId,
  currentUserId,
}: {
  users: PresenceUser[];
  currentSocketId: string;
  currentUserId: string;
}) {
  const [selected, setSelected] = useState<PresenceUser | null>(null);
  const registered = users.filter((u) => u.isRegistered);
  const guests = users.filter((u) => u.isAnonymous);

  return (
    <>
      <aside className="sidebar">
        <h2>
          Online <span className="count">{users.length}</span>
        </h2>

        {registered.length > 0 && (
          <section className="online-section">
            <h3>Members</h3>
            <ul>
              {registered.map((user) => (
                <OnlineUserRow
                  key={user.socketId}
                  user={user}
                  isYou={user.socketId === currentSocketId}
                  onSelect={() => setSelected(user)}
                />
              ))}
            </ul>
          </section>
        )}

        {guests.length > 0 && (
          <section className="online-section">
            <h3>Guests</h3>
            <ul>
              {guests.map((user) => (
                <OnlineUserRow
                  key={user.socketId}
                  user={user}
                  isYou={user.socketId === currentSocketId}
                  onSelect={() => setSelected(user)}
                />
              ))}
            </ul>
          </section>
        )}

        {users.length === 0 && (
          <p className="online-empty">No one else here yet.</p>
        )}
      </aside>

      {selected && (
        <UserProfileCard
          user={selected}
          isYou={selected.userId === currentUserId}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  );
}

function OnlineUserRow({
  user,
  isYou,
  onSelect,
}: {
  user: PresenceUser;
  isYou: boolean;
  onSelect: () => void;
}) {
  return (
    <li>
      <button
        type="button"
        className={`online-user-btn ${isYou ? "you" : ""}`}
        onClick={onSelect}
      >
        <UserAvatar
          name={user.displayName}
          avatarUrl={user.avatarUrl}
          size="small"
        />
        <span className="online-user-info">
          <span className="online-name">
            {user.displayName}
            {isYou && " (you)"}
          </span>
          {user.bio && <span className="online-bio">{user.bio}</span>}
        </span>
        <span className={`status-dot ${user.isRegistered ? "member" : "guest"}`} />
      </button>
    </li>
  );
}
