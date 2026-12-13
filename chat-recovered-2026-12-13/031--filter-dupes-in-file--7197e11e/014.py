# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/025.py  SHA256: c2edb0570a6417689a095689320fb8f450f5d299a272cb4370a480c5500f8403
import colorama
from colorama import Fore, Style
import os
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
    print_neon("File Search CLI Menu")
    print("1. Search files by name")
    print("2. Search files by content")
    print("3. Search for hexadecimal strings")
    print("4. Search for links containing '/api/'")
    print("5. Search for keywords 'key=', 'key:', 'secret=', 'secret='")
    print("6. Exit")

def search_files_by_name(directory, name_pattern):
    """Search files by name."""
    print(f"Searching files in {directory} with name pattern: {name_pattern}")

def search_files_by_content(directory, content_pattern):
    """Search files by content."""
    print(f"Searching files in {directory} with content pattern: {content_pattern}")

def search_hexadecimal_strings(directory):
    """Search for hexadecimal strings."""
    print(f"Searching for hexadecimal strings in {directory}")

def search_api_links(directory):
    """Search for links containing '/api/'."""
    print(f"Searching for links containing '/api/' in {directory}")

def search_keywords(directory):
    """Search for keywords 'key=', 'key:', 'secret=', 'secret='."""
    print(f"Searching for keywords in {directory}")

def main():
    parser = argparse.ArgumentParser(description='File Search CLI Menu')
    parser.add_argument('directory', help='Directory to search in')
    parser.add_argument('-n', '--name', help='Regex pattern to match file names')
    parser.add_argument('-c', '--content', help='Regex pattern to search inside file content')
    parser.add_argument('-x', '--hex', action='store_true', help='Search for 64 character hex strings or 42 character strings with 0x prefix')
    parser.add_argument('--api-links', action='store_true', help='Search for links that contain "/api/"')
    parser.add_argument('--keywords', action='store_true', help='Search for specific keywords in files')
    args = parser.parse_args()

    while True:
        print_menu()
        choice = input("Enter your choice: ")

        if choice == '1':
            if args.name:
                search_files_by_name(args.directory, args.name)
            else:
                print("Error: You must specify a name pattern.")
        elif choice == '2':
            if args.content:
                search_files_by_content(args.directory, args.content)
            else:
                print("Error: You must specify a content pattern.")
        elif choice == '3':
            search_hexadecimal_strings(args.directory)
        elif choice == '4':
            search_api_links(args.directory)
        elif choice == '5':
            search_keywords(args.directory)
        elif choice == '6':
            print("Exiting...")
            break
        else:
            input("Invalid choice. Press Enter to continue...")

if __name__ == "__main__":
    main()
