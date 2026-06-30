import { useEffect, useState } from "react";
import { api } from "../api";
import { Group, UserProfile } from "../types";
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
  const [error, setError] = useState<string | null>(null);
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
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      await api.createGroup({ name, tag, description, isPublic });
      setShowCreate(false);
      setName("");
      setTag("");
      setDescription("");
      load();
      onGroupsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create group");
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
      setError(err instanceof Error ? err.message : "Could not join group");
    }
  };

  const handleJoinInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteCode.trim()) return;
    setJoiningInvite(true);
    setError(null);
    try {
      await api.joinGroupByInvite(inviteCode.trim());
      setInviteCode("");
      load();
      onGroupsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid invite code");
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
          <form onSubmit={handleCreate} className="create-group-form">
            <label>
              Group name
              <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={64} />
            </label>
            <label>
              Group tag
              <input
                value={tag}
                onChange={(e) => setTag(e.target.value.toLowerCase())}
                placeholder="e.g. builders"
                required
                maxLength={32}
                pattern="[a-z0-9][a-z0-9-]{1,30}[a-z0-9]"
              />
            </label>
            <label>
              Description
              <textarea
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
              Public group (anyone can join)
            </label>
            <button type="submit" disabled={creating}>
              {creating ? "Creating…" : "Create group"}
            </button>
          </form>
        )}

        {error && <p className="form-error">{error}</p>}
        {loading && <p className="subtitle">Loading…</p>}

        <form onSubmit={handleJoinInvite} className="invite-join-form">
          <label>
            Join private group with invite code
            <div className="invite-row">
              <input
                value={inviteCode}
                onChange={(e) => setInviteCode(e.target.value)}
                placeholder="e.g. a1b2c3d4"
                maxLength={16}
              />
              <button type="submit" className="secondary-btn" disabled={joiningInvite}>
                {joiningInvite ? "…" : "Join"}
              </button>
            </div>
          </label>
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
