/**
 * NeverCast "404" page loader — deobfuscated & annotated.
 *
 * The original was a single minified, string-array-obfuscated <script> embedded
 * in a 404.html page. This is a faithful, readable reconstruction of its logic.
 *
 * High level: the page shows an animated "loading" overlay and then performs an
 * end-to-end-encrypted handshake with the server to fetch and render the *real*
 * page content (the visible 404 is a decoy / placeholder).
 *
 * Flow performed on load:
 *   1. wsFlow()    — open a WebSocket, do an ECDH handshake, fetch+decrypt a
 *                    payload. Its result is intentionally DISCARDED. It acts as
 *                    a gate: the chain only continues if the WS handshake
 *                    succeeds (an anti-automation / "are you a real browser"
 *                    probe).
 *   2. httpFlow()  — independently do the same ECDH handshake over HTTP
 *                    (POST /api/v1/session-init), fetch the encrypted payload
 *                    (GET /api/v1/session-payload-404), decrypt it, and that
 *                    plaintext (HTML) is what actually gets rendered.
 *   3. document.open()/write(plaintext)/close() — replace the page with it.
 *
 * Crypto:
 *   - ECDH on P-256 to agree on a shared secret with the server.
 *   - HKDF-SHA256 over the raw shared bits (empty salt, info string
 *     "nevercast:frontend-loader:v1") to derive a 256-bit AES-GCM key.
 *   - Payload is a binary blob: [magic "NCFE"][version=1][iv:16][tag:16][ciphertext].
 *     AES-GCM-256, 128-bit tag.
 */

// ---------------------------------------------------------------------------
// Binary payload format constants
// ---------------------------------------------------------------------------
const MAGIC = 0x4e434645;            // "NCFE" (NeverCast Frontend Encrypted)
const VERSION = 1;
const IV_LEN = 16;
const TAG_LEN = 16;
const HEADER_LEN = 4 /*magic*/ + 4 /*version*/ + IV_LEN + TAG_LEN; // = 40
const HKDF_INFO = new TextEncoder().encode("nevercast:frontend-loader:v1");

// ---------------------------------------------------------------------------
// UI helper: surface a fatal error in the loading overlay
// ---------------------------------------------------------------------------
function showError(message) {
  const overlay = document.getElementById("loader-overlay");
  const errEl = document.getElementById("err");
  if (overlay) overlay.classList.add("error");
  if (errEl) {
    errEl.textContent = message;
    errEl.style.display = "block";
  }
}

// ---------------------------------------------------------------------------
// base64 helpers (encode = standard base64; decode tolerates base64url too)
// ---------------------------------------------------------------------------
function bufToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

function base64ToBuf(b64) {
  const binary = atob(b64.replace(/-/g, "+").replace(/_/g, "/"));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

// ---------------------------------------------------------------------------
// HTTP handshake: generate an ECDH keypair, send our public key, get theirs
// ---------------------------------------------------------------------------
function generateClientKeys() {
  return crypto.subtle
    .generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"])
    .then((keyPair) =>
      crypto.subtle.exportKey("raw", keyPair.publicKey).then((rawPub) =>
        fetch("/api/v1/session-init", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ clientPublicKey: bufToBase64(rawPub) }),
        })
          .then((res) => {
            if (!res.ok) throw new Error("Handshake failed");
            return res.json();
          })
          .then((data) => {
            if (!data.serverPublicKey) throw new Error("No server public key");
            return {
              privateKey: keyPair.privateKey,
              serverPublicKeyB64: data.serverPublicKey,
            };
          })
      )
    );
}

// ---------------------------------------------------------------------------
// Derive the AES-GCM session key from the ECDH shared secret via HKDF
// ---------------------------------------------------------------------------
function deriveKeys(privateKey, serverPublicKeyB64) {
  const serverPubRaw = base64ToBuf(serverPublicKeyB64);
  return crypto.subtle
    .importKey("raw", serverPubRaw, { name: "ECDH", namedCurve: "P-256" }, false, [])
    .then((serverKey) =>
      crypto.subtle.deriveBits({ name: "ECDH", public: serverKey }, privateKey, 256)
    )
    .then((sharedBits) => {
      return crypto.subtle
        .importKey("raw", sharedBits, "HKDF", false, ["deriveKey"])
        .then((hkdfKey) =>
          crypto.subtle
            .deriveKey(
              {
                name: "HKDF",
                salt: new ArrayBuffer(0),
                info: HKDF_INFO,
                hash: "SHA-256",
              },
              hkdfKey,
              { name: "AES-GCM", length: 256 },
              false,
              ["decrypt"]
            )
            .then((aesKey) => ({ aesKey, sharedBuf: sharedBits }))
        );
    });
}

// ---------------------------------------------------------------------------
// Fetch the encrypted 404 payload over HTTP
// ---------------------------------------------------------------------------
function fetchPayload404() {
  return fetch("/api/v1/session-payload-404", { credentials: "same-origin" }).then(
    (res) => {
      if (!res.ok) throw new Error("No payload");
      return res.arrayBuffer();
    }
  );
}

// ---------------------------------------------------------------------------
// Parse the binary [NCFE][ver][iv][tag][ciphertext] envelope
// ---------------------------------------------------------------------------
function parsePayload(buffer) {
  const dv = new DataView(buffer);
  if (buffer.byteLength < HEADER_LEN) throw new Error("Payload too short");
  if (dv.getUint32(0, false) !== MAGIC) throw new Error("Invalid payload format");
  if (dv.getUint32(4, false) !== VERSION) throw new Error("Unsupported payload version");
  return {
    iv: buffer.slice(8, 8 + IV_LEN),
    tag: buffer.slice(8 + IV_LEN, 8 + IV_LEN + TAG_LEN),
    ciphertext: buffer.slice(HEADER_LEN),
  };
}

// ---------------------------------------------------------------------------
// AES-GCM decrypt. WebCrypto expects ciphertext||tag concatenated.
// ---------------------------------------------------------------------------
function decrypt(aesKey, iv, tag, ciphertext) {
  const combined = new Uint8Array(ciphertext.byteLength + tag.byteLength);
  combined.set(new Uint8Array(ciphertext), 0);
  combined.set(new Uint8Array(tag), ciphertext.byteLength);
  return crypto.subtle
    .decrypt({ name: "AES-GCM", iv: iv, tagLength: 128 }, aesKey, combined)
    .then((plain) => new TextDecoder().decode(plain));
}

// ---------------------------------------------------------------------------
// Build the WebSocket URL for the current origin
// ---------------------------------------------------------------------------
function wsUrl() {
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  return scheme + "//" + location.host;
}

// ---------------------------------------------------------------------------
// WebSocket flow: ECDH handshake + encrypted payload over a socket.
// 8s timeout. Zeroes the shared-secret buffer when finished. The resolved
// plaintext is ultimately discarded by the caller (this is a gate).
// ---------------------------------------------------------------------------
function wsFlow() {
  return new Promise((resolve, reject) => {
    let socket;
    let settled = false;
    let timeoutId;
    let state = "connecting";
    let clientKeyPair;
    let aesKey;
    let sharedBuf;

    function finish(err, value) {
      if (settled) return;
      settled = true;
      clearTimeout(timeoutId);
      try {
        if (socket && socket.readyState < 2 /* CLOSING */) socket.close();
      } catch (e) {}
      if (err) {
        reject(err);
      } else {
        if (sharedBuf && sharedBuf.byteLength) new Uint8Array(sharedBuf).fill(0);
        resolve(value);
      }
    }

    try {
      socket = new WebSocket(wsUrl());
    } catch (e) {
      reject(e);
      return;
    }

    timeoutId = setTimeout(() => finish(new Error("WS timeout")), 8000);

    socket.onopen = function () {
      state = "handshake";
      crypto.subtle
        .generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"])
        .then((kp) => {
          clientKeyPair = kp;
          return crypto.subtle.exportKey("raw", kp.publicKey);
        })
        .then((rawPub) => {
          socket.send(
            JSON.stringify({
              type: "nc:session-init",
              clientPublicKey: bufToBase64(rawPub),
            })
          );
        })
        .catch((e) => finish(e));
    };

    socket.onmessage = function (event) {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch (e) {
        finish(new Error("Bad WS response"));
        return;
      }
      if (msg.error) {
        finish(new Error(msg.error));
        return;
      }

      if (state === "handshake" && msg.type === "session-init") {
        if (!msg.serverPublicKey) {
          finish(new Error("No server public key"));
          return;
        }
        state = "payload";
        deriveKeys(clientKeyPair.privateKey, msg.serverPublicKey)
          .then((derived) => {
            aesKey = derived.aesKey;
            sharedBuf = derived.sharedBuf;
            socket.send(JSON.stringify({ type: "nc:session-payload-404" }));
          })
          .catch((e) => finish(e));
        return;
      }

      if (state === "payload" && msg.type === "session-payload-404") {
        if (!msg.payload) {
          finish(new Error("No payload"));
          return;
        }
        try {
          const buf = base64ToBuf(msg.payload);
          const parsed = parsePayload(buf);
          decrypt(aesKey, parsed.iv, parsed.tag, parsed.ciphertext)
            .then((plaintext) => finish(null, plaintext))
            .catch((e) => finish(e));
        } catch (e) {
          finish(e);
        }
        return;
      }
    };

    socket.onerror = function () {
      finish(new Error("WS error"));
    };

    socket.onclose = function () {
      if (!settled) finish(new Error("WS closed"));
    };
  });
}

// ---------------------------------------------------------------------------
// HTTP flow: full handshake -> fetch -> parse -> decrypt -> plaintext HTML
// ---------------------------------------------------------------------------
function httpFlow() {
  return generateClientKeys().then((keys) =>
    deriveKeys(keys.privateKey, keys.serverPublicKeyB64).then((derived) =>
      fetchPayload404().then((rawPayload) => {
        const parsed = parsePayload(rawPayload);
        return decrypt(
          derived.aesKey,
          parsed.iv,
          parsed.tag,
          parsed.ciphertext
        ).then((plaintext) => {
          if (derived.sharedBuf && derived.sharedBuf.byteLength) {
            new Uint8Array(derived.sharedBuf).fill(0);
          }
          return plaintext;
        });
      })
    )
  );
}

// ---------------------------------------------------------------------------
// Entry point: gate on the WS handshake, then render the HTTP payload.
// ---------------------------------------------------------------------------
wsFlow()
  .then(() => httpFlow())
  .then((plaintext) => {
    document.open();
    document.write(plaintext);
    document.close();
  })
  .catch((err) => {
    let message = err.message || "Load failed";
    if (message.indexOf("Failed to load page") !== -1 || err.name === "OperationError") {
      message = "Unable to load. Please try again.";
    }
    showError(message);
  });
