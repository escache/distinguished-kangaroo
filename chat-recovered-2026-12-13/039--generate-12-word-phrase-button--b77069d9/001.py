# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate 12-word phrase button.
# Conversation ID: b77069d9-8840-4970-8513-462c01607f8c
# Created: 2024-05-06T18:00:10.087211+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1269--generate-12-word-phrase-button--b77069d9-8840-4970-8513-462c01607f8c/001.py  SHA256: 5124f9673e0dd62aad8547d1ce50acf750bca26ea2b8b3accaf98369c3e5b818
import tkinter as tk
from tkinter import messagebox
import random

# List of possible words for the phrase
word_list = [
    "word1", "word2", "word3", "word4", "word5",
    "word6", "word7", "word8", "word9", "word10",
    "word11", "word12", "word13"  # Added an extra word for the 13th word button
]

# Function to generate a 12-word phrase
def generate_phrase():
    phrase = ' '.join(random.choices(word_list, k=12))
    return phrase

# Function to add a 13th word to the phrase
def add_word(phrase):
    new_word = random.choice(word_list)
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
