# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate 12-word phrase button.
# Conversation ID: b77069d9-8840-4970-8513-462c01607f8c
# Created: 2024-05-06T18:00:10.087211+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1269--generate-12-word-phrase-button--b77069d9-8840-4970-8513-462c01607f8c/003.py  SHA256: 21d8a6cf5261682357572936a7f4c51b286c5f24e0748b3266fcc881e96d126d
import tkinter as tk
from tkinter import messagebox
import random
from bip_utils import Bip39MnemonicGenerator, Bip39WordsNum

class PhraseGeneratorApp:
    def __init__(self, master):
        self.master = master
        master.title("BIP-39 Phrase Generator")

        self.label = tk.Label(master, text="Click the button to generate a 12-word BIP-39 phrase:")
        self.label.pack(pady=10)

        self.generate_button = tk.Button(master, text="Generate 12-word Phrase", command=self.generate_phrase)
        self.generate_button.pack(pady=5)

        self.add_word_button = tk.Button(master, text="Add 13th Word", command=self.add_word)
        self.add_word_button.pack(pady=5)

    def generate_phrase(self):
        phrase = ' '.join(Bip39MnemonicGenerator.FromWordsNumber(Bip39WordsNum.WORDS_NUM_12))
        messagebox.showinfo("12-word Phrase", phrase)

    def add_word(self):
        phrase = ' '.join(Bip39MnemonicGenerator.FromWordsNumber(Bip39WordsNum.WORDS_NUM_12))
        new_word = random.choice(Bip39WordsNum.WORD_LIST)
        phrase += ' ' + new_word
        messagebox.showinfo("13-word Phrase", phrase)

root = tk.Tk()
app = PhraseGeneratorApp(root)
root.mainloop()
