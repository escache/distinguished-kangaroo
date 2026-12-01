import gzip
import json

from shor_sim.wolfram_masks import run


def test_mask_sweep_emits_integer_and_hex(tmp_path):
    report = run([(4, 0b1011)], tmp_path)
    assert report["records"] == 256 * 256
    with gzip.open(tmp_path / "masked_keys.jsonl.gz", "rt") as stream:
        row = json.loads(next(stream))
    assert row["result_int"] == str(int(row["result_hex"], 16))
    assert int(row["result_hex"], 16) == int(row["key_hex"], 16) & int(row["mask_hex"], 16)
