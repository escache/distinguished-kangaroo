import { useState } from "react";
import { ProfileLink, UserProfile } from "../types";
import { GroupTagList } from "./GroupTag";
import { UserAvatar } from "./UserAvatar";

const emptyLink = (): ProfileLink => ({ label: "", url: "" });

export function ProfileSettings({
  user,
  onSave,
  onClose,
  onLogout,
  onTagClick,
}: {
  user: UserProfile;
  onSave: (payload: Partial<UserProfile>) => Promise<unknown>;
  onClose: () => void;
  onLogout: () => Promise<void>;
  onTagClick?: (tag: import("../types").GroupTag) => void;
}) {
  const [displayName, setDisplayName] = useState(user.displayName);
  const [avatarUrl, setAvatarUrl] = useState(user.avatarUrl ?? "");
  const [bio, setBio] = useState(user.bio);
  const [links, setLinks] = useState<ProfileLink[]>(
    user.links.length > 0 ? user.links : [emptyLink()]
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmedName = displayName.trim();
    if (trimmedName.length < 2) {
      setError("Display name must be at least 2 characters.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave({
        displayName: trimmedName,
        avatarUrl: avatarUrl.trim() || null,
        bio: bio.trim(),
        links: links.filter((l) => l.label.trim() && l.url.trim()),
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile");
    } finally {
      setSaving(false);
    }
  };

  const updateLink = (index: number, field: keyof ProfileLink, value: string) => {
    setLinks((prev) =>
      prev.map((link, i) => (i === index ? { ...link, [field]: value } : link))
    );
  };

  const addLink = () => {
    if (links.length < 8) setLinks((prev) => [...prev, emptyLink()]);
  };

  const removeLink = (index: number) => {
    setLinks((prev) => prev.filter((_, i) => i !== index));
  };

  return (
    <div className="profile-card-overlay" onClick={onClose}>
      <div
        className="profile-settings"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Profile settings"
      >
        <div className="settings-header">
          <h2>Your profile</h2>
          <button type="button" className="profile-card-close" onClick={onClose}>
            ×
          </button>
        </div>

        <div className="settings-preview">
          <UserAvatar
            name={displayName || user.displayName}
            avatarUrl={avatarUrl || null}
            size="large"
          />
          <div>
            <p className="settings-name">{displayName || "Your name"}</p>
            <span className={`member-badge ${user.isRegistered ? "registered" : "guest"}`}>
              {user.isRegistered ? "Registered member" : "Guest session"}
            </span>
            {user.groupTags?.length > 0 && (
              <GroupTagList tags={user.groupTags} onTagClick={onTagClick} />
            )}
          </div>
        </div>

        <form onSubmit={handleSave} className="settings-form" noValidate>
          <label htmlFor="profile-display-name">
            Display name
            <input
              id="profile-display-name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              maxLength={32}
              required
              minLength={2}
            />
          </label>

          <label htmlFor="profile-avatar-url">
            Profile photo URL
            <input
              id="profile-avatar-url"
              type="url"
              value={avatarUrl}
              onChange={(e) => setAvatarUrl(e.target.value)}
              placeholder="https://example.com/photo.jpg"
            />
          </label>

          <label htmlFor="profile-bio">
            Bio
            <textarea
              id="profile-bio"
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              maxLength={280}
              rows={3}
              placeholder="What are you building? Hosting an event?"
            />
          </label>

          <fieldset className="links-fieldset">
            <legend>Links</legend>
            <p className="section-hint">Share your site, portfolio, or socials.</p>
            {links.map((link, index) => (
              <div key={index} className="link-row">
                <input
                  value={link.label}
                  onChange={(e) => updateLink(index, "label", e.target.value)}
                  placeholder="Label"
                  maxLength={40}
                />
                <input
                  type="url"
                  value={link.url}
                  onChange={(e) => updateLink(index, "url", e.target.value)}
                  placeholder="https://"
                />
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => removeLink(index)}
                  aria-label="Remove link"
                >
                  ×
                </button>
              </div>
            ))}
            {links.length < 8 && (
              <button type="button" className="text-btn" onClick={addLink}>
                + Add link
              </button>
            )}
          </fieldset>

          {error && <p className="form-error">{error}</p>}

          <div className="settings-actions">
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? "Saving…" : "Save profile"}
            </button>
            <button
              type="button"
              className="secondary-btn"
              onClick={async () => {
                await onLogout();
                onClose();
              }}
            >
              Sign out
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
