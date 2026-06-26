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

  googleLoginUrl: () => `${API_BASE || window.location.origin}/api/auth/google`,
  twitterLoginUrl: () => `${API_BASE || window.location.origin}/api/auth/twitter`,
};
