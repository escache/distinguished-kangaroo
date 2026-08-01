import { avatarColor, getInitials } from "../types";

interface UserAvatarProps {
  name: string;
  avatarUrl?: string | null;
  size?: "small" | "medium" | "large";
  className?: string;
}

const sizes = {
  small: 28,
  medium: 36,
  large: 72,
};

export function UserAvatar({
  name,
  avatarUrl,
  size = "medium",
  className = "",
}: UserAvatarProps) {
  const px = sizes[size];

  if (avatarUrl) {
    return (
      <img
        src={avatarUrl}
        alt=""
        className={`avatar-img ${size} ${className}`}
        width={px}
        height={px}
      />
    );
  }

  return (
    <div
      className={`avatar ${size} ${className}`}
      style={{ backgroundColor: avatarColor(name), width: px, height: px }}
      aria-hidden="true"
    >
      {getInitials(name)}
    </div>
  );
}

export function profileToAvatarProps(profile: {
  displayName: string;
  avatarUrl?: string | null;
}) {
  return {
    name: profile.displayName,
    avatarUrl: profile.avatarUrl,
  };
}
