# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/032.py  SHA256: b65dedec17d8ed028850c164e0b546d0f7488790a452e73bce60da133f5a7ea7
import os
import re
import argparse
import concurrent.futures
import jinja2

# Initialize colorama (if needed)
# colorama.init(autoreset=True)

def clear_screen():
    """Clear the screen."""
    os.system('cls' if os.name == 'nt' else 'clear')

def print_orange_blue(text):
    """Print text in orange and blue colors."""
    print(f"\033[38;5;208m{text}\033[0m")

def print_eye():
    """Print an ASCII eyeball."""
    print("\033[38;5;208m   __ /\\ \n  ( o)  `\\ \n-- ` >   <  -- \n   /_/\\_\\_/ \033[0m")

def print_menu():
    """Print the orange and blue-themed menu."""
    clear_screen()
    print_eye()
    print_orange_blue(" enumeri")
    print("1. Search files by name")
    print("2. Search files by content")
    print("3. Search for hexadecimal strings")
    print("4. Search for links containing '/api/'")
    print("5. Search for keywords 'key=', 'key:', 'secret=', 'secret='")
    print("6. Exit")

def search_files(directory, name_pattern=None, content_pattern=None, recursive=False, extension=None, hex_pattern=False, api_links=False, keywords=None):
    results = []

    def _search_file(full_path):
        nonlocal results
        filename = os.path.basename(full_path)

        if extension and not filename.endswith(extension):
            return

        if name_pattern and not re.search(name_pattern, filename):
            return

        result = {'filename': filename, 'directory': os.path.dirname(full_path), 'extension': os.path.splitext(filename)[1]}

        if hex_pattern or api_links or keywords:
            with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                content = file.read()
                if hex_pattern:
                    for match in re.findall(r'0x[a-fA-F0-9]{40}|[a-fA-F0-9]{64}', content):
                        if is_hex_string(match):
                            result['match'] = match
                            results.append(result.copy())
                if api_links and '/api/' in content:
                    result['match'] = '/api/'
                    results.append(result.copy())
                if keywords and any(keyword in content for keyword in keywords):
                    result['match'] = ', '.join(keywords)
                    results.append(result.copy())
        else:
            results.append(result)

    with concurrent.futures.ThreadPoolExecutor() as executor:
        for root, dirs, files in os.walk(directory):
            if not recursive:
                dirs.clear()  # Prevent recursion
            executor.map(_search_file, [os.path.join(root, file) for file in files])

    return results

def is_hex_string(s):
    if s.startswith('0x'):
        return len(s) == 42 and all(c in '0123456789abcdefABCDEF' for c in s[2:])
    return len(s) == 64 and all(c in '0123456789abcdefABCDEF' for c in s)

def generate_html_report(results):
    template_loader = jinja2.FileSystemLoader(searchpath="./")
    template_env = jinja2.Environment(loader=template_loader)
    template = template_env.get_template("template.html")
    output = template.render(results=results)
    return output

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
            html_report = generate_html_report(results)
            print(html_report)
        elif choice == '2':
            results = search_files(args.directory, content_pattern=args.content, recursive=args.recursive, extension=args.extension)
            html_report = generate_html_report(results)
            print(html_report)
        elif choice == '3':
            results = search_files(args.directory, hex_pattern=args.hex, recursive=args.recursive, extension=args.extension)
            html_report = generate_html_report(results)
            print(html_report)
        elif choice == '4':
            results = search_files(args.directory, api_links=args.api_links, recursive=args.recursive, extension=args.extension)
            html_report = generate_html_report(results)
            print(html_report)
        elif choice == '5':
            results = search_files(args.directory, keywords=args.keywords, recursive=args.recursive, extension=args.extension)
            html_report = generate_html_report(results)
            print(html_report)
        elif choice == '6':
            break

if __name__ == '__main__':
    main()
