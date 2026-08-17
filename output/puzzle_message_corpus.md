# Puzzle message corpus

Every message addressed to a Bitcoin puzzle address that we have collected, plus the
key-material verdict for each. Regenerate: `python3 scripts/build_message_corpus.py`.

## 1. On-chain OP_RETURN messages

Source: `output/puzzle160_message_scan.json` (24 messages, 16 unique payloads, 160 addresses deep-scanned).

| Puzzle | Address | Text | Payload hex | txid |
|---:|---|---|---|---|
| 1 | `1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH` | _(non-text)_ | `00000000000000000000` | `e99c1e6bf13d614c5fc9a06045c145d27aa4ed83172fe1ceaea834811cf1a83a` |
| 1 | `1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH` | _(non-text)_ | `80b882aaa2680cf680e7293dcc584495c7f011acb597b01a257ce34be9aa797c…` | `1d7440e87a7fa6331b87852c5b2ad6036a5e4174d69783fc98d63333b5e05dcc` |
| 2 | `1CUNEBjYrCn2y1SdiUMohaKUi4wpP326Lb` | Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA | `506c6561736520646f6e61746520616e79204254432040203148454c50414b55…` | `55571ca5e1f86c11a5ec5837aa1edf4262042b4b18379373585047ce8f8938cf` |
| 6 | `1PitScNLyp2HCygzadCh7FveTnfmpPbfp8` | [~Happy Halloween 2019~] Use words: https://www.youtube.com/watch?v=V2IMCCDSzX4 | `5b7e48617070792048616c6c6f7765656e20323031397e5d2055736520776f72…` | `ab571acb61ec96a4759da551ae37a1fe5accbd353dfca3e1a57cb254e5e0e790` |
| 9 | `1CQFwcjw1dwhtkVWBttNLDtqL7ivBonGPV` | BitcoinCatcher | `426974636f696e43617463686572` | `7e7103a6b2e720ed69353ca9bef3fdbfbb3218bb8c062e04ac2c356e1c99e260` |
| 13 | `1Pie8JkxBT6MGPz9Nvi3fsPkr2D8q3GBc1` | #FreeSamourai | `234672656553616d6f75726169` | `c0d4ea377133549103ece0b26f4e4091521e9b909c53f1367a154400dfbe12dc` |
| 20 | `1HsMJxNiV7TLxmoF6uJNkydxPFDog4NQum` | #FreeSamourai | `234672656553616d6f75726169` | `1516d2809ff712cd13706c218ba45d1ef4b046782db6a28d7f21426caafbca44` |
| 50 | `1MEzite4ReNuWaL5Ds17ePKt2dCxWEofwk` | Use btckeygen.com for key visualization! | `557365206274636b657967656e2e636f6d20666f72206b65792076697375616c…` | `ed53ace1d284e1b9c5b2058fd296ee7d5be43efd6ce87d0a03adfe039c171e28` |
| 64 | `16jY7qLJnxb7CHZyqBP8qca9d51gAjyXQN` | BEP20 LGBTCoin https://lgbtcoin.live 0xe5dafe71592e743e9357ff437e952404c30077dd | `4245503230204c474254436f696e2068747470733a2f2f6c676274636f696e2e…` | `5ba85ff53e1c4816d96490d9b4ff06cd8b07751298a846e7579131c5973d348b` |
| 64 | `16jY7qLJnxb7CHZyqBP8qca9d51gAjyXQN` | Use btckeygen.com for key visualization! | `557365206274636b657967656e2e636f6d20666f72206b65792076697375616c…` | `ed53ace1d284e1b9c5b2058fd296ee7d5be43efd6ce87d0a03adfe039c171e28` |
| 66 | `13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so` | ♥Merry Christmas from Colombia♥ | `e299a54d65727279204368726973746d61732066726f6d20436f6c6f6d626961…` | `1a276731739613267fc46ce792535873049601dd1339f54d69ce537fbb6cf279` |
| 66 | `13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so` | _(non-text)_ | `_(empty)_` | `18af96d6311072a86771198fe03fdf66ace2ceda8ce91eaee724a85a8aaa58ae` |
| 66 | `13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so` | Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA | `506c6561736520646f6e61746520616e79204254432040203148454c50414b55…` | `55571ca5e1f86c11a5ec5837aa1edf4262042b4b18379373585047ce8f8938cf` |
| 66 | `13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so` | [~Happy Halloween 2019~] Use words: https://www.youtube.com/watch?v=V2IMCCDSzX4 | `5b7e48617070792048616c6c6f7765656e20323031397e5d2055736520776f72…` | `ab571acb61ec96a4759da551ae37a1fe5accbd353dfca3e1a57cb254e5e0e790` |
| 67 | `1BY8GQbnueYofwSuFAT3USAhGjPrkxDdW9` | Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA | `506c6561736520646f6e61746520616e79204254432040203148454c50414b55…` | `55571ca5e1f86c11a5ec5837aa1edf4262042b4b18379373585047ce8f8938cf` |
| 68 | `1MVDYgVaSN6iKKEsbzRUAYFrYJadLYZvvZ` | Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA | `506c6561736520646f6e61746520616e79204254432040203148454c50414b55…` | `55571ca5e1f86c11a5ec5837aa1edf4262042b4b18379373585047ce8f8938cf` |
| 69 | `19vkiEajfhuZ8bs8Zu2jgmC6oqZbWqhxhG` | Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA | `506c6561736520646f6e61746520616e79204254432040203148454c50414b55…` | `55571ca5e1f86c11a5ec5837aa1edf4262042b4b18379373585047ce8f8938cf` |
| 71 | `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU` | just need 1 ! | `6a757374206e65656420312021` | `6aa21285b68b42210e97b44009429261245af4fb6054e7ffe6857d5951153699` |
| 71 | `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU` | 1 an, #71. Tu es un maitre. Mes 2 enfants m'attendent. Bonne chance a tous! | `3120616e2c202337312e20547520657320756e206d61697472652e204d657320…` | `644e73476fe7ebfe3ac95dfb7a50180943997558ec952a9849c4acfbee6def41` |
| 71 | `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU` | I'M ABOUT TO GET YOU! | `49274d2041424f555420544f2047455420594f5521` | `dc895ad8b1eb570560326bd0f9c8504304cf03f51c0ce2a753fc4cf29108d24b` |
| 71 | `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU` | use btckeygen.com - first visual bitcoin visual generator, since 2019 | `757365206274636b657967656e2e636f6d202d2066697273742076697375616c…` | `e29e1a2200867cbd886a42c8222f0dee1a53b83aa577df5e477d11e3fa9e90cc` |
| 110 | `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` | <<< Good luck to everybody reading this >>> | `3c3c3c20476f6f64206c75636b20746f206576657279626f6479207265616469…` | `b0a92ea5ae2a58bdf7c6252edc10e6a5a0f1cc4a05455792e4984ca84d2607f4` |
| 110 | `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` | Public key as private key trace [X] | `5075626c6963206b65792061732070726976617465206b657920747261636520…` | `03217c5fa3ab110901d53c998d8ea67e6d9b57f957815a9bd973c7d7fb7ed0f0` |
| 110 | `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` | Use btckeygen.com for key visualization! | `557365206274636b657967656e2e636f6d20666f72206b65792076697375616c…` | `ed53ace1d284e1b9c5b2058fd296ee7d5be43efd6ce87d0a03adfe039c171e28` |

## 2. OSINT signed messages

**No corpus collected yet.** `research/scans/search_signed_bitcoin_messages.py` has never
been run, so `output/signed_bitcoin_message_hits.{json,md}` does not exist. Collect with:

```
python3 research/scans/search_signed_bitcoin_messages.py --out-dir output
```

## 3. Key-material verdict

| Metric | Value |
|---|---:|
| Payload blobs tested | 15 |
| Derivations tried (raw / windowed / sha256 / dsha256) | 676 |
| Puzzle addresses matched | 0 |

No message payload derives to any of the 160 puzzle addresses. The messages are commentary/spam, not key material.
