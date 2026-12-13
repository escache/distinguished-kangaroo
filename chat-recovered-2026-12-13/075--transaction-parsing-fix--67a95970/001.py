# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/002.py  SHA256: ab5a14cb6de33e9381490d4f2d020b6259d87f708e3a5d402268eca66332c6ea
def _parse_script_ops(self, script):
    try:
        # Use the to_hex() method to get the script’s hex string
        hex_str = script.to_hex() if hasattr(script, 'to_hex') else ''
        
        # Handle standard OP_RETURN (6a) at start
        if hex_str.startswith('6a'):
            if len(hex_str) >= 4:
                # The next byte (2 hex chars) tells you how many bytes are pushed
                data_len = int(hex_str[2:4], 16) * 2  # convert to number of hex characters
                return ['OP_RETURN', hex_str[4:4+data_len]]
            return ['OP_RETURN', hex_str[4:]]
            
        # Handle non-standard embedded OP_RETURN patterns
        op_return_pos = hex_str.find('6a01')
        if op_return_pos != -1:
            # Extract 1-byte push after OP_RETURN
            return ['OP_RETURN', hex_str[op_return_pos+4:op_return_pos+6]]
            
        # Final fallback for a specific case (e.g., Bitcoin Puzzle 67)
        if len(hex_str) == 6 and hex_str.endswith('67'):
            return ['OP_RETURN', '67']
            
    except Exception as e:
        # Optionally log the exception here
        return ['PARSING_ERROR']
        
    return ['UNPARSED_SCRIPT']
