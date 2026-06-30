import { useEffect, useState } from "react";
import { api } from "../api";
import { Group, UserProfile } from "../types";
import { normalizeGroupTag } from "../utils";
import { GroupSettings } from "./GroupSettings";

export function GroupsPanel({
  user,
  onClose,
  onGroupsChanged,
}: {
  user: UserProfile;
  onClose: () => void;
  onGroupsChanged: () => void;
}) {
  const [mine, setMine] = useState<Group[]>([]);
  const [discover, setDiscover] = useState<Group[]>([]);
  const [loading, setLoading] = useState(true);
  const [createError, setCreateError] = useState<string | null>(null);
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [managing, setManaging] = useState<Group | null>(null);

  const [name, setName] = useState("");
  const [tag, setTag] = useState("");
  const [description, setDescription] = useState("");
  const [isPublic, setIsPublic] = useState(true);
  const [creating, setCreating] = useState(false);
  const [inviteCode, setInviteCode] = useState("");
  const [joiningInvite, setJoiningInvite] = useState(false);

  const load = () => {
    setLoading(true);
    api
      .getGroups()
      .then((data) => {
        setMine(data.mine);
        setDiscover(data.discover);
      })
      .catch((err) => setListError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setCreateError(null);
    try {
      const normalizedTag = normalizeGroupTag(tag);
      await api.createGroup({ name: name.trim(), tag: normalizedTag, description, isPublic });
      setShowCreate(false);
      setName("");
      setTag("");
      setDescription("");
      load();
      onGroupsChanged();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : "Could not create group");
    } finally {
      setCreating(false);
    }
  };

  const handleJoin = async (groupId: string) => {
    try {
      await api.joinGroup(groupId);
      load();
      onGroupsChanged();
    } catch (err) {
      setListError(err instanceof Error ? err.message : "Could not join group");
    }
  };

  const handleJoinInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteCode.trim()) return;
    setJoiningInvite(true);
    setInviteError(null);
    try {
      await api.joinGroupByInvite(inviteCode.trim());
      setInviteCode("");
      load();
      onGroupsChanged();
    } catch (err) {
      setInviteError(err instanceof Error ? err.message : "Invalid invite code");
    } finally {
      setJoiningInvite(false);
    }
  };

  if (managing) {
    return (
      <GroupSettings
        groupId={managing.id}
        onClose={() => setManaging(null)}
        onUpdated={() => {
          load();
          onGroupsChanged();
        }}
      />
    );
  }

  return (
    <div className="profile-card-overlay" onClick={onClose}>
      <div
        className="profile-settings groups-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Groups"
      >
        <div className="settings-header">
          <h2>Groups</h2>
          <button type="button" className="profile-card-close" onClick={onClose}>
            ×
          </button>
        </div>

        {user.isAnonymous ? (
          <p className="section-hint">
            Sign in with Google or X to create groups. Guests can still join public groups.
          </p>
        ) : (
          <button
            type="button"
            className="create-group-btn"
            onClick={() => setShowCreate(!showCreate)}
          >
            {showCreate ? "Cancel" : "+ Create a group"}
          </button>
        )}

        {showCreate && (
          <form onSubmit={handleCreate} className="create-group-form" noValidate>
            <label htmlFor="group-name">
              Group name
              <input
                id="group-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                maxLength={64}
                placeholder="e.g. Corgi Builders"
              />
            </label>
            <label htmlFor="group-tag">
              Group tag
              <input
                id="group-tag"
                value={tag}
                onChange={(e) => setTag(normalizeGroupTag(e.target.value))}
                placeholder="e.g. builders"
                required
                maxLength={32}
                pattern="[a-z0-9][a-z0-9-]{1,30}[a-z0-9]"
              />
              <span className="form-hint">Lowercase letters, numbers, and hyphens only (3–32 chars).</span>
            </label>
            <label htmlFor="group-description">
              Description
              <textarea
                id="group-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                maxLength={280}
                rows={2}
                placeholder="What's this group about?"
              />
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={isPublic}
                onChange={(e) => setIsPublic(e.target.checked)}
              />
              Public group (anyone can join)
            </label>
            {createError && <p className="form-error">{createError}</p>}
            <div className="form-actions">
              <button type="submit" className="btn-primary" disabled={creating}>
                {creating ? "Creating…" : "Create group"}
              </button>
            </div>
          </form>
        )}

        {listError && <p className="form-error">{listError}</p>}
        {loading && <p className="subtitle">Loading…</p>}

        <form onSubmit={handleJoinInvite} className="invite-join-form" noValidate>
          <label htmlFor="invite-code">
            Join private group with invite code
            <div className="invite-row">
              <input
                id="invite-code"
                value={inviteCode}
                onChange={(e) => setInviteCode(e.target.value)}
                placeholder="e.g. a1b2c3d4"
                maxLength={16}
                required
              />
              <button type="submit" className="secondary-btn" disabled={joiningInvite}>
                {joiningInvite ? "…" : "Join"}
              </button>
            </div>
          </label>
          {inviteError && <p className="form-error">{inviteError}</p>}
        </form>

        {mine.length > 0 && (
          <section className="groups-section">
            <h3>Your groups</h3>
            <ul className="groups-list">
              {mine.map((group) => (
                <li key={group.id} className="group-list-item">
                  <div>
                    <strong>{group.name}</strong>
                    <span className="group-list-tag">{group.tag}</span>
                    <span className={`visibility-badge ${group.isPublic ? "public" : "private"}`}>
                      {group.isPublic ? "Public" : "Private"}
                    </span>
                    {group.role === "admin" && <span className="admin-badge">Admin</span>}
                  </div>
                  <div className="group-list-actions">
                    {group.role === "admin" && (
                      <button type="button" className="text-btn" onClick={() => setManaging(group)}>
                        Settings
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        )}

        {discover.length > 0 && (
          <section className="groups-section">
            <h3>Discover public groups</h3>
            <ul className="groups-list">
              {discover.map((group) => (
                <li key={group.id} className="group-list-item">
                  <div>
                    <strong>{group.name}</strong>
                    <span className="group-list-tag">{group.tag}</span>
                    <span className="section-hint">{group.memberCount} members</span>
                  </div>
                  <button type="button" className="text-btn" onClick={() => handleJoin(group.id)}>
                    Join
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
