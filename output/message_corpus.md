# Message corpus

Every human-readable message found by any scan in `output/` — OP_RETURN payloads,
scriptSig/witness ASCII runs, coinbase tags — deduped by payload, with the
key-material verdict for each. Regenerate: `python3 scripts/build_message_corpus.py`.

- Distinct messages: **30**
- Source artifacts: **12**

## 1. All messages

| Message | Puzzle | Address / txid | Payload hex | Found in |
|---|---|---|---|---|
| <<< Good luck to everybody reading this >>> |  | `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` | `3c3c3c20476f6f64206c75636b20746f206576657279626f…` | continue_traces.json, puzzle160_message_scan.json, trace_sender_cluste… |
| Aranyn is backed by the wallet with private key used as manual nonce in this DER signature… |  | `` | `4172616e796e206973206261636b65642062792074686520…` | block1_classify_report.json, chain_relationship_map.json, segwit_arany… |
| Public key as private key trace [X] | 110 | `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` | `5075626c6963206b65792061732070726976617465206b65…` | continue_traces.json, puzzle160_message_scan.json, trace_sender_cluste… |
| This is public key as private key trace [X] |  | `12ye1wB3y86BGxcUStaQPu82BwvvnRuhuN` | `54686973206973207075626c6963206b6579206173207072…` | continue_traces.json, trace_sender_cluster.json, trace_sender_extra_da… |
| Use btckeygen.com for key visualization! |  | `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` | `557365206274636b657967656e2e636f6d20666f72206b65…` | continue_traces.json, puzzle160_message_scan.json, trace_sender_extra_… |
| Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA |  | `55571ca5e1f86c11a5ec5837aa1edf4262042b4b18379373585047ce8f8938cf` | `506c6561736520646f6e61746520616e7920425443204020…` | btcorg_scan.json, puzzle160_message_scan.json |
|  WWW.BTCKEY.CO  Buy your empty private key |  | `05f3c95c6b2925a60c178f40f19e6e5bb2987183b74b83c8db74b6d0d90ad2ec` | `205757572e4254434b45592e434f202042757920796f7572…` | sender_extra_data_scan.json |
| #FreeSamourai |  | `c0d4ea377133549103ece0b26f4e4091521e9b909c53f1367a154400dfbe12dc` | `234672656553616d6f75726169` | puzzle160_message_scan.json |
| 1 an, #71. Tu es un maitre. Mes 2 enfants m'attendent. Bonne chance a tous! |  | `644e73476fe7ebfe3ac95dfb7a50180943997558ec952a9849c4acfbee6def41` | `3120616e2c202337312e20547520657320756e206d616974…` | puzzle160_message_scan.json |
| 1c8106c302ff03db03ff03ff03e7fe7efe18c600c600c600c630c679ce79ce in btckeygen.com |  | `41c6877b36f4dc373bc5cb439e90453bbd68a3ac6dfb5fe4d1e9a6eff304363d` | `316338313036633330326666303364623033666630336666…` | continue_traces.json |
| 2018.8.30 2018.6.16 |  | `d15ce80d314f02bb60f88a163789771ab6e9598e5baf6dbe6f349d0a31b826a1` | `323031382e382e333020323031382e362e3136` | sender_extra_data_scan.json |
| 8001c0017001c001c007c00fe01fe03fc07f807f00fe0194031406140c3e0 use btckeygen.com |  | `b370741c829469525ec7a2a598c8e63628285405e7c9a7c43946e45e0cd75704` | `383030316330303137303031633030316330303763303066…` | continue_traces.json |
| 918c9999cd336006278c8fc8dfe317a73ff0bff41b66dce38fc8278c6026cab3 btckeygen.com |  | `679b60a71e4af6acc103704f9cc779757197457eb91970c23d358f8cdd516783` | `393138633939393963643333363030363237386338666338…` | continue_traces.json |
| BEP20 LGBTCoin https://lgbtcoin.live 0xe5dafe71592e743e9357ff437e952404c30077dd |  | `5ba85ff53e1c4816d96490d9b4ff06cd8b07751298a846e7579131c5973d348b` | `4245503230204c474254436f696e2068747470733a2f2f6c…` | puzzle160_message_scan.json |
| BitcoinCatcher |  | `7e7103a6b2e720ed69353ca9bef3fdbfbb3218bb8c062e04ac2c356e1c99e260` | `426974636f696e43617463686572` | puzzle160_message_scan.json |
| COURT-ORDERED LEGAL NOTICE: https://www.ilawconotices.com/153119-2026 |  | `dfa327e160b0e68390065158a4fb86c91f7219c8a47bd2c5a2b16f4bf2cec1b6` | `434f5552542d4f524445524544204c4547414c204e4f5449…` | sender_extra_data_scan.json |
| I'M ABOUT TO GET YOU! |  | `dc895ad8b1eb570560326bd0f9c8504304cf03f51c0ce2a753fc4cf29108d24b` | `49274d2041424f555420544f2047455420594f5521` | puzzle160_message_scan.json |
| NOTICE TO OWNER - See https://salomonbros.com/owner-notice |  | `0567d30eea5a902c0a1bb980566d9b470f02468bcf08dd3eda10c263a52c91b6` | `4e4f5449434520544f204f574e4552202d20536565206874…` | sender_extra_data_scan.json |
| Ojoutan juu den wo yoro shiku. |  | `90091cb5a2c650790b80b2a8ecd1a6ad9f92fc230a90345ddb58d16477080f2e` | `4f6a6f7574616e206a75752064656e20776f20796f726f20…` | sender_extra_data_scan.json |
| The Times 03/Jan/2009 Chancellor on brink of second bailout for banks |  | `4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b` | `5468652054696d65732030332f4a616e2f32303039204368…` | blocks_full_data_scan.json |
| This is [ananas] pattern - use btckeygen.com with privkey from next msg |  | `eaaa789f5ecf003c762892d25cc417a9781355a8f2d4fee9c62287d995263c29` | `54686973206973205b616e616e61735d207061747465726e…` | continue_traces.json |
| This is [bird] use btckeygen.com to visualize private key from input tx msg |  | `66156be4f76c3abc2bb1f95a00e870db17824eec618949e69b094f381ca4dc40` | `54686973206973205b626972645d20757365206274636b65…` | continue_traces.json |
| This is [bulding crane] pattern - use btckeygen.com with privkey in next tx msg |  | `62f39962f1fd4ee827da3182e1fa72752200d98ce704713d03d8247576666988` | `54686973206973205b62756c64696e67206372616e655d20…` | continue_traces.json |
| This is [eating cat] use btckeygen.com to visualize private key from txIN msg |  | `1e12998664faa615f4fb1447e1cf97b12830c939f4edbe77dbb33421b39a8f56` | `54686973206973205b656174696e67206361745d20757365…` | continue_traces.json |
| What is the nonce value of this message representing? |  | `` | `5768617420697320746865206e6f6e63652076616c756520…` | puzzle_reflection_scan.json |
| [~Happy Halloween 2019~] Use words: https://www.youtube.com/watch?v=V2IMCCDSzX4 |  | `ab571acb61ec96a4759da551ae37a1fe5accbd353dfca3e1a57cb254e5e0e790` | `5b7e48617070792048616c6c6f7765656e20323031397e5d…` | puzzle160_message_scan.json |
| just need 1 ! |  | `6aa21285b68b42210e97b44009429261245af4fb6054e7ffe6857d5951153699` | `6a757374206e65656420312021` | puzzle160_message_scan.json |
| privkey is [001000300c500c907f287f447efe14000866147e147e087e147e1c7e1466fc66] |  | `c14d616d12df6d369cfb94db49cfd990d1ae9c2130dafaf7f9f0fd3c2988d1ab` | `707269766b6579206973205b303031303030333030633530…` | continue_traces.json |
| use btckeygen.com - first visual bitcoin visual generator, since 2019 |  | `e29e1a2200867cbd886a42c8222f0dee1a53b83aa577df5e477d11e3fa9e90cc` | `757365206274636b657967656e2e636f6d202d2066697273…` | puzzle160_message_scan.json |
| ♥Merry Christmas from Colombia♥ |  | `1a276731739613267fc46ce792535873049601dd1339f54d69ce537fbb6cf279` | `e299a54d65727279204368726973746d61732066726f6d20…` | puzzle160_message_scan.json |

## 2. Messages by source artifact

- `output/puzzle160_message_scan.json` — 13 message(s)
- `output/continue_traces.json` — 12 message(s)
- `output/sender_extra_data_scan.json` — 5 message(s)
- `output/trace_sender_extra_data_scan.json` — 4 message(s)
- `output/trace_sender_cluster.json` — 3 message(s)
- `output/chain_relationship_map.json` — 1 message(s)
- `output/block1_classify_report.json` — 1 message(s)
- `output/segwit_aranyn_r_scan.json` — 1 message(s)
- `output/testnet_aranyn_scan.json` — 1 message(s)
- `output/blocks_full_data_scan.json` — 1 message(s)
- `output/btcorg_scan.json` — 1 message(s)
- `output/puzzle_reflection_scan.json` — 1 message(s)

## 3. Private keys quoted inside messages

Some senders published pixel-art private keys in the message text itself. These are real
spendable keys — but for their own dust addresses, not for any puzzle address.

| Private key | Form | Address | On-chain |
|---|---|---|---|
| `8001c0017001c001c007c00fe01fe03fc07f807f00fe0194031406140c3e0` | compressed | `1GbU7mQ6HXnRkVsRbNfG9fYNwtATZYsaTS` | txs=5 received=14799 sats balance=0 sats |
| `8001c0017001c001c007c00fe01fe03fc07f807f00fe0194031406140c3e0` | uncompressed | `1DdEkbn4b74E94krJdAc94ZuPLcJB8gsTA` | txs=0 received=0 sats balance=0 sats |
| `1c8106c302ff03db03ff03ff03e7fe7efe18c600c600c600c630c679ce79ce` | compressed | `1HL7bAs1oto8DyZE1eCVtgPQN5xoF6tPMt` | txs=5 received=15999 sats balance=0 sats |
| `1c8106c302ff03db03ff03ff03e7fe7efe18c600c600c600c630c679ce79ce` | uncompressed | `1482QnoZsc1YL2REhXKKzkzPDKpu2tWjj5` | txs=0 received=0 sats balance=0 sats |
| `918c9999cd336006278c8fc8dfe317a73ff0bff41b66dce38fc8278c6026cab3` | compressed | `13qYkvUmycjSYTVXjdSd7bx2XTQu8cctA1` | txs=3 received=12600 sats balance=0 sats |
| `918c9999cd336006278c8fc8dfe317a73ff0bff41b66dce38fc8278c6026cab3` | uncompressed | `14Ma5CkEaXUArqDDr3EEFaLLpQSsTzsDGx` | txs=0 received=0 sats balance=0 sats |
| `001000300c500c907f287f447efe14000866147e147e087e147e1c7e1466fc66` | compressed | `1P4ym7CD8aixdtMpSFTY7w5QhFJdG7Ceki` | txs=5 received=17025 sats balance=0 sats |
| `001000300c500c907f287f447efe14000866147e147e087e147e1c7e1466fc66` | uncompressed | `1Nz7DLz397KiRTbHhBpZ8pxAkY3bWReP9X` | txs=0 received=0 sats balance=0 sats |

## 4. OSINT signed messages

**Not collected.** `research/scans/search_signed_bitcoin_messages.py` has never been
run, so `output/signed_bitcoin_message_hits.{json,md}` does not exist. Collect with:

```
python3 research/scans/search_signed_bitcoin_messages.py --out-dir output
```

## 5. Key-material verdict

| Metric | Value |
|---|---:|
| Payload blobs tested | 30 |
| Derivations tried (raw / 32-byte windows / sha256 / dsha256) | 1734 |
| Puzzle addresses matched | 0 |

No message payload derives to any of the 160 puzzle addresses. The messages are commentary/spam, not key material.
