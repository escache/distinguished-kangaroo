# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/012.py  SHA256: 10e9840be74f1af568c44c8f5d8dc6165c5f680fc8d3c1122b2488eb7de2d594
import argparse
import os
import re
import logging

def is_hex_string(s):
    if s.startswith('0x'):
        return len(s) == 42 and all(c in '0123456789abcdefABCDEF' for c in s[2:])
    return len(s) == 64 and all(c in '0123456789abcdefABCDEF' for c in s)

def search_files(directory, name_pattern=None, content_pattern=None, recursive=False, extension=None, hex_pattern=False):
    name_regex = re.compile(name_pattern) if name_pattern else None
    content_regex = re.compile(content_pattern) if content_pattern else None

    for root, dirs, files in os.walk(directory):
        if not recursive:
            dirs.clear()  # Prevent recursion

        for filename in files:
            if extension and not filename.endswith(extension):
                continue

            if name_regex and not name_regex.search(filename):
                continue

            full_path = os.path.join(root, filename)
            logging.info(f"Matching filename: {full_path}")

            if hex_pattern:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    content = file.read()
                    for match in re.findall(r'0x[a-fA-F0-9]{40}|[a-fA-F0-9]{64}', content):
                        if is_hex_string(match):
                            logging.info(f"Hex match in {full_path}: {match}")
                continue  # Skip content search if hex pattern search is enabled

            if content_regex:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    if content_regex.search(file.read()):
                        logging.info(f"Matching content in {full_path}")

def main():
    parser = argparse.ArgumentParser(description='Search for files in a directory.')
    parser.add_argument('directory', help='Directory to search in')
    parser.add_argument('-n', '--name', help='Regex pattern to match file names')
    parser.add_argument('-c', '--content', help='Regex pattern to search inside file content')
    parser.add_argument('-r', '--recursive', action='store_true', help='Search recursively in subdirectories')
    parser.add_argument('-e', '--extension', help='File extension to filter by')
    parser.add_argument('-x', '--hex', action='store_true', help='Search for 64 character hex strings or 42 character strings with 0x prefix')
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    search_files(args.directory, args.name, args.content, args.recursive, args.extension, args.hex)

if __name__ == '__main__':
    main()
