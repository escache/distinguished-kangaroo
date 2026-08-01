import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { io } = require("../client/node_modules/socket.io-client/build/cjs/index.js");

const BASE = process.env.BASE_URL || "http://localhost:3001";

async function guestLogin(name) {
  const res = await fetch(`${BASE}/api/auth/anonymous`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ displayName: name }),
  });
  if (!res.ok) throw new Error(`login failed: ${res.status} ${await res.text()}`);
  const setCookie = res.headers.get("set-cookie") ?? "";
  const cookie = setCookie.split(";")[0];
  const data = await res.json();
  return { user: data.user, cookie };
}

function connectSocket(cookie) {
  return io(BASE, {
    transports: ["websocket", "polling"],
    extraHeaders: cookie ? { Cookie: cookie } : undefined,
  });
}

function joinRoom(socket, roomId) {
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error("join timeout")), 10000);
    socket.emit("join", { roomId }, (response) => {
      clearTimeout(t);
      if (!response?.ok) reject(new Error(response?.error ?? "join failed"));
      else resolve(response);
    });
  });
}

function sendMessage(socket, text) {
  return new Promise((resolve, reject) => {
    socket.emit("message", text, (response) => {
      if (!response?.ok) reject(new Error(response?.error ?? "send failed"));
      else resolve(response);
    });
  });
}

function waitForMessage(socket, predicate, timeoutMs = 10000) {
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error("message wait timeout")), timeoutMs);
    const onMessage = (msg) => {
      if (predicate(msg)) {
        clearTimeout(t);
        socket.off("message", onMessage);
        resolve(msg);
      }
    };
    socket.on("message", onMessage);
  });
}

async function main() {
  const roomId = "host";
  const aliceAuth = await guestLogin(`Alice-${Date.now()}`);
  const bobAuth = await guestLogin(`Bob-${Date.now()}`);

  const alice = connectSocket(aliceAuth.cookie);
  const bob = connectSocket(bobAuth.cookie);

  await Promise.all([
    new Promise((r) => alice.once("connect", r)),
    new Promise((r) => bob.once("connect", r)),
  ]);

  const aliceJoin = await joinRoom(alice, roomId);
  console.log("Alice joined, history:", aliceJoin.messages.length, "messages");

  const marker = `hello-from-alice-${Date.now()}`;
  await sendMessage(alice, marker);

  const bobJoin = await joinRoom(bob, roomId);
  const bobChat = bobJoin.messages.filter((m) => m.type === "chat");
  console.log("Bob joined, history:", bobJoin.messages.length, "total,", bobChat.length, "chat");

  const aliceMsg = bobChat.find((m) => m.text === marker);
  if (!aliceMsg) {
    console.error("FAIL: Bob did not see Alice message in history");
    console.error("Last 3 chat:", bobChat.slice(-3).map((m) => m.text));
    process.exit(1);
  }
  console.log("OK: Bob sees Alice history:", aliceMsg.text);

  const bobText = `hello-from-bob-${Date.now()}`;
  const aliceWait = waitForMessage(alice, (m) => m.type === "chat" && m.text === bobText);
  await sendMessage(bob, bobText);
  const received = await aliceWait;
  console.log("OK: Alice received Bob realtime:", received.text);

  // Simulate disconnect/reconnect (the bug: client stopped re-joining after reconnect)
  const carolAuth = await guestLogin(`Carol-${Date.now()}`);
  const carol = connectSocket(carolAuth.cookie);
  await new Promise((r) => carol.once("connect", r));
  await joinRoom(carol, roomId);

  alice.disconnect();
  await new Promise((r) => setTimeout(r, 200));
  alice.connect();
  await new Promise((r) => alice.once("connect", r));
  await joinRoom(alice, roomId);

  const carolMarker = `from-carol-after-alice-reconnect-${Date.now()}`;
  const aliceWait2 = waitForMessage(alice, (m) => m.type === "chat" && m.text === carolMarker);
  await sendMessage(carol, carolMarker);
  const received2 = await aliceWait2;
  console.log("OK: Alice received after reconnect:", received2.text);

  alice.disconnect();
  bob.disconnect();
  carol.disconnect();
  console.log("All tests passed");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
