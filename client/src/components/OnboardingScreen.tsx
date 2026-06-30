import { useEffect, useState } from "react";
import { api } from "../api";
import { AuthConfig, AuthSetup, ROOM_CONFIG } from "../types";
import { authErrorMessage } from "../utils";

function OAuthSetupPanel({ show }: { show: boolean }) {
  const [setup, setSetup] = useState<AuthSetup | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!show) return;
    api.getAuthSetup().then(setSetup).catch(() => setSetup(null));
  }, [show]);

  if (!show || !setup) return null;

  return (
    <div className="oauth-setup">
      <button type="button" className="text-btn oauth-setup-toggle" onClick={() => setOpen(!open)}>
        {open ? "Hide OAuth setup" : "Setting up Google / X login?"}
      </button>
      {open && (
        <div className="oauth-setup-panel">
          <p className="section-hint">
            Add these to your <code>.env</code> file, then register the callback URLs in each
            provider console.
          </p>
          <p className="oauth-setup-url">
            <span>Public URL</span>
            <code>{setup.baseUrl}</code>
          </p>
          <p className="oauth-setup-url">
            <span>Google callback</span>
            <code>{setup.google.redirectUri}</code>
          </p>
          <p className="oauth-setup-url">
            <span>X callback</span>
            <code>{setup.twitter.redirectUri}</code>
          </p>
          <p className="section-hint">
            Set <code>BASE_URL=auto</code> so callbacks follow your current domain (tunnel or
            production). Restart the server after updating <code>.env</code>.
          </p>
        </div>
      )}
    </div>
  );
}

export function OnboardingScreen({
  roomId,
  authConfig,
  onAnonymous,
  loading,
  error,
}: {
  roomId: string;
  authConfig: AuthConfig;
  onAnonymous: (displayName: string) => Promise<void>;
  loading: boolean;
  error: string | null;
}) {
  const [displayName, setDisplayName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [nameTouched, setNameTouched] = useState(false);
  const room = ROOM_CONFIG[roomId];

  const authError = new URLSearchParams(window.location.search).get("auth_error");
  const authErrorText = authErrorMessage(authError);
  const trimmedName = displayName.trim();
  const nameTooShort = nameTouched && trimmedName.length > 0 && trimmedName.length < 2;

  const handleAnonymous = async (e: React.FormEvent) => {
    e.preventDefault();
    setNameTouched(true);
    if (trimmedName.length < 2) {
      setLocalError("Display name must be at least 2 characters.");
      return;
    }
    setSubmitting(true);
    setLocalError(null);
    try {
      await onAnonymous(trimmedName);
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "Could not continue as guest");
    } finally {
      setSubmitting(false);
    }
  };

  const bannerError = localError || error || authErrorText;

  return (
    <div className="join-screen">
      <div className="join-card onboarding-card">
        <img
          src="/images/corgi-wordmark.svg"
          alt="Corgi Cafe"
          className="brand-wordmark"
        />
        <p className="eyebrow">San Francisco · 9 Claude Ln</p>
        <h1>Welcome to {room.name}</h1>
        <p className="subtitle">{room.description}</p>

        {bannerError && <p className="form-error banner-error">{bannerError}</p>}

        <div className="onboarding-options">
          <section className="onboard-section">
            <h2>Create your presence</h2>
            <p className="section-hint">
              Sign in to save your profile, photo, and links across visits.
            </p>

            <div className="oauth-buttons">
              <a
                href={api.googleLoginUrl()}
                className={`oauth-btn google ${!authConfig.google ? "disabled" : ""}`}
                aria-disabled={!authConfig.google}
                onClick={(e) => !authConfig.google && e.preventDefault()}
              >
                <GoogleIcon />
                Continue with Google
              </a>
              <a
                href={api.twitterLoginUrl()}
                className={`oauth-btn twitter ${!authConfig.twitter ? "disabled" : ""}`}
                aria-disabled={!authConfig.twitter}
                onClick={(e) => !authConfig.twitter && e.preventDefault()}
              >
                <TwitterIcon />
                Continue with X
              </a>
            </div>

            {!authConfig.google && !authConfig.twitter && (
              <p className="oauth-hint">
                Google and X sign-in need API keys in the server <code>.env</code> file. Continue
                as guest below, or expand setup instructions.
              </p>
            )}
            <OAuthSetupPanel show={!authConfig.google || !authConfig.twitter} />
          </section>

          <div className="onboard-divider">
            <span>or</span>
          </div>

          <section className="onboard-section">
            <h2>Continue as guest</h2>
            <p className="section-hint">
              Chat anonymously with a display name. No profile saved after you leave.
            </p>

            <form onSubmit={handleAnonymous} className="join-form" noValidate>
              <label htmlFor="display-name">Display name</label>
              <input
                id="display-name"
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                onBlur={() => setNameTouched(true)}
                placeholder="e.g. Alex the Builder"
                maxLength={32}
                disabled={loading || submitting}
                aria-invalid={nameTooShort}
                aria-describedby={nameTooShort ? "display-name-hint" : undefined}
              />
              {nameTooShort && (
                <p id="display-name-hint" className="form-error">
                  Use at least 2 characters.
                </p>
              )}
              <button
                type="submit"
                className="secondary-btn"
                disabled={loading || submitting || trimmedName.length < 2}
              >
                {submitting ? "Joining…" : "Enter as guest"}
              </button>
            </form>
          </section>
        </div>

        <div className="room-switch">
          <span>Also available:</span>
          {Object.values(ROOM_CONFIG)
            .filter((r) => r.id !== roomId)
            .map((r) => (
              <a key={r.id} href={`#${r.id}`}>
                {r.name}
              </a>
            ))}
        </div>

        <p className="cafe-note">Open 24/7 for the builders</p>
      </div>
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M17.64 9.2c0-.637-.057-1.251-.164-1.84H9v3.481h4.844a4.14 4.14 0 0 1-1.796 2.716v2.259h2.908c1.702-1.567 2.684-3.875 2.684-6.616z"
      />
      <path
        fill="#34A853"
        d="M9 18c2.43 0 4.467-.806 5.956-2.18l-2.908-2.259c-.806.54-1.837.86-3.048.86-2.344 0-4.328-1.584-5.036-3.711H.957v2.332A8.997 8.997 0 0 0 9 18z"
      />
      <path
        fill="#FBBC05"
        d="M3.964 10.71A5.41 5.41 0 0 1 3.682 9c0-.593.102-1.17.282-1.71V4.958H.957A8.996 8.996 0 0 0 0 9c0 1.452.348 2.827.957 4.042l3.007-2.332z"
      />
      <path
        fill="#EA4335"
        d="M9 3.58c1.321 0 2.508.454 3.44 1.345l2.582-2.58C13.463.891 11.426 0 9 0A8.997 8.997 0 0 0 .957 4.958L3.964 7.29C4.672 5.163 6.656 3.58 9 3.58z"
      />
    </svg>
  );
}

function TwitterIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
    </svg>
  );
}
