# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Combine Text Files
# Conversation ID: 371c6c9f-3caf-458d-a3b5-2d8a956c8617
# Created: 2024-05-13T11:43:59.266263+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/1281--combine-text-files--371c6c9f-3caf-458d-a3b5-2d8a956c8617/001.py  SHA256: d9bcaf039f25a2f1f1dc0cd289ca6afd1cf5cad35861318e5615f1e457f1e8de
import os

# Directory containing the files
directory = 'path/to/your/directory'

# Output file
output_file = 'path/to/output/file.txt'

# Function to extract text from a file
def extract_text(file_path):
    with open(file_path, 'r') as file:
        return file.read()

# Iterate over all files in the directory
with open(output_file, 'w') as out_file:
    for filename in os.listdir(directory):
        file_path = os.path.join(directory, filename)
        if os.path.isfile(file_path):
            text = extract_text(file_path)
            out_file.write(text + '\n\n')
