# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/014.py  SHA256: fb1057e057d019d19f12d44a992131d30b305b502ba067c2d6daf328c76a95f2
   import jinja2

   def search_files(directory, name_pattern=None, content_pattern=None, recursive=False, extension=None, hex_pattern=False):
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
                               results.append({'filename': full_path, 'match': match})
                   continue  # Skip content search if hex pattern search is enabled

               if content_pattern:
                   with open(full_path, 'r', encoding='utf-8', errors='ignore') as file:
                       if re.search(content_pattern, file.read()):
                           results.append({'filename': full_path, 'match': content_pattern})

       return results

   def main():
       # Parse arguments and search files
       args = ...

       # Search files and get results
       results = search_files(...)

       # Load the HTML template
       with open('report_template.html', 'r') as template_file:
           template = jinja2.Template(template_file.read())

       # Render the HTML template with the results
       rendered_html = template.render(results=results)

       # Print or save the rendered HTML
       print(rendered_html)

   if __name__ == '__main__':
       main()
   
