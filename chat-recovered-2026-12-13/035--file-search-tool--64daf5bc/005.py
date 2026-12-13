# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: File Search Tool.
# Conversation ID: 64daf5bc-b81d-4af0-986d-7e32c6c1c582
# Created: 2024-04-12T12:12:17.520748+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1212--file-search-tool--64daf5bc-b81d-4af0-986d-7e32c6c1c582/007.py  SHA256: b8e26ef385c625b86b7d6d6f14dd1c0523bff211ec9774a7226b826bbc553b8f
import argparse
import os
import re
import glob

def search_files(directory, name_pattern=None, content_pattern=None, recursive=False, extension=None, hex_pattern=False):
    file_pattern = f"*.{extension}" if extension else "*"
    files_to_search = glob.glob(os.path.join(directory, "**" if recursive else "*", file_pattern), recursive=recursive)

    for file_path in files_to_search:
        if name_pattern and not re.search(name_pattern, os.path.basename(file_path)):
            continue

        with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
            content = file.read()

            if hex_pattern:
                for match in re.findall(r'0x[a-fA-F0-9]{40}|[a-fA-F0-9]{64}', content):
                    print(f"Hex match in {file_path}: {match}")

            if content_pattern and re.search(content_pattern, content):
                print(f"Content match in {file_path}")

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
        content_patterns = [
            r"(?:ipv6|ipv4|youtube-channel|youtube-video|onion-link|https?|street|credit-cards|emails|slack-token|rsa-private-key|openssh-private-key|dsa-private-key|ec-private-key|pgp-private-key|facebook-oauth|twitter-oauth|github-oauth|google-oauth|aws-api-key|heroku-api-key|generic-secret|bitcoin-address|bitcoin-uri|bitcoin-xpub-key|monero-address|ethereum-address|litecoin-address|bitcoin-cash-address|dash-address|ripple-address|neo-address|dogecoin-address)",
            r"[-\w.]+@([-\w]+\.)+[-\w]+",
            r"xox[p|b|o|a]-[0-9]{12}-[0-9]{12}-[0-9]{12}-[a-z0-9]{32}",
            r"AKIA[0-9A-Z]{16}",
            r"[hH][eE][rR][oO][kK][uU].*[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}",
            r"[sS][eE][cC][rR][eE][tT].*['|\"][0-9a-zA-Z]{32,45}['|\"]",
            r"[13][a-km-zA-HJ-NP-Z1-9]{25,34}",
            r"bitcoin:([13][a-km-zA-HJ-NP-Z1-9]{25,34})",
            r"(xpub[a-km-zA-HJ-NP-Z1-9]{100,108})(\?c=\d*&h=bip\d{2,3})?",
            r"^4[0-9AB][1-9A-HJ-NP-Za-km-z]{93}$",
            r"^0x[a-fA-F0-9]{40}$",
            r"^[LM3][a-km-zA-HJ-NP-Z1-9]{26,33}$",
            r"^[13][a-km-zA-HJ-NP-Z1-9]{33}$",
            r"^X[1-9A-HJ-NP-Za-km-z]{33}$",
            r"^r[0-9a-zA-Z]{33}$",
            r"^A[0-9a-zA-Z]{33}$",
            r"^D{1}[5-9A-HJ-NP-U]{1}[1-9A-HJ-NP-Za-km-z]{32}$"
        ]
        content_pattern = "|".join(f"({pattern})" for pattern in content_patterns)
        search_files(args.directory, content_pattern=content_pattern, recursive=args.recursive)
    else:
        search_files(args.directory, args.name, args.content, args.recursive, args.extension, args.hex)

if __name__ == '__main__':
    main()
