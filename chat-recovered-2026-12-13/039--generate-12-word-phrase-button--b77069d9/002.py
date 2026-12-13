# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate 12-word phrase button.
# Conversation ID: b77069d9-8840-4970-8513-462c01607f8c
# Created: 2024-05-06T18:00:10.087211+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1269--generate-12-word-phrase-button--b77069d9-8840-4970-8513-462c01607f8c/002.py  SHA256: e624ad23fdc5c0d34e3ba4baab0d394ee05f4a6b2b8765adefe26074d34aae77
import tkinter as tk
from tkinter import messagebox
import random
from bip_utils import Bip39MnemonicGenerator, Bip39WordsNum

# Function to generate a 12-word phrase
def generate_phrase():
    phrase = ' '.join(Bip39MnemonicGenerator.FromWordsNumber(Bip39WordsNum.WORDS_NUM_12))
    return phrase

# Function to add a 13th word to the phrase
def add_word(phrase):
    new_word = random.choice(Bip39WordsNum.WORD_LIST)
    phrase += ' ' + new_word
    return phrase

# Function to handle button click
def button_click():
    phrase = generate_phrase()
    messagebox.showinfo("12-word Phrase", phrase)

def add_word_click():
    phrase = generate_phrase()
    phrase = add_word(phrase)
    messagebox.showinfo("13-word Phrase", phrase)

# Create the main window
root = tk.Tk()
root.title("12-word Phrase Generator")

# Create and add buttons to the window
generate_button = tk.Button(root, text="Generate 12-word Phrase", command=button_click)
generate_button.pack(pady=20)

add_word_button = tk.Button(root, text="Add 13th Word", command=add_word_click)
add_word_button.pack(pady=10)

# Start the GUI event loop
root.mainloop()
