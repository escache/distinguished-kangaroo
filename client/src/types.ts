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

export interface GroupTag {
  id: string;
  name: string;
  tag: string;
  isPublic: boolean;
}

export interface CafeLocation {
  id: string;
  name: string;
  address: string;
  city: string;
  slug: string;
  timezone: string;
}

export interface Checkin {
  id: string;
  message: string;
  checkedInAt: number;
  location: CafeLocation;
}

export interface CheckinUser {
  id: string;
  message: string;
  checkedInAt: number;
  user: {
    id: string;
    displayName: string;
    avatarUrl: string | null;
    bio: string;
    provider: string;
  };
}

export interface CafeEvent {
  id: string;
  title: string;
  description: string;
  locationId: string;
  locationName?: string;
  creatorId: string;
  creatorName?: string;
  startsAt: number;
  endsAt: number | null;
  createdAt: number;
  rsvpCount: number;
  myRsvp: "going" | "interested" | null;
  attendees?: { id: string; displayName: string; avatarUrl: string | null; status: string }[];
}

export interface GroupMember {
  userId: string;
  displayName: string;
  avatarUrl: string | null;
  bio?: string;
  provider?: string;
  role: "admin" | "member";
  tagAllowed: boolean;
  joinedAt: number;
  groupTags?: GroupTag[];
}

export interface Group {
  id: string;
  name: string;
  tag: string;
  description: string;
  isPublic: boolean;
  tagsEnabled: boolean;
  creatorId: string;
  memberCount: number;
  createdAt: number;
  inviteCode?: string | null;
  role?: "admin" | "member";
  tagAllowed?: boolean;
  myRole?: "admin" | "member" | null;
  myTagAllowed?: boolean;
  members?: GroupMember[];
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
  groupTags: GroupTag[];
  checkin: Checkin | null;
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
  groupTags: GroupTag[];
  checkin: Checkin | null;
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
  groupTags?: GroupTag[];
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

export interface OAuthProviderSetup {
  configured: boolean;
  redirectUri: string;
}

export interface AuthSetup {
  baseUrl: string;
  google: OAuthProviderSetup;
  twitter: OAuthProviderSetup;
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
  builders: {
    id: "builders",
    name: "Builder Desk",
    description: "Ship, debug, and collab with fellow builders — open 24/7",
  },
};

export const DEFAULT_ROOM = "host";

export function getRoomFromHash(): string {
  const hash = window.location.hash.replace("#", "").toLowerCase();
  const roomPart = hash.split("?")[0];
  if (!roomPart) return DEFAULT_ROOM;
  if (roomPart in ROOM_CONFIG) return roomPart;
  return DEFAULT_ROOM;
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
    "#ff5c00",
    "#7968fa",
    "#2a4826",
    "#191919",
    "#cc4a00",
    "#7857ff",
    "#1f5d2e",
    "#626262",
  ];
  let hash = 0;
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash);
  }
  return colors[Math.abs(hash) % colors.length];
}

export function formatDateTime(timestamp: number, timezone = "America/Los_Angeles"): string {
  return new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: timezone,
  }).format(new Date(timestamp));
}

export function formatEventRange(
  startsAt: number,
  endsAt: number | null,
  timezone = "America/Los_Angeles"
): string {
  const start = formatDateTime(startsAt, timezone);
  if (!endsAt) return start;
  const end = new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: timezone,
  }).format(new Date(endsAt));
  return `${start} – ${end}`;
}

export function providerLabel(provider: string): string {
  if (provider === "google") return "Google";
  if (provider === "twitter") return "X / Twitter";
  return "Guest";
}
