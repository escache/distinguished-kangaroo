# NeverCast "404" loader — analysis

This documents the obfuscated inline `<script>` that shipped in the NeverCast
`404.html` page. The page renders an animated "loading" overlay and then
replaces itself with content fetched over an encrypted channel. A clean,
annotated reconstruction lives in
[`nevercast-404-loader.deobfuscated.js`](./nevercast-404-loader.deobfuscated.js).

## What the obfuscation was

Standard `javascript-obfuscator`-style protection:

- All string literals were hoisted into one array and referenced by index via a
  decoder (`_0x_0x2e76`).
- A self-invoking "self-defending" routine rotated that array with
  `push(shift())` until an arithmetic checksum matched `0x4bf24`, so a naive
  static index lookup gives the wrong strings — you must run the rotation first.
- Indices were further hidden behind per-function wrapper functions and numeric
  offset objects.

There was no meaningful anti-tamper beyond this; once the array is rotated the
logic is plain.

## What it actually does

On load it runs two flows and only the second one's output is rendered:

1. **WebSocket gate (`wsFlow`)** — opens a `ws(s)://<host>` socket, does an
   ECDH handshake, fetches and decrypts a payload, then **discards the result**.
   It exists to require a "real browser" round-trip (an anti-automation gate)
   and is subject to an 8s timeout.
2. **HTTP flow (`httpFlow`)** — the real loader. It performs the handshake over
   HTTP, fetches the encrypted blob, decrypts it, and the resulting HTML string
   is written into the document via `document.open()/write()/close()`.

If either flow rejects, a friendly error is shown in the overlay. Errors whose
message contains `"Failed to load page"` or whose `name` is `OperationError`
(i.e. an AES-GCM auth-tag failure) are collapsed into the generic
`"Unable to load. Please try again."`.

## Wire protocol

### HTTP

- `POST /api/v1/session-init`
  - request: `{ "clientPublicKey": "<base64 raw P-256 public key>" }`
  - response: `{ "serverPublicKey": "<base64 raw P-256 public key>" }`
  - sent with `credentials: same-origin` and `Content-Type: application/json`
- `GET /api/v1/session-payload-404`
  - response body: the binary encrypted envelope (see below), `same-origin`.

### WebSocket (same origin)

JSON text messages:

- client → server: `{ "type": "nc:session-init", "clientPublicKey": "<b64>" }`
- server → client: `{ "type": "session-init", "serverPublicKey": "<b64>" }`
- client → server: `{ "type": "nc:session-payload-404" }`
- server → client: `{ "type": "session-payload-404", "payload": "<b64 envelope>" }`
- any message may carry `{ "error": "<text>" }` to abort.

## Cryptography

- **Key agreement:** ECDH on **P-256**. Client generates an ephemeral keypair,
  exchanges raw public keys with the server, and derives 256 shared bits.
- **Key derivation:** **HKDF-SHA256** over the raw shared bits with an **empty
  salt** and `info = "nevercast:frontend-loader:v1"`, producing a 256-bit
  **AES-GCM** key used only for `decrypt`.
- **Payload cipher:** **AES-256-GCM** with a 128-bit auth tag.
- The shared-secret buffer is zeroed (`fill(0)`) after key derivation.

## Binary envelope format

Big-endian header followed by the GCM inputs:

| offset | size | field                                   |
| -----: | ---: | --------------------------------------- |
|      0 |    4 | magic `0x4E434645` (`"NCFE"`)           |
|      4 |    4 | version `1`                             |
|      8 |   16 | AES-GCM IV                              |
|     24 |   16 | AES-GCM auth tag                        |
|     40 |    … | ciphertext                              |

Note WebCrypto wants `ciphertext || tag`, so the loader concatenates the
ciphertext and the (separately stored) tag before calling `crypto.subtle.decrypt`.

## How to reproduce a server (sketch)

To serve this page you need an endpoint set that, per session:

1. Generates an ephemeral P-256 keypair, returns the raw public key (base64) and
   completes ECDH against the client public key.
2. Runs HKDF-SHA256 (empty salt, the exact info string above) to get the AES key.
3. Encrypts the real 404 HTML with AES-256-GCM and frames it in the `NCFE`
   envelope.
4. Mirrors the same handshake over WebSocket so the gate passes.
