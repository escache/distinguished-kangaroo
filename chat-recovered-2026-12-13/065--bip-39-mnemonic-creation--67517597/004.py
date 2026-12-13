# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Creation
# Conversation ID: 67517597-e644-8004-b954-849acb1c69d0
# Created: 2024-12-05T09:42:48.196296+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1749--bip-39-mnemonic-creation--67517597-e644-8004-b954-849acb1c69d0/005.py  SHA256: bca611af19277600b369750c52d75e7785d952076ceb920de1c1ca120c31504d
import requests
from itertools import combinations
import string

# Fetch BIP-39 wordlist
url = "https://raw.githubusercontent.com/bitcoin/bips/master/bip-0039/english.txt"
response = requests.get(url)
bip39_words = response.text.splitlines()

# Input letters
input_letters = "goodmorningatendermomentwheretheworldandsoulreconnect"
input_letter_count = {letter: input_letters.count(letter) for letter in string.ascii_lowercase}

# Function to check if a word is valid
def is_valid_word(word, available_letters):
    letter_count = {letter: word.count(letter) for letter in word}
    return all(letter_count[letter] <= available_letters.get(letter, 0) for letter in letter_count)

# Filter words
valid_words = [word for word in bip39_words if is_valid_word(word, input_letter_count)]

# Check if a combination uses all letters
def uses_all_letters(words, available_letters):
    combined_count = {letter: 0 for letter in string.ascii_lowercase}
    for word in words:
        for letter in word:
            combined_count[letter] += 1
    return all(combined_count[letter] == available_letters[letter] for letter in available_letters)

# File to save results
output_file = "valid_combinations.txt"

# Generate combinations with progress tracking
first_valid_combination = None
total_combinations = len(list(combinations(valid_words, 12)))  # Total number of combinations
print(f"Total combinations to check: {total_combinations}")

counter = 0
with open(output_file, "w") as file:
    for combo in combinations(valid_words, 12):
        counter += 1
        if counter % 10000 == 0:  # Print progress every 10,000 iterations
            print(f"Checked {counter} combinations...")
        if uses_all_letters(combo, input_letter_count):
            first_valid_combination = combo
            file.write(" ".join(combo) + "\n")  # Save valid combination to file
            break

# Output the result
if first_valid_combination:
    print("First valid combination found and saved to file:", first_valid_combination)
else:
    print("No valid combination found.")
