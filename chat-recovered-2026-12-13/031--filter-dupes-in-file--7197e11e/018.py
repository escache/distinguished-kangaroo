# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/030.py  SHA256: 62f9e9db4d1a8aeb959fb1bcc0be3c3c7309c09facd507cf9fa5d30267d96a67
import jinja2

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

def generate_html_report(results):
    template_loader = jinja2.FileSystemLoader(searchpath="./")
    template_env = jinja2.Environment(loader=template_loader)
    template = template_env.get_template("template.html")
    output = template.render(results=results)
    return output

def main():
    # Parse command line arguments...

    while True:
        print_menu()
        choice = input("Enter your choice: ")

        if choice == '1':
            results = search_files(args.directory, name_pattern=args.name, recursive=args.recursive, extension=args.extension)
            html_report = generate_html_report(results)
            print(html_report)
        # Other menu options...

if __name__ == '__main__':
    main()
