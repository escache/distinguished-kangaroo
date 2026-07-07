import { GroupTag, PresenceUser, providerLabel } from "../types";
import { CheckinBadge } from "./CheckinBadge";
import { GroupTagList } from "./GroupTag";
import { UserAvatar } from "./UserAvatar";

export function UserProfileCard({
  user,
  isYou,
  onClose,
  onTagClick,
}: {
  user: PresenceUser;
  isYou?: boolean;
  onClose: () => void;
  onTagClick?: (tag: GroupTag) => void;
}) {
  return (
    <div className="profile-card-overlay" onClick={onClose}>
      <div
        className="profile-card"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label={`${user.displayName}'s profile`}
      >
        <button type="button" className="profile-card-close" onClick={onClose}>
          ×
        </button>

        <div className="profile-card-header">
          <UserAvatar
            name={user.displayName}
            avatarUrl={user.avatarUrl}
            size="large"
          />
          <div>
            <h3>
              {user.displayName}
              {isYou && <span className="you-badge">You</span>}
            </h3>
            <span className={`member-badge ${user.isRegistered ? "registered" : "guest"}`}>
              {user.isRegistered ? providerLabel(user.provider) : "Guest"}
            </span>
          </div>
        </div>

        {user.groupTags?.length > 0 && (
          <GroupTagList tags={user.groupTags} onTagClick={onTagClick} />
        )}

        {user.checkin && <CheckinBadge checkin={user.checkin} />}

        {user.bio && <p className="profile-bio">{user.bio}</p>}

        {user.links.length > 0 && (
          <div className="profile-links">
            <h4>Links</h4>
            <ul>
              {user.links.map((link) => (
                <li key={link.id ?? link.url}>
                  <a href={link.url} target="_blank" rel="noopener noreferrer">
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        )}

        <p className="profile-meta">
          Joined this room {new Date(user.joinedAt).toLocaleTimeString()}
        </p>
      </div>
    </div>
  );
}
