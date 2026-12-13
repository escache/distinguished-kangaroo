# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Combine Text Files
# Conversation ID: 371c6c9f-3caf-458d-a3b5-2d8a956c8617
# Created: 2024-05-13T11:43:59.266263+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/1281--combine-text-files--371c6c9f-3caf-458d-a3b5-2d8a956c8617/002.py  SHA256: df652bcda6fa05431865dc6a105b215de33782ff5079a84ed88d87cda8f4895d
import os
import argparse

# Argument parser
parser = argparse.ArgumentParser(description='Extract text from all files in a directory and save it in one file')
parser.add_argument('--input_dir', '-i', type=str, required=True, help='Path to the input directory containing the files')
parser.add_argument('--output_file', '-o', type=str, required=True, help='Path to the output file')
args = parser.parse_args()

# Function to extract text from a file
def extract_text(file_path):
    with open(file_path, 'r') as file:
        return file.read()

# Iterate over all files in the directory
with open(args.output_file, 'w') as out_file:
    for filename in os.listdir(args.input_dir):
        file_path = os.path.join(args.input_dir, filename)
        if os.path.isfile(file_path):
            text = extract_text(file_path)
            out_file.write(text + '\n\n')
