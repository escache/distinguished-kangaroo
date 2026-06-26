import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { AuthConfig, UserProfile } from "../types";

export function useAuth() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authConfig, setAuthConfig] = useState<AuthConfig>({
    google: false,
    twitter: false,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [{ user: me }, config] = await Promise.all([
        api.getMe(),
        api.getAuthConfig(),
      ]);
      setUser(me);
      setAuthConfig(config);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load session");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const loginAnonymous = async (displayName: string) => {
    setError(null);
    const { user: created } = await api.loginAnonymous(displayName);
    setUser(created);
    return created;
  };

  const logout = async () => {
    await api.logout();
    setUser(null);
  };

  const updateProfile = async (payload: Partial<UserProfile>) => {
    const { user: updated } = await api.updateProfile(payload);
    setUser(updated);
    await api.refreshPresence();
    return updated;
  };

  return {
    user,
    authConfig,
    loading,
    error,
    setError,
    refresh,
    loginAnonymous,
    logout,
    updateProfile,
  };
}
