# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/018.py  SHA256: 5816e13e763efe860f0900c3eefdafbd9e108e791e420492d4dccf9f46a5acb7
import os
import re
import jinja2
import argparse

def is_hex_string(s):
    if s.startswith('0x'):
        return len(s) == 42 and all(c in '0123456789abcdefABCDEF' for c in s[2:])
    return len(s) == 64 and all(c in '0123456789abcdefABCDEF' for c in s)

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

    results = search_files(args.directory, args.name, args.content, args.recursive, args.extension, args.hex, args.api_links, args.keywords)

    # Load the HTML template
    template_path = 'report_template.html'
    with open(template_path, 'r') as template_file:
        template = jinja2.Template(template_file.read())

    # Render the HTML template with the search results
    rendered_html = template.render(results=results)

    # Print or save the rendered HTML
    print(rendered_html)

if __name__ == '__main__':
    main()
