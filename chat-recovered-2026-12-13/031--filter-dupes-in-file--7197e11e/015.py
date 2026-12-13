# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/026.py  SHA256: 94b3a653b84e13b93a06cff2bb82eb86bce287f78362fd9762543c31dc152f9d
import colorama
from colorama import Fore, Back, Style
import os
import re
import jinja2
import argparse

# Initialize colorama
colorama.init(autoreset=True)

def clear_screen():
    """Clear the screen."""
    os.system('cls' if os.name == 'nt' else 'clear')

def print_neon(text):
    """Print text in neon colors."""
    print(f"{Fore.GREEN}{text}{Style.RESET_ALL}")

def print_menu():
    """Print the neon-themed menu."""
    clear_screen()
    print(Back.BLACK + Fore.GREEN + Style.BRIGHT + """
  ____ _     _     _           _        __        __         _     _ _             
 / ___| |__ (_)_ _| |_ ___  __| | ___   \ \      / /__  _ __| | __| | | ___ _ __  
| |   | '_ \| | '__| __/ _ \/ _` |/ _ \   \ \ /\ / / _ \| '__| |/ _` | |/ _ \ '__| 
| |___| | | | | |  | ||  __/ (_| |  __/    \ V  V / (_) | |  | | (_| | |  __/ |    
 \____|_| |_|_|_|   \__\___|\__,_|\___|     \_/\_/ \___/|_|  |_|\__,_|_|\___|_|    

""")
    print("1. Search files by name")
    print("2. Search files by content")
    print("3. Search for hexadecimal strings")
    print("4. Search for links containing '/api/'")
    print("5. Search for keywords 'key=', 'key:', 'secret=', 'secret='")
    print("6. Exit")

def search_files(directory, name_pattern=None, content_pattern=None, recursive=False, extension=None, hex_pattern=False, api_links=False, keywords=None):
    results = []

    for root, dirs, files in os.walk(directory):
        if not recursive:
            dirs.clear()  # Prevent recursion

        for filename in files:
            if extension and not filename.endswith(extension):
                continue

            if name_pattern and not re.search(name_pattern, filename):
                continue

            full_path = os.path.join(root, filename)

            if hex_pattern:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    content = file.read()
                    for match in re.findall(r'0x[a-fA-F0-9]{40}|[a-fA-F0-9]{64}', content):
                        if is_hex_string(match):
                            results.append({'filename': filename, 'match': match, 'directory': root, 'extension': os.path.splitext(filename)[1]})
                continue  # Skip content search if hex pattern search is enabled

            if content_pattern:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    if re.search(content_pattern, file.read()):
                        results.append({'filename': filename, 'match': content_pattern, 'directory': root, 'extension': os.path.splitext(filename)[1]})

            if api_links:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    content = file.read()
                    if '/api/' in content:
                        results.append({'filename': filename, 'match': '/api/', 'directory': root, 'extension': os.path.splitext(filename)[1]})

            if keywords:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                    content = file.read()
                    if any(keyword in content for keyword in keywords):
                        results.append({'filename': filename, 'match': ', '.join(keywords), 'directory': root, 'extension': os.path.splitext(filename)[1]})

    return results

def main():
    parser = argparse.ArgumentParser(description='Search for files in a directory.')
    parser.add_argument('directory', help='Directory to search in')
    parser.add_argument('-n', '--name', help='Regex pattern to match file names')
    parser.add_argument('-c', '--content', help='Regex pattern to search inside file content')
    parser.add_argument('-r', '--recursive', action='store_true', help='Search recursively in subdirectories')
    parser.add_argument('-e', '--extension', help='File extension to filter by')
    parser.add_argument('-x', '--hex', action='store_true', help='Search for 64 character hex strings or 42 character strings with 0x prefix')
    parser.add_argument('--api-links', action='store_true', help='Search for links that contain "/api/"')
    parser.add_argument('--keywords', nargs='+', help='Search for specific keywords in files')
    args = parser.parse_args()

    while True:
        print_menu()
        choice = input("Enter your choice: ")

        if choice == '1':
            results = search_files(args.directory, name_pattern=args.name, recursive=args.recursive, extension=args.extension)
            for result in results:
                print(result)
        elif choice == '2':
            results = search_files(args.directory, content_pattern=args.content, recursive=args.recursive, extension=args.extension)
            for result in results:
                print(result)
        elif choice == '3':
            results = search_files(args.directory, hex_pattern=args.hex, recursive=args.recursive, extension=args.extension)
            for result in results:
                print(result)
        elif choice == '4':
            results = search_files(args.directory, api_links=args.api_links, recursive=args.recursive, extension=args.extension)
            for result in results:
                print(result)
        elif choice == '5':
            results = search_files(args.directory, keywords=args.keywords, recursive=args.recursive, extension=args.extension)
            for result in results:
                print(result)
        elif choice == '6':
            print("Exiting...")
            break
        else:
            input("Invalid choice. Press Enter to continue...")

if __name__ == "__main__":
    main()
