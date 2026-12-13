# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Search Safely for Mnemonics
# Conversation ID: 0d0fe261-6714-4555-a6dd-b9ba00c6f759
# Created: 2023-08-30T05:41:59.755838+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0408--search-safely-for-mnemonics--0d0fe261-6714-4555-a6dd-b9ba00c6f759/005.py  SHA256: fe09ab5f37f5859342213843dc87ab5dbd8f0b8a7d696a8458d85ca586784836
import os
import re
import sys

def search_for_recovery_phrases(root_dir, word_list):
    recovery_phrases = []
    word_count = 12
    total_files = sum(len(files) for _, _, files in os.walk(root_dir))
    current_file_index = 0
    
    for root, _, files in os.walk(root_dir):
        for file in files:
            current_file_index += 1
            file_path = os.path.join(root, file)
            print(f"Searching in file {current_file_index}/{total_files}: {file_path}", end="\r")
            sys.stdout.flush()
            
            with open(file_path, 'r', errors='ignore') as f:
                content = f.read()
                for word in word_list:
                    # Generate a pattern with the provided word list
                    pattern = r'\b' + word + r'\b(\s+' + word + r'){'+ str(word_count - 1) + r'}'
                    matches = re.findall(pattern, content)
                    for match in matches:
                        recovery_phrases.append((match, file_path))
    
    return recovery_phrases

if __name__ == "__main__":
    target_directory = "C:\\"  # Replace with the appropriate path
    word_list_file = "word_list.txt"  # File containing the list of words
    
    with open(word_list_file, 'r') as word_file:
        word_list = [word.strip() for word in word_file.readlines()]
    
    found_phrases = search_for_recovery_phrases(target_directory, word_list)
    
    if found_phrases:
        print("\nFound potential recovery phrases:")
        for phrase, file_path in found_phrases:
            print(f"Recovery phrase: {phrase}\nFound in: {file_path}\n")
    else:
        print("\nNo potential recovery phrases found.")
