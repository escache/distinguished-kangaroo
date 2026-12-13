# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Pub. Goods: Lifecycle & Marketing
# Conversation ID: 553f47fb-2b35-4777-9ad1-dadf177a17a7
# Created: 2023-05-03T09:59:12.075513+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0121--pub-goods-lifecycle-marketing--553f47fb-2b35-4777-9ad1-dadf177a17a7/001.py  SHA256: e3cdd2a4d06f5d20eadb60176eb39624f4199fbed90df472f2c8639ea1994574
import sys
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QTextEdit
from web3 import Web3

class EthereumGUI(QWidget):
    def __init__(self):
        super().__init__()

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        self.provider_label = QLabel('Provider URL:')
        layout.addWidget(self.provider_label)

        self.provider_input = QLineEdit()
        layout.addWidget(self.provider_input)

        self.connect_button = QPushButton('Connect')
        self.connect_button.clicked.connect(self.connect_to_provider)
        layout.addWidget(self.connect_button)

        self.address_label = QLabel('Address:')
        layout.addWidget(self.address_label)

        self.address_input = QLineEdit()
        layout.addWidget(self.address_input)

        self.query_button = QPushButton('Get Balance')
        self.query_button.clicked.connect(self.get_balance)
        layout.addWidget(self.query_button)

        self.result_label = QLabel('Result:')
        layout.addWidget(self.result_label)

        self.result_output = QTextEdit()
        self.result_output.setReadOnly(True)
        layout.addWidget(self.result_output)

        self.setLayout(layout)

    def connect_to_provider(self):
        provider_url = self.provider_input.text()
        if provider_url:
            self.web3 = Web3(Web3.HTTPProvider(provider_url))
            if self.web3.isConnected():
                self.result_output.append(f"Connected to {provider_url}")
            else:
                self.result_output.append(f"Could not connect to {provider_url}")

    def get_balance(self):
        address = self.address_input.text()
        if self.web3 and self.web3.isConnected() and address:
            try:
                balance = self.web3.eth.getBalance(Web3.toChecksumAddress(address))
                balance_eth = self.web3.fromWei(balance, 'ether')
                self.result_output.append(f"Balance of address {address}: {balance_eth} ETH")
            except ValueError:
                self.result_output.append(f"Invalid address: {address}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ethereum_gui = EthereumGUI()
    ethereum_gui.show()
    sys.exit(app.exec_())
