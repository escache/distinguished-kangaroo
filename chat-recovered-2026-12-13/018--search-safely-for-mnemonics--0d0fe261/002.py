# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Search Safely for Mnemonics
# Conversation ID: 0d0fe261-6714-4555-a6dd-b9ba00c6f759
# Created: 2023-08-30T05:41:59.755838+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0408--search-safely-for-mnemonics--0d0fe261-6714-4555-a6dd-b9ba00c6f759/002.py  SHA256: 8fc71874d0f444f09049c3e6c736c9a74c51c92e9a33b347124833d85bb8d05c
import os
import re

def search_for_recovery_phrases(root_dir):
    recovery_phrases = []
    word_count = 12
    
    for root, _, files in os.walk(root_dir):
        for file in files:
            file_path = os.path.join(root, file)
            with open(file_path, 'r', errors='ignore') as f:
                content = f.read()
                # Perform a pattern match to identify potential recovery phrases
                # Example pattern: 12 words separated by spaces
                pattern = r'\b[a-zA-Z]{3,}\b(\s+[a-zA-Z]{3,}){' + str(word_count - 1) + r'}'
                matches = re.findall(pattern, content)
                for match in matches:
                    recovery_phrases.append(match)
    
    return recovery_phrases

if __name__ == "__main__":
    target_directory = "C:\\"  # Replace with the appropriate path
    found_phrases = search_for_recovery_phrases(target_directory)
    
    if found_phrases:
        print("Found potential recovery phrases:")
        for phrase in found_phrases:
            print(phrase)
    else:
        print("No potential recovery phrases found.")
