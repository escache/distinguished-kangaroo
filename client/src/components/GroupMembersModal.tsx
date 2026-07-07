import { useEffect, useState } from "react";
import { api } from "../api";
import { GroupMember, GroupTag } from "../types";
import { GroupTagPill } from "./GroupTag";
import { UserAvatar } from "./UserAvatar";

export function GroupMembersModal({
  tag,
  onClose,
}: {
  tag: GroupTag;
  onClose: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<{
    group: GroupTag & { description?: string; memberCount?: number };
    isPrivate: boolean;
    canViewMembers: boolean;
    memberCount: number;
    taggedMembers?: GroupMember[];
    members?: GroupMember[] | null;
  } | null>(null);

  useEffect(() => {
    api
      .getGroupByTag(tag.tag)
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [tag.tag]);

  return (
    <div className="profile-card-overlay" onClick={onClose}>
      <div
        className="profile-card group-members-modal"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label={`${tag.name} members`}
      >
        <button type="button" className="profile-card-close" onClick={onClose}>
          ×
        </button>

        <div className="group-modal-header">
          <GroupTagPill tag={tag} />
          <h3>{tag.name}</h3>
          <p className="section-hint">
            {tag.isPublic ? "Public group" : "Private group"}
            {data && ` · ${data.memberCount} member${data.memberCount === 1 ? "" : "s"}`}
          </p>
        </div>

        {loading && <p className="subtitle">Loading members…</p>}
        {error && <p className="form-error">{error}</p>}

        {data && !data.canViewMembers && (
          <p className="private-group-notice">
            This is a private group. Only members can see the full member list.
          </p>
        )}

        {data?.canViewMembers && (
          <>
            {data.taggedMembers && data.taggedMembers.length > 0 && (
              <section className="group-member-section">
                <h4>Wearing this tag</h4>
                <ul className="group-member-list">
                  {data.taggedMembers.map((member) => (
                    <MemberRow key={member.userId} member={member} />
                  ))}
                </ul>
              </section>
            )}

            {data.members && data.members.length > 0 && (
              <section className="group-member-section">
                <h4>All members</h4>
                <ul className="group-member-list">
                  {data.members.map((member) => (
                    <MemberRow key={member.userId} member={member} showTagStatus />
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  );
}

function MemberRow({
  member,
  showTagStatus,
}: {
  member: GroupMember;
  showTagStatus?: boolean;
}) {
  return (
    <li className="group-member-row">
      <UserAvatar name={member.displayName} avatarUrl={member.avatarUrl} size="small" />
      <div className="group-member-info">
        <span className="online-name">
          {member.displayName}
          {member.role === "admin" && <span className="admin-badge">Admin</span>}
        </span>
        {member.bio && <span className="online-bio">{member.bio}</span>}
      </div>
      {showTagStatus && (
        <span className={`tag-status ${member.tagAllowed ? "on" : "off"}`}>
          {member.tagAllowed ? "tag on" : "tag off"}
        </span>
      )}
    </li>
  );
}
