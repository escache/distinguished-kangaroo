# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Pub. Goods: Lifecycle & Marketing
# Conversation ID: 553f47fb-2b35-4777-9ad1-dadf177a17a7
# Created: 2023-05-03T09:59:12.075513+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0121--pub-goods-lifecycle-marketing--553f47fb-2b35-4777-9ad1-dadf177a17a7/003.py  SHA256: a4b7e8e1ecc16244d93987897fa9418df76342d3e1fa4f8b97e3679c549a117b
import sys
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QTextEdit, QComboBox
from web3 import Web3
from web3.middleware import geth_poa_middleware
from eth_account import Account
from bip32utils import BIP32Key, BIP32_HARDEN
from mnemonic import Mnemonic

class EthereumGUI(QWidget):
    # ... (previous code)

    def init_ui(self):
        layout = QVBoxLayout()

        # ... (previous code)

        self.wallet_label = QLabel('Select Wallet:')
        layout.addWidget(self.wallet_label)

        self.wallet_combobox = QComboBox()
        layout.addWidget(self.wallet_combobox)

        self.private_key_label = QLabel('Import Private Key:')
        layout.addWidget(self.private_key_label)

        self.private_key_input = QLineEdit()
        layout.addWidget(self.private_key_input)

        self.import_private_key_button = QPushButton('Import Wallet')
        self.import_private_key_button.clicked.connect(self.import_wallet_private_key)
        layout.addWidget(self.import_private_key_button)

        self.mnemonic_label = QLabel('Import Mnemonic Phrase:')
        layout.addWidget(self.mnemonic_label)

        self.mnemonic_input = QLineEdit()
        layout.addWidget(self.mnemonic_input)

        self.import_mnemonic_button = QPushButton('Import Wallet')
        self.import_mnemonic_button.clicked.connect(self.import_wallet_mnemonic)
        layout.addWidget(self.import_mnemonic_button)

        # ... (previous code)

    # ... (previous code)

    def import_wallet_private_key(self):
        private_key = self.private_key_input.text()
        if private_key:
            try:
                account = Account.from_key(private_key)
                self.wallet_combobox.addItem(account.address, account)
                self.private_key_input.clear()
                self.result_output.append(f"Wallet imported: {account.address}")
            except Exception as e:
                self.result_output.append(f"Error importing wallet: {str(e)}")

    def import_wallet_mnemonic(self):
        mnemonic_phrase = self.mnemonic_input.text()
        if mnemonic_phrase:
            try:
                mnemonic = Mnemonic("english")
                if mnemonic.check(mnemonic_phrase):
                    seed = mnemonic.to_seed(mnemonic_phrase)
                    bip32_root_key = BIP32Key.fromEntropy(seed)
                    bip32_child_key = bip32_root_key.ChildKey(44 + BIP32_HARDEN)\
                        .ChildKey(60 + BIP32_HARDEN)\
                        .ChildKey(0 + BIP32_HARDEN)\
                        .ChildKey(0)\
                        .ChildKey(0)
                    account = Account.from_key(bip32_child_key.WalletImportFormat())
                    self.wallet_combobox.addItem(account.address, account)
                    self.mnemonic_input.clear()
                    self.result_output.append(f"Wallet imported: {account.address}")
                else:
                    self.result_output.append("Invalid mnemonic phrase.")
            except Exception as e:
                self.result_output.append(f"Error importing wallet: {str(e)}")

# ... (previous code)
