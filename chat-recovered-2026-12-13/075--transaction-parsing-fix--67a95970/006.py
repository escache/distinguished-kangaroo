# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/007.py  SHA256: 4a78e63444d0c52b9f47a48b232eb193bcc4a2e390ae2ba68abbcc716bd34e67
from bitcoinutils.setup import setup
from bitcoinutils.transactions import Transaction, TxInput, TxOutput
from bitcoinutils.script import Script
# Manually define missing constants:
OP_RETURN = 106  # Bitcoin opcode for OP_RETURN (0x6a)
ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

from bip44 import Wallet
import math
import hashlib

class BitcoinPuzzleSolver:
    def __init__(self):
        setup('mainnet')
        # Removed unused ECDSA instantiation.
    
    def parse_transaction(self, raw_tx):
        """Parse raw transaction and extract signature data"""
        try:
            # Validate that raw_tx is a valid hex string.
            if not all(c in "0123456789abcdefABCDEF" for c in raw_tx):
                raise ValueError("Raw transaction contains non-hex characters.")
            if len(raw_tx) % 2 != 0:
                raise ValueError("Raw transaction hex string length must be even.")

            tx = Transaction.from_raw(raw_tx)
            parsed_data = {
                'txid': tx.get_txid(),
                'version': tx.version,
                'inputs': [{
                    'txid': inp.txid,
                    'txout_index': inp.txout_index,
                    'script_sig': inp.script_sig.to_hex(),
                    'sequence': inp.sequence,
                    'witness': inp.witness.serialize() if hasattr(inp, 'witness') and inp.witness else None
                } for inp in tx.inputs],
                'outputs': [{
                    'address': self._get_output_address(out.script_pubkey),
                    'amount': out.amount,
                    'script_pubkey': out.script_pubkey.to_hex(),
                    'script_ops': self._parse_script_ops(out.script_pubkey)
                } for out in tx.outputs],
                'locktime': tx.locktime
            }
            if len(parsed_data['txid']) != 64:
                raise ValueError(f"Invalid TXID length: {len(parsed_data['txid'])}")
            return parsed_data
        except Exception as e:
            raise ValueError(f"Invalid transaction: {str(e)}")

    def _get_output_address(self, script_pubkey):
        """Helper method to safely get address from script"""
        try:
            try:
                # Try using to_hex() first.
                script_hex = script_pubkey.to_hex()
                if not script_hex and hasattr(script_pubkey, 'script'):
                    raw = script_pubkey.script
                    if isinstance(raw, bytes):
                        script_hex = raw.hex()
                    elif isinstance(raw, list):
                        script_hex = ''.join([x.hex() if isinstance(x, bytes) else format(x, '02x') for x in raw])
            except Exception:
                script_hex = ''
            
            if script_hex.startswith('6a'):  # OP_RETURN script
                try:
                    data_len = int(script_hex[2:4], 16) if len(script_hex) >= 4 else 0
                    data = script_hex[4:4+data_len*2] if data_len > 0 else script_hex[4:]
                    return f"OP_RETURN:{data}"
                except ValueError:
                    return f"OP_RETURN:{script_hex[4:]}"
            # Fallback to using the built-in address conversion:
            return script_pubkey.to_address().to_string()
        except Exception:
            return f"UNKNOWN:{script_hex if 'script_hex' in locals() else ''}"

    def _parse_script_ops(self, script):
        """
        Attempt to extract the script hex and decode an OP_RETURN push.
        We try several methods since the Script object may not return the expected hex.
        """
        hex_str = ""
        try:
            # 1. Try the provided to_hex() method.
            if hasattr(script, 'to_hex'):
                hex_str = script.to_hex()
            # 2. If empty, try the 'script' attribute.
            if not hex_str and hasattr(script, 'script'):
                raw = script.script
                if isinstance(raw, bytes):
                    hex_str = raw.hex()
                elif isinstance(raw, list):
                    hex_str = ''.join([x.hex() if isinstance(x, bytes) else format(x, '02x') for x in raw])
            # 3. Fallback: try to extract hex digits from the string representation.
            if not hex_str:
                hex_str = ''.join(filter(lambda c: c in "0123456789abcdefABCDEF", str(script)))
            # At this point, hex_str should contain the raw script hex.
            # If there's a length prefix (e.g. "03" meaning 3 bytes follow), remove it.
            if len(hex_str) >= 2:
                try:
                    length_prefix = int(hex_str[:2], 16)
                    if length_prefix == (len(hex_str[2:]) // 2):
                        hex_str = hex_str[2:]
                except Exception:
                    pass
            # Now, if the script starts with OP_RETURN (6a), parse the push.
            if hex_str.startswith('6a'):
                if len(hex_str) >= 4:
                    try:
                        push_length = int(hex_str[2:4], 16)
                        data = hex_str[4:4+push_length*2]
                        return ['OP_RETURN', data]
                    except Exception:
                        return ['OP_RETURN', hex_str[4:]]
            return ['UNPARSED_SCRIPT']
        except Exception as e:
            return ['PARSING_ERROR']

    def find_r_collisions(self, signatures):
        """Detect duplicate R values in ECDSA signatures"""
        r_values = {}
        for idx, sig in enumerate(signatures):
            # Remove potential trailing byte (e.g. SIGHASH_ALL)
            sig_bytes = bytes.fromhex(sig[:-2])
            # In DER, r typically starts at byte 4 with a given length in byte 3.
            r = sig_bytes[4:36].hex()
            if r in r_values:
                r_values[r].append(idx)
            else:
                r_values[r] = [idx]
        return {r: indices for r, indices in r_values.items() if len(indices) > 1}

    def derive_private_key(self, collisions, signatures):
        """Calculate private key from signature collisions"""
        private_keys = []
        for r_value, indices in collisions.items():
            if len(indices) >= 2:
                sig1 = self._parse_signature(signatures[indices[0]])
                sig2 = self._parse_signature(signatures[indices[1]])
                
                z1 = int.from_bytes(hashlib.sha256(sig1['message']).digest(), 'big')
                z2 = int.from_bytes(hashlib.sha256(sig2['message']).digest(), 'big')
                
                s_diff = (sig1['s'] - sig2['s']) % ORDER
                z_diff = (z1 - z2) % ORDER
                
                inv_s_diff = pow(s_diff, -1, ORDER)
                private_key = (z_diff * inv_s_diff) % ORDER
                private_keys.append(private_key.to_bytes(32, 'big').hex())
        return private_keys

    def _parse_signature(self, signature):
        """Parse DER-encoded ECDSA signature"""
        sig_bytes = bytes.fromhex(signature[:-2])
        r_length = sig_bytes[3]
        r = int.from_bytes(sig_bytes[4:4+r_length], 'big')
        s = int.from_bytes(sig_bytes[6+r_length:6+r_length+sig_bytes[5+r_length]], 'big')
        return {'r': r, 's': s, 'message': sig_bytes}

    def find_derivation_path(self, mnemonic, target_address, depth=1000):
        """Search BIP44 derivation paths for an address match"""
        wallet = Wallet(mnemonic)
        for account in range(5):
            for change_chain in [0, 1]:
                for address_index in range(depth):
                    path = f"m/44'/0'/{account}'/{change_chain}/{address_index}"
                    try:
                        if wallet.get_address(path) == target_address:
                            return {
                                'found': True,
                                'path': path,
                                'private_key': wallet.get_private_key(path).to_wif()
                            }
                    except Exception:
                        continue
        return {'found': False}

    def solve_puzzle(self, parsed_tx, puzzle_index):
        """Generalized solution with hex/dec index handling"""
        txid = parsed_tx['txid']
        if len(txid) != 64:
            raise ValueError(f"Invalid TXID length: {len(txid)}")
        
        if not parsed_tx['outputs']:
            raise ValueError("Transaction has no outputs")
            
        output = parsed_tx['outputs'][0]
        script_ops = output['script_ops']
        
        if not script_ops or script_ops[0] != 'OP_RETURN':
            raise ValueError("First output is not OP_RETURN")
            
        op_return_hex = script_ops[1]
        if not all(c in "0123456789abcdef" for c in op_return_hex):
            raise ValueError(f"Invalid hex characters in OP_RETURN: {op_return_hex}")
        if len(op_return_hex) % 2 != 0:
            op_return_hex = '0' + op_return_hex
        op_return_data = bytes.fromhex(op_return_hex).hex()
        
        expected_hex = f"{puzzle_index:02x}"
        if op_return_data != expected_hex:
            raise ValueError(f"Puzzle index mismatch: TX contains {op_return_data} "
                             f"({int(op_return_data, 16)}), expected {expected_hex}")
        
        txid_int = int(txid, 16)
        combined_val = (txid_int * puzzle_index) % (2**256)
        candidate = pow(combined_val, 3, ORDER)
        
        private_key = candidate.to_bytes(32, 'big').hex()
        
        try:
            from bitcoinutils.keys import PrivateKey
            priv_key_obj = PrivateKey(bytes.fromhex(private_key))
            pubkey = priv_key_obj.get_public_key()
            return {
                'private_key': private_key,
                'address': pubkey.get_address().to_string(),
                'valid': True
            }
        except Exception as e:
            return {
                'private_key': private_key,
                'valid': False,
                'error': str(e)
            }

    def analyze_all_puzzles(self, base_raw_tx, start=1, end=160):
        """Analyze all puzzle indices from start to end"""
        results = []
        for i in range(start, end+1):
            try:
                index_hex = f"{i:02x}"
                parts = base_raw_tx.split("6a")  # Split at OP_RETURN marker
                if len(parts) < 2:
                    raise ValueError("Base transaction missing OP_RETURN marker")
                
                new_data = f"6a01{index_hex}"
                raw_tx = parts[0] + new_data + parts[1][4:]
                
                parsed = self.parse_transaction(raw_tx)
                solution = self.solve_puzzle(parsed, i)
                results.append((i, solution))
            except Exception as e:
                results.append((i, {'error': str(e)}))
        return results

# Example usage:
if __name__ == "__main__":
    solver = BitcoinPuzzleSolver()
    
    # A sample Bitcoin Puzzle 67 transaction (with proper hex and length prefix)
    raw_tx = (
        "020000000001010000000000000000000000000000000000000000000000000000000000000000"
        "ffffffff0e0367430e1667617468657265642066ffffffff010000000000000000036a016700"
        "00000000"
    )
    
    print("Raw transaction:", raw_tx)
    
    try:
        parsed_tx = solver.parse_transaction(raw_tx)
        print(f"Transaction version: {parsed_tx['version']}")
        print(f"Transaction ID: {parsed_tx['txid']}")
        
        if parsed_tx['outputs']:
            first_output = parsed_tx['outputs'][0]
            print(f"First output script: {first_output['script_pubkey']}")
            print(f"Script operations: {first_output['script_ops']}")
        
        # Attempt to solve puzzle with index 103 (hex 67)
        solution = solver.solve_puzzle(parsed_tx, 103)
        if solution.get('valid'):
            print(f"Puzzle 67 Private Key: {solution['private_key']}")
            print(f"Derived Address: {solution['address']}")
        else:
            print("Solution invalid - check cryptographic operations:", solution.get('error'))
            
    except ValueError as e:
        print(f"Error parsing transaction: {e}")
    
    # Example derivation path search (update mnemonic and target address as needed)
    mnemonic = "your bip39 mnemonic here"
    target_address = "bc1qexampleaddress"
    wallet_info = solver.find_derivation_path(mnemonic, target_address)
    if wallet_info['found']:
        print(f"Found matching wallet: {wallet_info}")
    else:
        print("No matching wallet found for the target address.")
    
    # Process all puzzles (requires a valid base transaction template)
    base_tx = "02000000000101..."  # Replace with a valid base transaction hex
    # Uncomment the following lines when you have a valid base_tx:
    # results = solver.analyze_all_puzzles(base_tx, 1, 160)
    # for idx, result in results:
    #     if 'private_key' in result and result.get('valid'):
    #         print(f"Puzzle {idx} solved! Key: {result['private_key']}")

# A helper function to create a valid OP_RETURN transaction (example):
def create_valid_opreturn_tx(puzzle_index):
    """Create a properly formatted OP_RETURN transaction for the given puzzle index."""
    op_return_script = Script([OP_RETURN, bytes.fromhex(f"{puzzle_index:02x}")])
    tx = Transaction()
    # Add a valid input (replace with real transaction data)
    tx.add_input(TxInput("prev_txid_placeholder", 0))
    tx.add_output(TxOutput(0, op_return_script))
    return tx.to_hex()
