import { useEffect, useState } from "react";
import { api } from "../api";
import { Group, GroupMember } from "../types";
import { UserAvatar } from "./UserAvatar";

export function GroupSettings({
  groupId,
  onClose,
  onUpdated,
}: {
  groupId: string;
  onClose: () => void;
  onUpdated: () => void;
}) {
  const [group, setGroup] = useState<Group | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [addUserId, setAddUserId] = useState("");

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [isPublic, setIsPublic] = useState(true);
  const [tagsEnabled, setTagsEnabled] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .getGroup(groupId)
      .then(({ group: g }) => {
        setGroup(g);
        setName(g.name);
        setDescription(g.description);
        setIsPublic(g.isPublic);
        setTagsEnabled(g.tagsEnabled);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [groupId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.updateGroup(groupId, { name, description, isPublic, tagsEnabled });
      load();
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  };

  const toggleMemberTag = async (member: GroupMember) => {
    try {
      await api.setMemberTag(groupId, member.userId, !member.tagAllowed);
      load();
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update tag");
    }
  };

  const removeMember = async (userId: string) => {
    try {
      await api.removeMember(groupId, userId);
      load();
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove member");
    }
  };

  const addMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addUserId.trim()) return;
    try {
      await api.addMember(groupId, addUserId.trim());
      setAddUserId("");
      load();
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add member");
    }
  };

  const handleDelete = async () => {
    if (!confirm("Delete this group permanently?")) return;
    try {
      await api.deleteGroup(groupId);
      onUpdated();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete group");
    }
  };

  if (loading) {
    return (
      <div className="profile-card-overlay" onClick={onClose}>
        <div className="profile-settings" onClick={(e) => e.stopPropagation()}>
          <p>Loading…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="profile-card-overlay" onClick={onClose}>
      <div
        className="profile-settings group-settings"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Group settings"
      >
        <div className="settings-header">
          <h2>Group settings</h2>
          <button type="button" className="profile-card-close" onClick={onClose}>
            ×
          </button>
        </div>

        <p className="group-tag-display">
          Tag: <strong>{group?.tag}</strong>
        </p>

        <form onSubmit={handleSave} className="settings-form" noValidate>
          <label htmlFor="group-settings-name">
            Group name
            <input
              id="group-settings-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={64}
              required
            />
          </label>
          <label htmlFor="group-settings-description">
            Description
            <textarea
              id="group-settings-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              maxLength={280}
              rows={2}
            />
          </label>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={isPublic}
              onChange={(e) => setIsPublic(e.target.checked)}
            />
            Public group
          </label>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={tagsEnabled}
              onChange={(e) => setTagsEnabled(e.target.checked)}
            />
            Group tags enabled
          </label>
          <div className="form-actions">
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? "Saving…" : "Save settings"}
            </button>
          </div>
        </form>

        {!isPublic && group?.inviteCode && (
          <div className="invite-code-box">
            <h3>Invite link</h3>
            <p className="section-hint">Share this code so others can join your private group.</p>
            <code className="invite-code">{group.inviteCode}</code>
            <button
              type="button"
              className="text-btn"
              onClick={async () => {
                try {
                  const { inviteCode: code } = await api.regenerateGroupInvite(groupId);
                  setGroup((g) => (g ? { ...g, inviteCode: code } : g));
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not regenerate");
                }
              }}
            >
              Regenerate code
            </button>
          </div>
        )}

        <section className="groups-section">
          <h3>Members & group tags</h3>
          <p className="section-hint">
            Allow members to display this group's tag on their profile, or remove it.
          </p>
          <ul className="group-member-list admin-list">
            {group?.members?.map((member) => (
              <li key={member.userId} className="group-member-row admin-row">
                <UserAvatar name={member.displayName} avatarUrl={member.avatarUrl} size="small" />
                <div className="group-member-info">
                  <span className="online-name">
                    {member.displayName}
                    {member.role === "admin" && <span className="admin-badge">Admin</span>}
                  </span>
                </div>
                <div className="admin-actions">
                  <button
                    type="button"
                    className={`tag-toggle ${member.tagAllowed ? "on" : "off"}`}
                    onClick={() => toggleMemberTag(member)}
                  >
                    {member.tagAllowed ? "Remove tag" : "Allow tag"}
                  </button>
                  {member.role !== "admin" && (
                    <button
                      type="button"
                      className="icon-btn"
                      onClick={() => removeMember(member.userId)}
                      title="Remove member"
                    >
                      ×
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>

        {!isPublic && (
          <form onSubmit={addMember} className="add-member-form" noValidate>
            <label htmlFor="add-member-id">
              Add member by user ID
              <input
                id="add-member-id"
                value={addUserId}
                onChange={(e) => setAddUserId(e.target.value)}
                placeholder="Paste a user ID"
                required
              />
            </label>
            <div className="form-actions">
              <button type="submit" className="secondary-btn">
                Add to private group
              </button>
            </div>
          </form>
        )}

        {error && <p className="form-error">{error}</p>}

        <div className="danger-zone">
          <button type="button" className="danger-btn" onClick={handleDelete}>
            Delete group
          </button>
        </div>
      </div>
    </div>
  );
}
