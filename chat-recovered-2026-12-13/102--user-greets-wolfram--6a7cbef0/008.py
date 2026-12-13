# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/022.py  SHA256: 6197521c55c2f30e17d075237bb18154fcb27f24e89deb8c5b9f6801dab65c0b
def search(prev):

    attempts = 0
    ecc_tests = 0

    start = time.time()

    for (
        variant,
        prime,
        prime_offset,
        offset_shift,
        prime_shift,
        parameter,
        raw_candidate
    ) in generate_candidates(prev):

        candidate = force_140_bits(raw_candidate)

        if not in_range(candidate):
            continue

        for transform_name, transformed in transformations(candidate):

            attempts += 1

            if not in_range(transformed):
                continue

            ecc_tests += 1

            # ----------------------------------------------------
            # Progress reporting
            #
            # IMPORTANT:
            # Do NOT use print(end=...) or print(flush=...)
            # because the current execution environment does not
            # support those arguments.
            # ----------------------------------------------------

            if ecc_tests % 1000 == 0:

                elapsed = time.time() - start

                if elapsed > 0:
                    rate = ecc_tests / elapsed
                else:
                    rate = 0

                print(
                    "ECC tests:",
                    f"{ecc_tests:,}",
                    "| Generated:",
                    f"{attempts:,}",
                    "| Rate:",
                    f"{rate:,.1f}/sec"
                )

            # ----------------------------------------------------
            # Exact secp256k1 public-key test
            # ----------------------------------------------------

            if test_key(transformed):

                elapsed = time.time() - start

                log("")
                log("=" * 80)
                log("                    EXACT MATCH")
                log("=" * 80)

                log(
                    f"Variant       : {variant}"
                )

                log(
                    f"Prime         : {prime}"
                )

                log(
                    f"Prime offset  : {prime_offset}"
                )

                log(
                    f"Offset shift  : {offset_shift}"
                )

                log(
                    f"Prime shift   : {prime_shift}"
                )

                log(
                    f"Parameter     : {parameter}"
                )

                log(
                    f"Transformation: {transform_name}"
                )

                log(
                    f"Private key   : {transformed}"
                )

                log(
                    f"Private HEX   : {transformed:064x}"
                )

                log(
                    f"Public key    : {TARGET_PUBKEY}"
                )

                log(
                    f"Elapsed       : {elapsed:.2f}s"
                )

                return transformed

    elapsed = time.time() - start

    log("")
    log("=" * 80)
    log("SEARCH COMPLETE")
    log("=" * 80)

    log(
        f"Generated candidates: {attempts:,}"
    )

    log(
        f"ECC tests: {ecc_tests:,}"
    )

    log(
        f"Elapsed: {elapsed:.2f}s"
    )

    log("NO MATCH")

    return None
