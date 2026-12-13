# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: File Search Tool.
# Conversation ID: 64daf5bc-b81d-4af0-986d-7e32c6c1c582
# Created: 2024-04-12T12:12:17.520748+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1212--file-search-tool--64daf5bc-b81d-4af0-986d-7e32c6c1c582/003.py  SHA256: 826e854b5aeb0caddba2971393beb7b3baa3f925bcd37ebd5e4bb653036ab88a
#!/usr/bin/env python3
import argparse
import os
import re

def is_hex_string(s):
    if s.startswith('0x'):
        return len(s) == 42 and all(c in '0123456789abcdefABCDEF' for c in s[2:])
    return len(s) == 64 and all(c in '0123456789abcdefABCDEF' for c in s)

def search_files(directory, name_pattern=None, content_pattern=None, recursive=False, extension=None, hex_pattern=False):
    for root, dirs, files in os.walk(directory):
        if not recursive:
            dirs.clear()  # Prevent recursion

        for filename in files:
            if extension and not filename.endswith(extension):
                continue

            if name_pattern and not re.search(name_pattern, filename):
                continue

            full_path = os.path.join(root, filename)
            print(f"Matching filename: {full_path}")

            if hex_pattern:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    content = file.read()
                    for match in re.findall(r'0x[a-fA-F0-9]{40}|[a-fA-F0-9]{64}', content):
                        if is_hex_string(match):
                            print(f"{match}")
                continue  # Skip content search if hex pattern search is enabled

            if content_pattern:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    if re.search(content_pattern, file.read()):
                        print(f"Matching content in {full_path}")

def main():
    parser = argparse.ArgumentParser(description='Search for files in a directory.')
    parser.add_argument('directory', help='Directory to search in')
    parser.add_argument('-n', '--name', help='Regex pattern to match file names')
    parser.add_argument('-c', '--content', help='Regex pattern to search inside file content')
    parser.add_argument('-r', '--recursive', action='store_true', help='Search recursively in subdirectories')
    parser.add_argument('-e', '--extension', help='File extension to filter by')
    parser.add_argument('-x', '--hex', action='store_true', help='Search for 64 character hex strings or 42 character strings with 0x prefix')
    parser.add_argument('--all', action='store_true', help='Include all patterns in search')
    args = parser.parse_args()

    if args.all:
        # Combine all patterns into a single content pattern
        content_pattern = r'"(?:ipv6|ipv4|youtube-channel|youtube-video|onion-link|https|http|street|credit-cards|emails|Slack Token|RSA private key|SSH \(OPENSSH\) private key|SSH \(DSA\) private key|SSH \(EC\) private key|PGP private key block|Facebook Oauth|Twitter Oauth|GitHub|Google Oauth|AWS API Key|Heroku API Key|Generic Secret|bitcoin-address|bitcoin-uri|bitcoin-xpub-key|monero-address|ethereum-address|litecoin-address|bitcoin-cash-address|dash-address|ripple-address|neo-address|dogecoin-address)":\s*"(.+)"'
        search_files(args.directory, content_pattern=content_pattern, recursive=args.recursive)
    else:
        search_files(args.directory, args.name, args.content, args.recursive, args.extension, args.hex)

if __name__ == '__main__':
    main()
