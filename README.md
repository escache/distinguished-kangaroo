# Corgi Cafe Chat

Real-time chat rooms for [The Corgi Cafe](https://thecorgi.cafe) — San Francisco's 24/7 cafe for builders.

Connect with fellow event hosts and cafe customers in live chat, with full user profiles and optional OAuth sign-in.

## Rooms

| URL hash | Room | Purpose |
|----------|------|---------|
| `#host` (default) | **Host Lounge** | For people hosting events at Corgi Cafe |
| `#cafe` | **Cafe Floor** | General chat for builders and customers |
| `#builders` | **Builder Desk** | Ship, debug, and collab with fellow builders |

## Features

### Chat
- Real-time messaging via WebSockets (Socket.io)
- **Persistent message history** — survives server restarts (SQLite)
- Typing indicators and join/leave notifications
- Rate limiting (30 messages/minute per user)

### Profiles & onboarding
- **Guest mode** — join anonymously with a display name
- **Registered accounts** — sign in with Google or X (Twitter)
- **Guest → registered merge** — signing in preserves groups, check-ins, and RSVPs
- **Profile settings** — display name, photo URL, bio, and up to 8 external links
- **Online presence** — see who's online, split into Members and Guests
- Click any online user to view their profile card with links

### Groups
- **Create groups** (registered users) — creator becomes admin
- **Public or private** — public groups are discoverable; private groups use **invite codes**
- **Group tags** — admins allow or remove tags on member profiles
- **Click any tag** — see who's in the group (private groups hide members from non-members)
- Tags appear on profiles, in chat, and in the online sidebar

### Cafe check-in & events
- **Check in** to Corgi Cafe (9 Claude Ln, San Francisco) with an optional status message
- **Auto check-out** after 12 hours
- Check-in prompts you to join the **Cafe Floor** chat
- See **who's here now** at the cafe
- **Events & meetups** — create and browse upcoming events with start/end times
- RSVP to events; check-in status shows on profiles and online sidebar

## Quick start

```bash
cp .env.example .env
npm install
npm run dev        # API on :3001, UI on :5173
```

Open [http://localhost:5173/#host](http://localhost:5173/#host).

## OAuth setup

OAuth needs API credentials from Google and/or X. Without them, guest mode still works.

### 1. Copy environment file

```bash
cp .env.example .env
```

### 2. Set credentials in `.env`

| Variable | Where to get it |
|----------|-----------------|
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | [Google Cloud Console](https://console.cloud.google.com/apis/credentials) → OAuth 2.0 Client ID (Web) |
| `TWITTER_CLIENT_ID` / `TWITTER_CLIENT_SECRET` | [X Developer Portal](https://developer.x.com/en/portal/dashboard) → your app → OAuth 2.0 |

### 3. Register callback URLs

With `BASE_URL=auto`, the server uses your current public URL automatically. Visit the chat login screen and click **"Setting up Google / X login?"** to copy the exact callback URLs.

Register these in each provider console:

| Provider | Callback URL |
|----------|--------------|
| Google | `{BASE_URL}/api/auth/google/callback` |
| X / Twitter | `{BASE_URL}/api/auth/twitter/callback` |

For local development, also add `http://localhost:3001/api/auth/google/callback` (and the Twitter equivalent).

### 4. Restart the server

```bash
npm start
```

Check `GET /api/auth/config` — it should return `{ "google": true, "twitter": true }` when both are configured.

**Note:** Ephemeral `trycloudflare.com` URLs change on every tunnel restart. You must update callback URLs in Google/X each time, or deploy to a stable domain (e.g. `chat.thecorgi.cafe`).

## Production

```bash
npm run build
npm start
```

Set `BASE_URL` to your public HTTPS URL (e.g. `https://chat.thecorgi.cafe`). Cookies are marked secure automatically when `BASE_URL` uses HTTPS.

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `3001` | Server port |
| `BASE_URL` | `auto` | Public URL for OAuth callbacks (`auto` = detect from request) |
| `TRUST_PROXY` | `true` | Trust `X-Forwarded-*` headers from tunnels/reverse proxies |
| `SESSION_SECRET` | — | Session signing secret (required in production) |
| `DATABASE_PATH` | `./data/corgi-chat.db` | SQLite database path |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | — | Google OAuth |
| `TWITTER_CLIENT_ID` / `TWITTER_CLIENT_SECRET` | — | X / Twitter OAuth 2.0 |
| `COOKIE_SECURE` | auto | Set `true` to force secure cookies |

## Tech stack

- **Server:** Node.js, Express, Socket.io, SQLite (better-sqlite3), express-session
- **Client:** React 19, TypeScript, Vite

## Deployment

Deploy to any Node.js host. Persist the `data/` directory for user profiles and sessions.

For embedding on thecorgi.cafe, link or iframe your deployed chat at `your-url/#host`.
