# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: GlassWire Installation Guide
# Conversation ID: d9a8ee5a-23e8-417b-b0fa-271cff21df64
# Created: 2024-07-23T02:41:53.141983+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1558--glasswire-installation-guide--d9a8ee5a-23e8-417b-b0fa-271cff21df64/003.py  SHA256: 44f8a448243dc838187225f1f7d03c7bbc7a0a8e9fbd14fb84309a8b88e2ccfe
import binascii
import base58
import hashlib
import os
from ecdsa import SigningKey, SECP256k1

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

def read_keys_from_file(file_path):
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"The file '{file_path}' does not exist.")
    
    with open(file_path, 'r') as file:
        keys = file.readlines()
    return [key.strip() for key in keys]

def main():
    while True:
        print("\nBitcoin Key Converter")
        print("1. Hex to Decimal")
        print("2. Hex to Binary")
        print("3. Binary to Hex")
        print("4. Hex to WIF")
        print("5. Binary to WIF")
        print("6. WIF to Address")
        print("7. Convert from File")
        print("8. Exit")
        
        choice = input("Enter your choice: ")

        if choice == '1':
            hex_str = input("Enter hexadecimal string: ")
            try:
                print(f"Decimal: {hex_to_decimal(hex_str)}")
            except ValueError as e:
                print(f"Error: {e}")
        
        elif choice == '2':
            hex_str = input("Enter hexadecimal string: ")
            try:
                print(f"Binary: {hex_to_binary(hex_str)}")
            except ValueError as e:
                print(f"Error: {e}")
        
        elif choice == '3':
            binary_str = input("Enter binary string: ")
            try:
                print(f"Hexadecimal: {binary_to_hex(binary_str)}")
            except ValueError as e:
                print(f"Error: {e}")
        
        elif choice == '4':
            hex_str = input("Enter hexadecimal string: ")
            compressed = input("Compressed (y/n): ").lower() == 'y'
            try:
                print(f"WIF: {hex_to_wif(hex_str, compressed)}")
            except ValueError as e:
                print(f"Error: {e}")
        
        elif choice == '5':
            binary_str = input("Enter binary string: ")
            compressed = input("Compressed (y/n): ").lower() == 'y'
            try:
                print(f"WIF: {binary_to_wif(binary_str, compressed)}")
            except ValueError as e:
                print(f"Error: {e}")
        
        elif choice == '6':
            wif = input("Enter WIF: ")
            try:
                print(f"Bitcoin Address: {wif_to_address(wif)}")
            except ValueError as e:
                print(f"Error: {e}")
        
        elif choice == '7':
            file_path = input("Enter file path: ")
            try:
                keys = read_keys_from_file(file_path)
                for key in keys:
                    try:
                        print(f"\nProcessing key: {key}")
                        if len(key) == 64:
                            compressed = input("Compressed (y/n): ").lower() == 'y'
                            wif = hex_to_wif(key, compressed)
                            print(f"WIF: {wif}")
                            print(f"Bitcoin Address: {wif_to_address(wif)}")
                        elif len(key) == 52 or len(key) == 51:
                            print(f"Bitcoin Address: {wif_to_address(key)}")
                        else:
                            print(f"Invalid key length: {key}")
                    except ValueError as e:
                        print(f"Error processing key '{key}': {e}")
            except (FileNotFoundError, ValueError) as e:
                print(f"Error: {e}")

        elif choice == '8':
            break
        
        else:
            print("Invalid choice. Please try again.")

if __name__ == "__main__":
    main()
