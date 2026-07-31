from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = "1Prestige1zSYorBdz94KA2UbJW3hYLTn4"
H160 = "fab6c492ff6de8e5080faa86847e3374dcf042ce"


def test_target_address_decodes_in_verify_output():
  # Host --verify path exercises base58check encode; index builder checks decode target.
  from scripts.build_target_index import hash160_for_address

  assert hash160_for_address(TARGET).hex() == H160
