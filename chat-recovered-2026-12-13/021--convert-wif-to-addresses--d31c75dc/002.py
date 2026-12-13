# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert WIF to Addresses
# Conversation ID: d31c75dc-150c-4efd-996b-8f3d071d29cb
# Created: 2023-10-14T10:43:58.180523+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0538--convert-wif-to-addresses--d31c75dc-150c-4efd-996b-8f3d071d29cb/002.py  SHA256: 1718af7545f2db8aebd64e8ee8644cdc60807050afd179eff5586de113dd5d40
from bitcoinlib.keys import wif_to_key

def convert_wif_to_public_address(wif, compressed=True):
    try:
        key = wif_to_key(wif)
        public_address = key.address(compressed=compressed)
        return public_address
    except Exception as e:
        return f"Error: {str(e)}"

def main(input_file, output_file):
    with open(input_file, 'r') as input_f:
        private_keys = input_f.read().splitlines()
    
    public_addresses = []

    for private_key in private_keys:
        for compressed in [True, False]:
            public_address = convert_wif_to_public_address(private_key, compressed)
            public_addresses.append(public_address)

    with open(output_file, 'w') as output_f:
        for public_address in public_addresses:
            output_f.write(f"{public_address}\n")

if __name__ == '__main__':
    input_file = 'wif_private_keys.txt'  # Replace with the path to your input file
    output_file = 'public_addresses.txt'  # Replace with the path for the output file

    main(input_file, output_file)
