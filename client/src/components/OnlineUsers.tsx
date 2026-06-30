import { useState } from "react";
import { GroupTag, PresenceUser } from "../types";
import { CheckinBadge } from "./CheckinBadge";
import { GroupTagList } from "./GroupTag";
import { UserAvatar } from "./UserAvatar";
import { UserProfileCard } from "./UserProfileCard";

export function OnlineUsers({
  users,
  currentSocketId,
  currentUserId,
  onTagClick,
  mobile,
}: {
  users: PresenceUser[];
  currentSocketId: string;
  currentUserId: string;
  onTagClick?: (tag: GroupTag) => void;
  mobile?: boolean;
}) {
  const [selected, setSelected] = useState<PresenceUser | null>(null);
  const registered = users.filter((u) => u.isRegistered);
  const guests = users.filter((u) => u.isAnonymous);

  return (
    <>
      <aside className={`sidebar ${mobile ? "mobile" : ""}`}>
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
                  onTagClick={onTagClick}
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
                  onTagClick={onTagClick}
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
          onTagClick={onTagClick}
        />
      )}
    </>
  );
}

function OnlineUserRow({
  user,
  isYou,
  onSelect,
  onTagClick,
}: {
  user: PresenceUser;
  isYou: boolean;
  onSelect: () => void;
  onTagClick?: (tag: GroupTag) => void;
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
          {user.groupTags?.length > 0 && (
            <GroupTagList tags={user.groupTags} onTagClick={onTagClick} />
          )}
          {user.checkin && <CheckinBadge checkin={user.checkin} />}
          {user.bio && <span className="online-bio">{user.bio}</span>}
        </span>
        <span className={`status-dot ${user.isRegistered ? "member" : "guest"}`} />
      </button>
    </li>
  );
}
