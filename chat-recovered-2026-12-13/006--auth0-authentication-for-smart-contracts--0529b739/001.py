# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Auth0 authentication for smart contracts.
# Conversation ID: 0529b739-db2c-4c17-aecd-1e8a3308d80d
# Created: 2023-05-06T07:16:29.998515+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0124--auth0-authentication-for-smart-contracts--0529b739-db2c-4c17-aecd-1e8a3308d80d/002.py  SHA256: f3236f13f45d309128ecfa50200d57811814a27e3626150da1a20848cc48a98f
import sys
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLineEdit, QLabel, QPushButton
from web3 import Web3


class ENSResolverApp(QWidget):
    def __init__(self):
        super().__init__()

        # Configure Web3
        self.web3 = Web3(Web3.HTTPProvider("https://mainnet.infura.io/v3/YOUR-INFURA-API-KEY"))

        # Configure UI
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        self.ens_input = QLineEdit(self)
        layout.addWidget(self.ens_input)

        self.resolve_button = QPushButton('Resolve ENS', self)
        self.resolve_button.clicked.connect(self.resolve_ens)
        layout.addWidget(self.resolve_button)

        self.result_label = QLabel(self)
        layout.addWidget(self.result_label)

        self.setLayout(layout)

    def resolve_ens(self):
        ens_name = self.ens_input.text()
        try:
            address = self.web3.ens.address(ens_name)
            if address:
                self.result_label.setText(f"Address: {address}")
            else:
                self.result_label.setText("No address found for given ENS name")
        except Exception as e:
            self.result_label.setText(f"Error: {str(e)}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = ENSResolverApp()
    ex.show()
    sys.exit(app.exec_())
