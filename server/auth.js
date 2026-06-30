import crypto from "crypto";
import session from "express-session";
import {
  SqliteSessionStore,
  createUser,
  getUserById,
  mergeGuestIntoUser,
  publicProfile,
  updateUserProfile,
  upsertOAuthUser,
} from "./db.js";

const SESSION_SECRET =
  process.env.SESSION_SECRET || "corgi-cafe-dev-secret-change-in-production";

const BASE_URL = process.env.BASE_URL || "http://localhost:3001";
const GOOGLE_CLIENT_ID = process.env.GOOGLE_CLIENT_ID || "";
const GOOGLE_CLIENT_SECRET = process.env.GOOGLE_CLIENT_SECRET || "";
const TWITTER_CLIENT_ID = process.env.TWITTER_CLIENT_ID || "";
const TWITTER_CLIENT_SECRET = process.env.TWITTER_CLIENT_SECRET || "";

const oauthStates = new Map();

function isValidUrl(url) {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function getAuthConfig() {
  return {
    google: Boolean(GOOGLE_CLIENT_ID && GOOGLE_CLIENT_SECRET),
    twitter: Boolean(TWITTER_CLIENT_ID && TWITTER_CLIENT_SECRET),
  };
}

const isSecureCookie =
  process.env.COOKIE_SECURE === "true" ||
  (process.env.NODE_ENV === "production" && BASE_URL.startsWith("https"));

export const sessionMiddleware = session({
  name: "corgi.sid",
  secret: SESSION_SECRET,
  resave: false,
  saveUninitialized: false,
  store: new SqliteSessionStore(),
  cookie: {
    maxAge: 1000 * 60 * 60 * 24 * 30,
    httpOnly: true,
    sameSite: "lax",
    secure: isSecureCookie,
  },
});

export function requireUser(req, res, next) {
  if (!req.session?.userId) {
    return res.status(401).json({ error: "Not authenticated" });
  }
  next();
}

export function attachUser(req, _res, next) {
  if (req.session?.userId) {
    req.user = getUserById(req.session.userId);
  }
  next();
}

function oauthGuestId(req) {
  const id = req.session?.userId;
  if (!id) return null;
  const user = getUserById(id);
  return user?.provider === "anonymous" ? id : null;
}

function finishOAuthLogin(req, res, user, guestUserId) {
  if (guestUserId && guestUserId !== user.id) {
    user = mergeGuestIntoUser(guestUserId, user.id);
  }
  req.session.userId = user.id;
  req.session.save(() => res.redirect("/#host?onboarded=1"));
}

export function registerAuthRoutes(app) {
  app.get("/api/auth/config", (_req, res) => {
    res.json(getAuthConfig());
  });

  app.get("/api/auth/me", attachUser, (req, res) => {
    if (!req.user) {
      return res.json({ user: null });
    }
    res.json({ user: publicProfile(req.user) });
  });

  app.post("/api/auth/anonymous", (req, res) => {
    const displayName = req.body?.displayName?.trim().slice(0, 32);
    if (!displayName || displayName.length < 2) {
      return res.status(400).json({ error: "Display name must be at least 2 characters" });
    }

    const user = createUser({
      provider: "anonymous",
      providerId: crypto.randomUUID(),
      displayName,
    });

    req.session.userId = user.id;
    req.session.save((err) => {
      if (err) return res.status(500).json({ error: "Could not create session" });
      res.json({ user: publicProfile(user) });
    });
  });

  app.post("/api/auth/logout", (req, res) => {
    req.session.destroy(() => {
      res.clearCookie("corgi.sid");
      res.json({ ok: true });
    });
  });

  app.put("/api/profile", requireUser, (req, res) => {
    const { displayName, avatarUrl, bio, links } = req.body ?? {};

    if (displayName !== undefined) {
      const trimmed = displayName.trim().slice(0, 32);
      if (trimmed.length < 2) {
        return res.status(400).json({ error: "Display name must be at least 2 characters" });
      }
    }

    if (avatarUrl !== undefined && avatarUrl !== null && avatarUrl !== "") {
      if (!isValidUrl(avatarUrl)) {
        return res.status(400).json({ error: "Avatar must be a valid http(s) URL" });
      }
    }

    if (Array.isArray(links)) {
      for (const link of links) {
        if (!link.label?.trim() || !isValidUrl(link.url?.trim())) {
          return res.status(400).json({ error: "Each link needs a label and valid URL" });
        }
      }
    }

    const updated = updateUserProfile(req.session.userId, {
      displayName: displayName?.trim().slice(0, 32),
      avatarUrl: avatarUrl === "" ? null : avatarUrl,
      bio: bio?.trim().slice(0, 280),
      links,
    });

    res.json({ user: publicProfile(updated) });
  });

  app.get("/api/profile/:userId", (req, res) => {
    const user = getUserById(req.params.userId);
    if (!user) return res.status(404).json({ error: "User not found" });
    res.json({ user: publicProfile(user) });
  });

  app.get("/api/auth/google", (_req, res) => {
    if (!GOOGLE_CLIENT_ID) {
      return res.status(503).json({ error: "Google login is not configured" });
    }
    const state = crypto.randomBytes(16).toString("hex");
    const guestUserId = oauthGuestId(_req);
    oauthStates.set(state, { provider: "google", guestUserId, expires: Date.now() + 600000 });

    const params = new URLSearchParams({
      client_id: GOOGLE_CLIENT_ID,
      redirect_uri: `${BASE_URL}/api/auth/google/callback`,
      response_type: "code",
      scope: "openid email profile",
      state,
      access_type: "offline",
      prompt: "consent",
    });

    res.redirect(`https://accounts.google.com/o/oauth2/v2/auth?${params}`);
  });

  app.get("/api/auth/google/callback", async (req, res) => {
    try {
      const { code, state } = req.query;
      const stored = oauthStates.get(state);
      oauthStates.delete(state);
      if (!code || !state || !stored) {
        return res.redirect("/?auth_error=invalid_state");
      }

      const tokenRes = await fetch("https://oauth2.googleapis.com/token", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({
          code,
          client_id: GOOGLE_CLIENT_ID,
          client_secret: GOOGLE_CLIENT_SECRET,
          redirect_uri: `${BASE_URL}/api/auth/google/callback`,
          grant_type: "authorization_code",
        }),
      });

      const tokens = await tokenRes.json();
      if (!tokens.access_token) {
        return res.redirect("/?auth_error=google_token");
      }

      const profileRes = await fetch("https://www.googleapis.com/oauth2/v2/userinfo", {
        headers: { Authorization: `Bearer ${tokens.access_token}` },
      });
      const profile = await profileRes.json();

      const user = upsertOAuthUser({
        provider: "google",
        providerId: profile.id,
        displayName: profile.name || profile.email,
        avatarUrl: profile.picture,
      });

      finishOAuthLogin(req, res, user, stored.guestUserId);
    } catch {
      res.redirect("/?auth_error=google_failed");
    }
  });

  app.get("/api/auth/twitter", (_req, res) => {
    if (!TWITTER_CLIENT_ID) {
      return res.status(503).json({ error: "Twitter login is not configured" });
    }

    const state = crypto.randomBytes(16).toString("hex");
    const guestUserId = oauthGuestId(_req);
    const codeVerifier = crypto.randomBytes(32).toString("base64url");
    const codeChallenge = crypto
      .createHash("sha256")
      .update(codeVerifier)
      .digest("base64url");

    oauthStates.set(state, {
      provider: "twitter",
      codeVerifier,
      guestUserId,
      expires: Date.now() + 600000,
    });

    const params = new URLSearchParams({
      response_type: "code",
      client_id: TWITTER_CLIENT_ID,
      redirect_uri: `${BASE_URL}/api/auth/twitter/callback`,
      scope: "users.read tweet.read offline.access",
      state,
      code_challenge: codeChallenge,
      code_challenge_method: "S256",
    });

    res.redirect(`https://twitter.com/i/oauth2/authorize?${params}`);
  });

  app.get("/api/auth/twitter/callback", async (req, res) => {
    try {
      const { code, state } = req.query;
      const stored = oauthStates.get(state);
      if (!code || !stored || stored.provider !== "twitter") {
        return res.redirect("/?auth_error=invalid_state");
      }
      oauthStates.delete(state);

      const credentials = Buffer.from(
        `${TWITTER_CLIENT_ID}:${TWITTER_CLIENT_SECRET}`
      ).toString("base64");

      const tokenRes = await fetch("https://api.twitter.com/2/oauth2/token", {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
          Authorization: `Basic ${credentials}`,
        },
        body: new URLSearchParams({
          code,
          grant_type: "authorization_code",
          client_id: TWITTER_CLIENT_ID,
          redirect_uri: `${BASE_URL}/api/auth/twitter/callback`,
          code_verifier: stored.codeVerifier,
        }),
      });

      const tokens = await tokenRes.json();
      if (!tokens.access_token) {
        return res.redirect("/?auth_error=twitter_token");
      }

      const profileRes = await fetch(
        "https://api.twitter.com/2/users/me?user.fields=profile_image_url,description",
        { headers: { Authorization: `Bearer ${tokens.access_token}` } }
      );
      const { data: profile } = await profileRes.json();

      const user = upsertOAuthUser({
        provider: "twitter",
        providerId: profile.id,
        displayName: profile.name || profile.username,
        avatarUrl: profile.profile_image_url?.replace("_normal", "_400x400"),
        bio: profile.description,
      });

      finishOAuthLogin(req, res, user, stored.guestUserId);
    } catch {
      res.redirect("/?auth_error=twitter_failed");
    }
  });
}

export function profileFromUser(user) {
  return publicProfile(user);
}
