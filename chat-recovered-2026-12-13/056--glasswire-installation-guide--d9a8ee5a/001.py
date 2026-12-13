# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: GlassWire Installation Guide
# Conversation ID: d9a8ee5a-23e8-417b-b0fa-271cff21df64
# Created: 2024-07-23T02:41:53.141983+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1558--glasswire-installation-guide--d9a8ee5a-23e8-417b-b0fa-271cff21df64/002.py  SHA256: 82f65dc9466b33ec2ddbc00241077fe5bdfee4a9ad11709f3839aea445d01115
import binascii
import base58
import hashlib

def hex_to_decimal(hex_str):
    return int(hex_str, 16)

def hex_to_binary(hex_str):
    return bin(int(hex_str, 16))[2:].zfill(len(hex_str) * 4)

def binary_to_hex(binary_str):
    return hex(int(binary_str, 2))[2:]

def hex_to_wif(hex_str, compressed=True):
    if len(hex_str) != 64:
        raise ValueError("Invalid private key length")
    
    extended_key = '80' + hex_str
    if compressed:
        extended_key += '01'
    first_sha256 = hashlib.sha256(binascii.unhexlify(extended_key)).hexdigest()
    second_sha256 = hashlib.sha256(binascii.unhexlify(first_sha256)).hexdigest()
    checksum = second_sha256[:8]
    wif = base58.b58encode(binascii.unhexlify(extended_key + checksum))
    return wif.decode()

def binary_to_wif(binary_str, compressed=True):
    hex_str = binary_to_hex(binary_str)
    return hex_to_wif(hex_str, compressed)

def wif_to_private_key(wif):
    decoded = base58.b58decode(wif).hex()
    if len(decoded) == 76:
        return decoded[2:66], True
    elif len(decoded) == 74:
        return decoded[2:66], False
    else:
        raise ValueError("Invalid WIF")

def private_key_to_public_key(private_key_hex, compressed=True):
    private_key_bytes = bytes.fromhex(private_key_hex)
    # Use ecdsa library to generate the public key
    from ecdsa import SigningKey, SECP256k1
    sk = SigningKey.from_string(private_key_bytes, curve=SECP256k1)
    vk = sk.get_verifying_key()
    if compressed:
        public_key = bytes([2 + (vk.pubkey.point.y() & 1)]) + vk.pubkey.point.x().to_bytes(32, 'big')
    else:
        public_key = b'\x04' + vk.to_string()
    return public_key.hex()

def public_key_to_address(public_key_hex):
    public_key_bytes = bytes.fromhex(public_key_hex)
    sha256 = hashlib.sha256(public_key_bytes).digest()
    ripemd160 = hashlib.new('ripemd160', sha256).digest()
    extended_ripemd160 = b'\x00' + ripemd160
    checksum = hashlib.sha256(hashlib.sha256(extended_ripemd160).digest()).digest()[:4]
    binary_address = extended_ripemd160 + checksum
    address = base58.b58encode(binary_address)
    return address.decode()

def wif_to_address(wif):
    private_key, compressed = wif_to_private_key(wif)
    public_key = private_key_to_public_key(private_key, compressed)
    return public_key_to_address(public_key)

def main():
    while True:
        print("\nBitcoin Key Converter")
        print("1. Hex to Decimal")
        print("2. Hex to Binary")
        print("3. Binary to Hex")
        print("4. Hex to WIF")
        print("5. Binary to WIF")
        print("6. WIF to Address")
        print("7. Exit")
        
        choice = input("Enter your choice: ")

        if choice == '1':
            hex_str = input("Enter hexadecimal string: ")
            print(f"Decimal: {hex_to_decimal(hex_str)}")
        
        elif choice == '2':
            hex_str = input("Enter hexadecimal string: ")
            print(f"Binary: {hex_to_binary(hex_str)}")
        
        elif choice == '3':
            binary_str = input("Enter binary string: ")
            print(f"Hexadecimal: {binary_to_hex(binary_str)}")
        
        elif choice == '4':
            hex_str = input("Enter hexadecimal string: ")
            compressed = input("Compressed (y/n): ").lower() == 'y'
            print(f"WIF: {hex_to_wif(hex_str, compressed)}")
        
        elif choice == '5':
            binary_str = input("Enter binary string: ")
            compressed = input("Compressed (y/n): ").lower() == 'y'
            print(f"WIF: {binary_to_wif(binary_str, compressed)}")
        
        elif choice == '6':
            wif = input("Enter WIF: ")
            print(f"Bitcoin Address: {wif_to_address(wif)}")
        
        elif choice == '7':
            break
        
        else:
            print("Invalid choice. Please try again.")

if __name__ == "__main__":
    main()
