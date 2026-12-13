from shor_sim.wolfram import step, score


def test_all_rules_against_cellwise_reference():
    for width in range(1, 7):
        for state in range(1 << width):
            cells = [int(bit) for bit in f"{state:0{width}b}"]
            for rule in range(256):
                expected = 0
                for i, center in enumerate(cells):
                    neighborhood = 4 * cells[(i - 1) % width] + 2 * center + cells[(i + 1) % width]
                    expected = 2 * expected + ((rule >> neighborhood) & 1)
                assert step(state, rule, width) == expected


def test_rule_30_single_cell():
    assert step(0b0001000, 30, 7) == 0b0011100


def test_scoring_excludes_known_leading_bit():
    result = score([8, 8], [(4, 8), (4, 15)])
    assert result == {"matching_bits": 3, "tested_bits": 6,
                      "accuracy": 0.5, "exact_puzzles": [4]}
