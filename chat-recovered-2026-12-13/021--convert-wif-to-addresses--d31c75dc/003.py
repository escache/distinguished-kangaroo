# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert WIF to Addresses
# Conversation ID: d31c75dc-150c-4efd-996b-8f3d071d29cb
# Created: 2023-10-14T10:43:58.180523+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0538--convert-wif-to-addresses--d31c75dc-150c-4efd-996b-8f3d071d29cb/003.py  SHA256: 53d2478fea97a1d6b6d1bd55567e786da63ffc8c35fda78dfdd70c78dbbfe835
from pycoin.ecdsa import generator_secp256k1
from pycoin.encoding import wif
from pycoin.serialize import b2h, h2b
from pycoin.ui import address_for_pay_to_script

def convert_wif_to_public_address(wif_key):
    private_key = wif_key
    secret_exponent = wif_key.secret_exponent()
    public_pair = generator_secp256k1 * secret_exponent
    public_key = public_pair.sec()
    address = address_for_pay_to_script(public_key)
    return address

def main(input_file, output_file):
    with open(input_file, 'r') as input_f:
        private_keys = input_f.read().splitlines()
    
    public_addresses = []

    for private_key in private_keys:
        wif_key = wif.WIF.from_text(private_key)
        public_address = convert_wif_to_public_address(wif_key)
        public_addresses.append(public_address)

    with open(output_file, 'w') as output_f:
        for public_address in public_addresses:
            output_f.write(f"{public_address}\n")

if __name__ == '__main__':
    input_file = 'wif_private_keys.txt'  # Replace with the path to your input file
    output_file = 'public_addresses.txt'  # Replace with the path for the output file

    main(input_file, output_file)
