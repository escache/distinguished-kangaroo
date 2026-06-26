# Corgi Cafe Chat

Real-time chat rooms for [The Corgi Cafe](https://thecorgi.cafe) — San Francisco's 24/7 cafe for builders.

Connect with fellow event hosts and cafe customers in live chat.

## Rooms

| URL hash | Room | Purpose |
|----------|------|---------|
| `#host` (default) | **Host Lounge** | For people hosting events at Corgi Cafe |
| `#cafe` | **Cafe Floor** | General chat for builders and customers |

## Features

- Real-time messaging via WebSockets (Socket.io)
- Online presence — see who's in the room
- Typing indicators
- Join/leave system messages
- Display name persistence (saved in browser)
- Mobile-friendly responsive design
- Corgi Cafe branding (warm cafe palette, 24/7 builder vibe)

## Quick start

```bash
# Install dependencies
npm install

# Run dev server (API on :3001, UI on :5173)
npm run dev
```

Open [http://localhost:5173/#host](http://localhost:5173/#host) to join the Host Lounge.

## Production

```bash
npm run build
npm start
```

Serves the built React app and WebSocket API from a single process on port 3001 (or `PORT` env var).

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `3001` | Server port |
| `NODE_ENV` | — | Set to `production` to serve static client |
| `VITE_SOCKET_URL` | — | Client socket URL (defaults to same origin in prod) |

## Tech stack

- **Server:** Node.js, Express, Socket.io
- **Client:** React 19, TypeScript, Vite

## Deployment

Deploy to any Node.js host (Railway, Render, Fly.io, etc.). Set `NODE_ENV=production` and expose the `PORT`.

For embedding on thecorgi.cafe, you can iframe the deployed chat or link directly to `your-chat-url/#host`.
