"""The CUDA keystreams must agree with the Python models byte for byte.

`cuda/weak_entropy_keystreams.cuh` compiles for the host as well as the device,
so the port can be checked here without a GPU.  `weak_entropy_cuda --self-test`
covers the host/device half of the equivalence on the box that runs the sweep.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cuda.validate_keystreams import PORTED, SEED_WINDOWS, run_dump  # noqa: E402
from weak_entropy_families import family_keystream  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("g++") is None, reason="g++ not available")


@pytest.fixture(scope="module")
def keystream_dump(tmp_path_factory) -> str:
    binary = tmp_path_factory.mktemp("cuda") / "keystream_dump"
    subprocess.run(
        ["g++", "-O2", "-I", str(ROOT / "cuda"), "-o", str(binary), str(ROOT / "cuda/keystream_dump.cpp")],
        check=True,
        capture_output=True,
    )
    return str(binary)


@pytest.mark.parametrize("family", PORTED)
def test_cuda_keystream_matches_python(keystream_dump, family):
    for start, count in SEED_WINDOWS[family]:
        dumped = run_dump(keystream_dump, family, start, count)
        assert len(dumped) == count
        for seed, got in dumped.items():
            assert got == family_keystream(family, seed, 32).hex(), f"{family} seed={seed}"


def test_php_legacy_twist_is_not_textbook_mt19937(keystream_dump):
    """The pre-7.1 twist has to diverge from MT19937, or the port is pointless."""
    legacy = run_dump(keystream_dump, "php_mt_rand_legacy", 0, 1)[0]
    modern = run_dump(keystream_dump, "php_mt_rand", 0, 1)[0]
    assert legacy != modern
