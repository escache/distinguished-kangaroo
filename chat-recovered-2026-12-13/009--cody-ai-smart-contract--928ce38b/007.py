# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: CODY AI Smart Contract
# Conversation ID: 928ce38b-d506-4393-ae77-405612bc1967
# Created: 2023-05-07T05:26:37.511314+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0131--cody-ai-smart-contract--928ce38b-d506-4393-ae77-405612bc1967/015.py  SHA256: f27b39f4f3d37e3da600e6116dd08105d0b81fc044457d0f964cfcd7fe9534c1
    def handle_send_clicked(self):
        # Get recipient address
        recipient_address = self.recipient_address_input.text()

        # Get amount and convert to wei
        amount = float(self.amount_input.text())
        unit = self.unit_dropdown.currentText()
        amount_wei = self.web3.toWei(amount, unit)

        # Get current account
        current_account = self.account_dropdown.currentText()

        # Build transaction object
        transaction = {
            'from': current_account,
            'to': recipient_address,
            'value': amount_wei,
            'gas': 2000000,
            'gasPrice': self.web3.toWei(50, 'gwei')
        }

        # Sign and send transaction
        signed_txn = self.web3.eth.account.sign_transaction(transaction, private_key=self.private_key)
        txn_hash = self.web3.eth.send_raw_transaction(signed_txn.rawTransaction)

        # Wait for transaction to be mined
        receipt = None
        while not receipt:
            try:
                receipt = self.web3.eth.get_transaction_receipt(txn_hash)
            except:
                pass

        # Update send status label and clear input fields
        self.send_status_label.setText('Transaction sent! Txn hash: ' + str(txn_hash.hex()))
        self.recipient_address_input.setText('')
        self.amount_input.setText('')

        # Update transaction history
        self.update_transactions_textedit()

    def update_transactions_textedit(self):
        current_account = self.account_dropdown.currentText()
        transactions = self.web3.eth.get_transaction_receipts(current_account)

        transactions_text = ''
        for txn in transactions:
            txn_hash = txn.transactionHash.hex()
            block_number = txn.blockNumber
            gas_used = txn.gasUsed
            status = txn.status

            transactions_text += f'Transaction hash: {txn_hash}\n'
            transactions_text += f'Block number: {block_number}\n'
            transactions_text += f'Gas used: {gas_used}\n'
            transactions_text += f'Status: {status}\n\n'

        self.transactions_textedit.setText(transactions_text)

if __name__ == '__main__':
    app = QApplication([])
    wallet_window = WalletWindow('http://127.0.0.1:8545')
    wallet_window.show()
    app.exec_()
