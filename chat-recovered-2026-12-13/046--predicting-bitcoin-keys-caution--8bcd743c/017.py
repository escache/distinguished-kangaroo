# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/025.py  SHA256: d00c0b599a87474ef09dd8a7ecced74f5c3230997656bc5850617014fa3cc31f
from flask import Flask, render_template, request
import sqlite3

app = Flask(__name__)

@app.route('/')
def index():
    conn = sqlite3.connect('bitcoin_analysis.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM transactions')
    transactions = cursor.fetchall()
    return render_template('index.html', transactions=transactions)

@app.route('/transaction/<tx_hash>')
def transaction_details(tx_hash):
    conn = sqlite3.connect('bitcoin_analysis.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM transactions WHERE tx_hash = ?', (tx_hash,))
    transaction = cursor.fetchone()
    return render_template('transaction.html', transaction=transaction)

if __name__ == '__main__':
    app.run(debug=True)
