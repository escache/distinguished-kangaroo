# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: CODY AI Smart Contract
# Conversation ID: 928ce38b-d506-4393-ae77-405612bc1967
# Created: 2023-05-07T05:26:37.511314+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0131--cody-ai-smart-contract--928ce38b-d506-4393-ae77-405612bc1967/018.py  SHA256: 2c783092b29e90cc985f671934986f4f422207ddc023949961d5ff4211714b22
def update_account_dropdown(self):
    """
    Update the account dropdown with the available accounts on the connected node.
    """
    self.account_dropdown.clear()
    accounts = self.web3.eth.accounts
    self.account_dropdown.addItems(accounts)

def handle_account_changed(self, account):
    """
    Update the balance label and transaction history textedit when the account dropdown selection changes.
    """
    balance = self.web3.eth.get_balance(account)
    balance_eth = self.web3.fromWei(balance, 'ether')
    self.balance_label.setText(str(balance_eth))

    self.update_transactions_textedit()

def handle_send_clicked(self):
    """
    Send Ether to the specified recipient address.
    """
    # Get the sender account and validate it
    sender_account = self.account_dropdown.currentText()
    if not sender_account:
        self.send_status_label.setText('Please select a sender account')
        return

    # Get the recipient address and validate it
    recipient_address = self.recipient_address_input.text()
    if not recipient_address:
        self.send_status_label.setText('Please enter a recipient address')
        return

    # Get the amount and unit
    amount = self.amount_input.text()
    if not amount:
        self.send_status_label.setText('Please enter an amount')
        return
    unit = self.unit_dropdown.currentText()

    # Convert the amount to wei
    if unit == 'ether':
        amount_wei = self.web3.toWei(amount, 'ether')
    elif unit == 'gwei':
        amount_wei = self.web3.toWei(amount, 'gwei')
    else:
        amount_wei = int(amount)

    # Send the transaction
    try:
        tx_hash = self.web3.eth.send_transaction({
            'from': sender_account,
            'to': recipient_address,
            'value': amount_wei
        })
        self.send_status_label.setText('Transaction sent: ' + str(tx_hash.hex()))
        self.update_transactions_textedit()
    except Exception as e:
        self.send_status_label.setText('Error sending transaction: ' + str(e))

def update_transactions_textedit(self):
    """
    Update the transaction history textedit with the last 10 transactions of the selected account.
    """
    account = self.account_dropdown.currentText()
    if not account:
        return

    transactions = self.web3.eth.get_transaction_receipt(account, 'latest', 10)
    transactions_formatted = ''
    for tx in transactions:
        tx_hash = tx['transactionHash'].hex()
        tx_value_eth = self.web3.fromWei(tx['value'], 'ether')
        tx_gas_price_gwei = self.web3.fromWei(tx['gasPrice'], 'gwei')
        tx_gas_used = tx['gasUsed']
        tx_status = 'Success' if tx['status'] else 'Failed'
        tx_formatted = f'Transaction Hash: {tx_hash}\nValue: {tx_value_eth} ETH\nGas Price: {tx_gas_price_gwei} Gwei\nGas Used: {tx_gas_used}\nStatus: {tx_status}\n\n'
        transactions_formatted += tx_formatted
    self.transactions_textedit.setText(transactions_formatted)
