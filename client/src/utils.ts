export function normalizeGroupTag(tag: string): string {
  return tag
    .trim()
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(/[^a-z0-9-]/g, "")
    .slice(0, 32);
}

const AUTH_ERROR_MESSAGES: Record<string, string> = {
  invalid_state: "Your sign-in session expired. Please try again.",
  session_failed: "Signed in, but we could not save your session. Try again.",
  redirect_uri_mismatch:
    "OAuth redirect URI mismatch. Add the callback URL shown below to your Google/X app settings.",
  google_token: "Google sign-in was cancelled or denied.",
  google_profile: "Could not load your Google profile. Please try again.",
  google_failed: "Google sign-in failed. Please try again.",
  twitter_token: "X sign-in was cancelled or denied.",
  twitter_profile: "Could not load your X profile. Please try again.",
  twitter_failed: "X sign-in failed. Please try again.",
};

export function authErrorMessage(code: string | null): string | null {
  if (!code) return null;
  return AUTH_ERROR_MESSAGES[code] ?? "Sign-in failed. Please try again.";
}
