const API_BASE = import.meta.env.VITE_API_URL || "";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data as T;
}

export const api = {
  getAuthConfig: () =>
    request<{ google: boolean; twitter: boolean }>("/api/auth/config"),

  getAuthSetup: () => request<import("./types").AuthSetup>("/api/auth/setup"),

  getMe: () => request<{ user: import("./types").UserProfile | null }>("/api/auth/me"),

  loginAnonymous: (displayName: string) =>
    request<{ user: import("./types").UserProfile }>("/api/auth/anonymous", {
      method: "POST",
      body: JSON.stringify({ displayName }),
    }),

  logout: () => request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),

  updateProfile: (payload: Partial<import("./types").UserProfile>) =>
    request<{ user: import("./types").UserProfile }>("/api/profile", {
      method: "PUT",
      body: JSON.stringify({
        displayName: payload.displayName,
        avatarUrl: payload.avatarUrl,
        bio: payload.bio,
        links: payload.links,
      }),
    }),

  getProfile: (userId: string) =>
    request<{ user: import("./types").UserProfile }>(`/api/profile/${userId}`),

  refreshPresence: () =>
    request<{ ok: boolean }>("/api/profile/refresh-presence", { method: "POST" }),

  getGroups: () =>
    request<{ mine: import("./types").Group[]; discover: import("./types").Group[] }>(
      "/api/groups"
    ),

  createGroup: (payload: {
    name: string;
    tag: string;
    description?: string;
    isPublic?: boolean;
  }) =>
    request<{ group: import("./types").Group }>("/api/groups", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getGroup: (id: string) =>
    request<{ group: import("./types").Group }>(`/api/groups/${id}`),

  getGroupByTag: (tag: string) =>
    request<{
      group: import("./types").Group;
      isPrivate: boolean;
      canViewMembers: boolean;
      memberCount: number;
      taggedMembers?: import("./types").GroupMember[];
      members?: import("./types").GroupMember[] | null;
    }>(`/api/groups/by-tag/${encodeURIComponent(tag)}`),

  updateGroup: (
    id: string,
    payload: Partial<{
      name: string;
      description: string;
      isPublic: boolean;
      tagsEnabled: boolean;
    }>
  ) =>
    request<{ group: import("./types").Group }>(`/api/groups/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteGroup: (id: string) =>
    request<{ ok: boolean }>(`/api/groups/${id}`, { method: "DELETE" }),

  joinGroup: (id: string) =>
    request<{ group: import("./types").Group }>(`/api/groups/${id}/join`, {
      method: "POST",
    }),

  leaveGroup: (id: string) =>
    request<{ ok: boolean }>(`/api/groups/${id}/leave`, { method: "POST" }),

  addMember: (groupId: string, userId: string) =>
    request<{ group: import("./types").Group }>(`/api/groups/${groupId}/members`, {
      method: "POST",
      body: JSON.stringify({ userId }),
    }),

  removeMember: (groupId: string, userId: string) =>
    request<{ group: import("./types").Group }>(
      `/api/groups/${groupId}/members/${userId}`,
      { method: "DELETE" }
    ),

  setMemberTag: (groupId: string, userId: string, allowed: boolean) =>
    request<{ group: import("./types").Group }>(
      `/api/groups/${groupId}/members/${userId}/tag`,
      { method: "PUT", body: JSON.stringify({ allowed }) }
    ),

  joinGroupByInvite: (inviteCode: string) =>
    request<{ group: import("./types").Group }>("/api/groups/join-by-invite", {
      method: "POST",
      body: JSON.stringify({ inviteCode }),
    }),

  regenerateGroupInvite: (groupId: string) =>
    request<{ inviteCode: string; group: import("./types").Group }>(
      `/api/groups/${groupId}/regenerate-invite`,
      { method: "POST" }
    ),

  getLocations: () =>
    request<{ locations: import("./types").CafeLocation[] }>("/api/locations"),

  getLocation: (id: string) =>
    request<{
      location: import("./types").CafeLocation;
      checkins: import("./types").CheckinUser[];
    }>(`/api/locations/${id}`),

  checkIn: (locationId: string, message?: string) =>
    request<{
      checkin: import("./types").Checkin;
      checkins: import("./types").CheckinUser[];
    }>(`/api/locations/${locationId}/checkin`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),

  checkOut: () => request<{ ok: boolean }>("/api/checkouts", { method: "POST" }),

  getEvents: (locationId?: string) => {
    const params = new URLSearchParams();
    if (locationId) params.set("locationId", locationId);
    const qs = params.toString();
    return request<{ events: import("./types").CafeEvent[] }>(
      `/api/events${qs ? `?${qs}` : ""}`
    );
  },

  createEvent: (payload: {
    title: string;
    description?: string;
    locationId: string;
    startsAt: string;
    endsAt?: string;
  }) =>
    request<{ event: import("./types").CafeEvent }>("/api/events", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteEvent: (id: string) =>
    request<{ ok: boolean }>(`/api/events/${id}`, { method: "DELETE" }),

  rsvpEvent: (id: string, status: "going" | "interested" | "none") =>
    request<{ event: import("./types").CafeEvent }>(`/api/events/${id}/rsvp`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),

  googleLoginUrl: () => `${API_BASE || window.location.origin}/api/auth/google`,
  twitterLoginUrl: () => `${API_BASE || window.location.origin}/api/auth/twitter`,
};
