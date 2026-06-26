export interface Room {
  id: string;
  name: string;
  description: string;
}

export interface ProfileLink {
  id?: string;
  label: string;
  url: string;
}

export interface UserProfile {
  id: string;
  displayName: string;
  avatarUrl: string | null;
  bio: string;
  provider: "anonymous" | "google" | "twitter";
  isAnonymous: boolean;
  isRegistered: boolean;
  links: ProfileLink[];
}

export interface PresenceUser {
  socketId: string;
  userId: string;
  displayName: string;
  avatarUrl: string | null;
  bio: string;
  provider: string;
  isAnonymous: boolean;
  isRegistered: boolean;
  links: ProfileLink[];
  joinedAt: number;
}

export interface ChatMessage {
  id: string;
  type: "chat" | "system";
  userId?: string;
  socketId?: string;
  userName?: string;
  avatarUrl?: string | null;
  isRegistered?: boolean;
  text: string;
  timestamp: number;
}

export interface JoinResponse {
  ok: boolean;
  error?: string;
  users?: PresenceUser[];
  messages?: ChatMessage[];
  room?: Room;
  me?: UserProfile;
}

export interface TypingEvent {
  userId: string;
  socketId: string;
  userName: string;
  isTyping: boolean;
}

export interface AuthConfig {
  google: boolean;
  twitter: boolean;
}

export const ROOM_CONFIG: Record<string, Room> = {
  host: {
    id: "host",
    name: "Host Lounge",
    description: "Connect with fellow event hosts at Corgi Cafe",
  },
  cafe: {
    id: "cafe",
    name: "Cafe Floor",
    description: "Chat with builders and customers at the cafe",
  },
};

export function getRoomFromHash(): string {
  const hash = window.location.hash.replace("#", "").toLowerCase();
  const roomPart = hash.split("?")[0];
  if (roomPart === "host" || roomPart === "") return "host";
  if (roomPart === "cafe") return "cafe";
  return "host";
}

export function formatTime(timestamp: number): string {
  return new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(timestamp));
}

export function getInitials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function avatarColor(name: string): string {
  const colors = [
    "#c45c26",
    "#8b5a2b",
    "#d4a574",
    "#6b4423",
    "#e07b39",
    "#a0522d",
    "#cd853f",
    "#b8860b",
  ];
  let hash = 0;
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash);
  }
  return colors[Math.abs(hash) % colors.length];
}

export function providerLabel(provider: string): string {
  if (provider === "google") return "Google";
  if (provider === "twitter") return "X / Twitter";
  return "Guest";
}
