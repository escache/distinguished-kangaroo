# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Crypto-js vulnerabilities summary
# Conversation ID: 67b6cb03-6f34-8004-951c-fb1bc4a5e442
# Created: 2025-02-20T06:26:11.816877+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1943--crypto-js-vulnerabilities-summary--67b6cb03-6f34-8004-951c-fb1bc4a5e442/001.py  SHA256: d35ea3ea822cb0621d65537aefa593542293fedfeebdae8c2bef75042056a00d
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

class DeepAddressExtractor:
    def __init__(self):
        self.electrum_path = Path.home() / '.electrum' / 'wallets'
        self.output_dir = Path('wallet_data/addresses')
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.found_addresses = {}
        self.target_address = "1GrwDkr33gT6LuumniYjKEGjTLhsL5kmqC"

    def _add_address(self, address: str, wallet_name: str, location: str):
        """Track address with its source wallet and location.
           If the address is the target, print a special message.
        """
        if address == self.target_address:
            print(f"\nTARGET ADDRESS FOUND!")
            print(f"Wallet: {wallet_name}")
            print(f"Location in wallet: {location}")
        
        # Record every address found regardless
        if address not in self.found_addresses:
            self.found_addresses[address] = []
        self.found_addresses[address].append({
            'wallet': wallet_name,
            'location': location
        })

    def _process_wallet_deep(self, wallet_path: Path):
        """Process wallet file with deep scanning"""
        wallet_name = wallet_path.name
        try:
            with open(wallet_path, 'r') as f:
                data = json.load(f)
            
            # Check specific sections
            if 'addresses' in data:
                self._extract_from_addresses(data['addresses'], wallet_name)
            
            if 'transactions' in data:
                self._extract_from_transactions(data['transactions'], wallet_name)
            
            if 'addr_history' in data:
                self._extract_from_history(data['addr_history'], wallet_name)
            
            if 'keystore' in data:
                self._extract_from_keystore(data['keystore'], wallet_name)
            
            if 'verified_tx3' in data:
                self._extract_from_verified(data['verified_tx3'], wallet_name)
            
            # Deep scan entire wallet
            self._scan_json_object(data, wallet_name, "root")
            
        except json.JSONDecodeError:
            print(f"Invalid JSON in wallet file: {wallet_name}")
        except Exception as e:
            print(f"Error reading wallet {wallet_name}: {e}")

    def _scan_json_object(self, obj: Any, wallet_name: str, location: str):
        """Recursively scan JSON object for addresses"""
        if isinstance(obj, dict):
            for key, value in obj.items():
                new_location = f"{location}.{key}"
                if isinstance(value, str) and self._validate_address(value):
                    self._add_address(value, wallet_name, new_location)
                self._scan_json_object(value, wallet_name, new_location)
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                new_location = f"{location}[{idx}]"
                self._scan_json_object(item, wallet_name, new_location)

    def _extract_from_addresses(self, addresses: Dict, wallet_name: str):
        """Extract addresses from the 'addresses' section"""
        for addr_type in ['receiving', 'change', 'imported']:
            if addr_type in addresses:
                location = f"addresses.{addr_type}"
                if isinstance(addresses[addr_type], list):
                    for addr in addresses[addr_type]:
                        if self._validate_address(addr):
                            self._add_address(addr, wallet_name, location)
                elif isinstance(addresses[addr_type], dict):
                    for addr in addresses[addr_type].keys():
                        if self._validate_address(addr):
                            self._add_address(addr, wallet_name, location)

    def _extract_from_transactions(self, txs: Dict, wallet_name: str):
        """Extract addresses from transactions"""
        for tx_data in txs.values():
            if isinstance(tx_data, dict):
                txid = tx_data.get('txid', 'unknown')
                # Check inputs
                for vin in tx_data.get('inputs', []):
                    addr = vin.get('address')
                    if addr and self._validate_address(addr):
                        self._add_address(addr, wallet_name, f"transactions.{txid}.inputs")
                # Check outputs
                for vout in tx_data.get('outputs', []):
                    addr = vout.get('address')
                    if addr and self._validate_address(addr):
                        self._add_address(addr, wallet_name, f"transactions.{txid}.outputs")

    def _extract_from_history(self, history: Dict, wallet_name: str):
        """Extract addresses from the address history"""
        for addr in history.keys():
            if self._validate_address(addr):
                self._add_address(addr, wallet_name, f"addr_history.{addr}")

    def _extract_from_keystore(self, keystore: Dict, wallet_name: str):
        """Extract addresses from keystore data"""
        if 'derivation' in keystore:
            for path, addr in keystore.get('derivations', {}).items():
                if self._validate_address(addr):
                    self._add_address(addr, wallet_name, f"keystore.derivations.{path}")

    def _extract_from_verified(self, verified: Dict, wallet_name: str):
        """Extract addresses from verified transactions"""
        for tx_data in verified.values():
            if isinstance(tx_data, dict):
                txid = tx_data.get('txid', 'unknown')
                for addr in tx_data.get('addresses', []):
                    if self._validate_address(addr):
                        self._add_address(addr, wallet_name, f"verified_tx3.{txid}.addresses")

    def _validate_address(self, addr: str) -> bool:
        """Basic validation for Bitcoin addresses"""
        if not isinstance(addr, str):
            return False
            
        # Accept various address formats (legacy, SegWit, testnet, etc.)
        valid_prefixes = (
            '1', '3',           # Legacy
            'bc1q', 'bc1p',     # SegWit
            'm', 'n', '2',      # Testnet legacy
            'tb1q', 'tb1p',     # Testnet SegWit
            'bcrt1'             # Regtest
        )
        
        return (
            26 <= len(addr) <= 90 and
            any(addr.startswith(prefix) for prefix in valid_prefixes)
        )

    def run(self):
        """Main execution method to scan wallets and print found addresses"""
        print("Scanning for addresses...\n")
        
        if not self.electrum_path.exists():
            print(f"No Electrum directory found at: {self.electrum_path}")
            return

        for wallet_path in self.electrum_path.glob('*'):
            if wallet_path.is_file():
                print(f"\nScanning wallet: {wallet_path.name}")
                self._process_wallet_deep(wallet_path)

        # Print out all found addresses
        print("\n--- All Found Addresses ---")
        for addr, details in self.found_addresses.items():
            print(f"\nAddress: {addr}")
            for info in details:
                print(f"  Wallet: {info['wallet']} | Location: {info['location']}")

if __name__ == "__main__":
    extractor = DeepAddressExtractor()
    extractor.run()
