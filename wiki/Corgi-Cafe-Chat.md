# Corgi Cafe chat

A small real-time chat app for [thecorgi.cafe](https://thecorgi.cafe), living in
this monorepo alongside the crypto research for no reason other than history.
`MIGRATED.md` points at [escache/corgi-chat](https://github.com/escache/corgi-chat)
as its own home.

Express + Socket.io + `better-sqlite3` on the server, React 19 + Vite on the
client.

## Running it

```bash
cp .env.example .env
npm install            # postinstall also installs client dependencies
npm run dev            # API on :3001, UI on :5173
```

Open <http://localhost:5173/#host>. OAuth is optional — guest mode works with no
credentials at all.

| Script | Command |
| --- | --- |
| `dev` | `concurrently` the server and client |
| `dev:server` | `node --watch server/index.js` |
| `dev:client` | `npm run dev --prefix client` |
| `build` | `npm run build --prefix client` |
| `start` | `NODE_ENV=production node server/index.js` (serves `client/dist` with SPA fallback) |

Node 18+ required. In dev, Vite proxies `/api` and `/socket.io` to `:3001`.

## Rooms

Routing is by URL hash, defined in both `server/index.js` and
`client/src/types.ts`:

| Hash | Id | Name |
| --- | --- | --- |
| `#host` | `host` | Host Lounge (default) |
| `#cafe` | `cafe` | Cafe Floor |
| `#builders` | `builders` | Builder Desk |

## Server

| File | Role |
| --- | --- |
| `server/index.js` | Express and Socket.io entry point, room config, presence, chat events |
| `server/auth.js` | Sessions, Google and X OAuth, guest login, profile CRUD |
| `server/db.js` | SQLite schema, migrations, user/group/location/message persistence |
| `server/messages.js` | Room message load and save (500 stored per room) |
| `server/groups.js` | Group CRUD, membership, tags, invite codes |
| `server/cafe.js` | Locations, check-ins, events, RSVPs |
| `server/rateLimit.js` | In-memory sliding-window limiter |

Persistence is `better-sqlite3` in WAL mode at `data/corgi-chat.db`, with tables
`users`, `user_links`, `sessions`, `groups`, `group_members`, `locations`,
`checkins`, `events`, `event_rsvps`, `messages` and `oauth_states`. A seed
location (`Corgi Cafe`, 9 Claude Ln, San Francisco) is inserted on first run.

### Socket events

Client to server: `join` (`{roomId}` → callback with users, messages, room, me),
`message` (text), `typing` (boolean). Server to client: `message`, `presence`,
`typing`.

Limits: 1000 characters per message, 30 messages per minute per user.

### HTTP routes

Auth: `/api/auth/config`, `/api/auth/setup`, `/api/auth/me`,
`/api/auth/anonymous`, `/api/auth/logout`, `/api/profile` (PUT),
`/api/profile/:userId`, plus `/api/auth/{google,twitter}` and their callbacks.
Groups: `/api/groups`, `/api/groups/by-tag/:tag`, join/leave, members, tag
permissions, invites. Cafe: `/api/locations`, check-in/out, `/api/events` with
RSVP. Misc: `/api/health`, `/api/rooms/:roomId`, `/api/profile/refresh-presence`.

OAuth endpoints return 503 when the corresponding credentials are absent, so the
app degrades to guest-only rather than crashing.

## Client

React 19 + Vite 6 + TypeScript with `socket.io-client`.

| Path | Role |
| --- | --- |
| `src/App.tsx` | Chat UI, socket lifecycle, room routing |
| `src/hooks/useAuth.ts` | Session load, guest login, profile update |
| `src/api.ts` | REST client (`credentials: include`) |
| `src/types.ts` | Types, `ROOM_CONFIG`, hash routing |
| `src/components/OnboardingScreen.tsx` | Login, guest, OAuth buttons |
| `src/components/CafePanel.tsx`, `GroupsPanel.tsx`, `ProfileSettings.tsx` | Feature panels |
| `src/components/OnlineUsers.tsx`, `UserAvatar.tsx`, `UserProfileCard.tsx` | Presence and identity |
| `src/components/GroupTag.tsx`, `GroupMembersModal.tsx`, `GroupSettings.tsx` | Group tagging |

## Environment

From `.env.example`:

| Variable | Purpose |
| --- | --- |
| `PORT`, `NODE_ENV`, `BASE_URL`, `TRUST_PROXY` | Server basics; `BASE_URL=auto` infers from the request |
| `SESSION_SECRET`, `COOKIE_SECURE` | Session cookie (`corgi.sid`) |
| `DATABASE_PATH` | SQLite file, default `./data/corgi-chat.db` |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth |
| `TWITTER_CLIENT_ID` / `TWITTER_CLIENT_SECRET` | X OAuth 2.0 with PKCE |

The same file also documents `SLACK_WEBHOOK_URL` and `HEALTH_CHECK_URL`, which
belong to [AgentFlow](AgentFlow.md), not the chat app.

## Testing

```bash
node scripts/two-user-chat-test.mjs
```

Two guest users join `#builders` and exchange messages end to end. There is no
pytest coverage for this workstream — the Python suite does not touch `server/`
or `client/`.
