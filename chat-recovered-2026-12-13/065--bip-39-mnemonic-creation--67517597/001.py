# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Creation
# Conversation ID: 67517597-e644-8004-b954-849acb1c69d0
# Created: 2024-12-05T09:42:48.196296+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1749--bip-39-mnemonic-creation--67517597-e644-8004-b954-849acb1c69d0/002.py  SHA256: 32686cae35aa9eaf4026f80392164ae636c29322efc4e4af67fce732e4959890
import requests
from itertools import combinations
import string

# Fetch the BIP-39 wordlist
url = "https://raw.githubusercontent.com/bitcoin/bips/master/bip-0039/english.txt"
response = requests.get(url)
bip39_words = response.text.splitlines()

# Input letters from the sentence
input_letters = "afreshdayawarmcupandendlesspossibilities"
input_letter_count = {letter: input_letters.count(letter) for letter in string.ascii_lowercase}

# Function to check if a word is valid
def is_valid_word(word, available_letters):
    letter_count = {letter: word.count(letter) for letter in word}
    return all(letter_count[letter] <= available_letters.get(letter, 0) for letter in letter_count)

# Filter BIP-39 words that can be formed from the input letters
valid_words = [
    word for word in bip39_words if is_valid_word(word, input_letter_count)
]

# Function to check if a combination of words uses all letters
def uses_all_letters(words, available_letters):
    combined_count = {letter: 0 for letter in string.ascii_lowercase}
    for word in words:
        for letter in word:
            combined_count[letter] += 1
    return all(combined_count[letter] == available_letters[letter] for letter in available_letters)

# Generate all 12-word combinations from the valid words
valid_combinations = [
    combo for combo in combinations(valid_words, 12)
    if uses_all_letters(combo, input_letter_count)
]

# Output the total number of valid combinations
print("Total valid combinations:", len(valid_combinations))

# Optionally, display the first few valid combinations
for combo in valid_combinations[:10]:  # Display the first 10 combinations
    print(combo)
