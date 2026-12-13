# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate 12-word phrase button.
# Conversation ID: b77069d9-8840-4970-8513-462c01607f8c
# Created: 2024-05-06T18:00:10.087211+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1269--generate-12-word-phrase-button--b77069d9-8840-4970-8513-462c01607f8c/006.py  SHA256: 46d64f69d2e820f4bf204753e7e4a197c3cf2be7fef60d8920b2d75adccb197a
import tkinter as tk
from tkinter import messagebox
import random
from bip_utils import Bip39MnemonicGenerator, Bip39WordsNum

class PhraseGeneratorApp:
    def __init__(self, master):
        self.master = master
        master.title("BIP-39 Phrase Generator")

        self.label = tk.Label(master, text="Generated Phrase:")
        self.label.pack(pady=10)

        self.phrase_var = tk.StringVar()
        self.phrase_label = tk.Label(master, textvariable=self.phrase_var)
        self.phrase_label.pack()

        self.generate_button = tk.Button(master, text="Generate 12-word Phrase", command=lambda: self.generate_phrase(Bip39WordsNum.WORDS_NUM_12))
        self.generate_button.pack(pady=5)

        self.custom_word_entry = tk.Entry(master)
        self.custom_word_entry.pack(pady=5)

        self.add_word_button = tk.Button(master, text="Add Custom Word", command=self.add_custom_word)
        self.add_word_button.pack(pady=5)

    def generate_phrase(self, num_words):
        phrase = ' '.join(Bip39MnemonicGenerator.FromWordsNumber(num_words))
        self.phrase_var.set(phrase)

    def add_custom_word(self):
        custom_word = self.custom_word_entry.get().strip()
        if custom_word:
            phrase = self.phrase_var.get()
            phrase += ' ' + custom_word
            self.phrase_var.set(phrase)
        else:
            messagebox.showerror("Error", "Please enter a custom word.")

root = tk.Tk()
app = PhraseGeneratorApp(root)
root.mainloop()
