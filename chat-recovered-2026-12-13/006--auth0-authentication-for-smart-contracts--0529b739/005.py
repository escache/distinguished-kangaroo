# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Auth0 authentication for smart contracts.
# Conversation ID: 0529b739-db2c-4c17-aecd-1e8a3308d80d
# Created: 2023-05-06T07:16:29.998515+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0124--auth0-authentication-for-smart-contracts--0529b739-db2c-4c17-aecd-1e8a3308d80d/014.py  SHA256: b5aecc8d88c1d7ecbe802ead49048bbb41c07e4a548bfabb69061db670e0a140
import sys
from PyQt5.QtWidgets import (QApplication, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout, QWidget, QMessageBox)
from web3 import Web3
from web3.middleware import geth_poa_middleware


class ENSResolverApp(QWidget):
    def __init__(self):
        super().__init__()

        # Configure Web3
        self.web3 = Web3(Web3.HTTPProvider("https://mainnet.infura.io/v3/dd3b8f82e0d54fad99a152c3cf738f49"))
        self.ens = self.web3.eth.ens

        # Configure UI
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        self.ens_input = QLineEdit(self)
        layout.addWidget(self.ens_input)

        self.resolve_button = QPushButton('Resolve ENS', self)
        self.resolve_button.clicked.connect(self.resolve_ens)
        layout.addWidget(self.resolve_button)

        self.owner_result_label = QLabel(self)
        layout.addWidget(self.owner_result_label)

        self.resolver_result_label = QLabel(self)
        layout.addWidget(self.resolver_result_label)

        self.ttl_result_label = QLabel(self)
        layout.addWidget(self.ttl_result_label)

        self.setLayout(layout)

    def resolve_ens(self):
        ens_name = self.ens_input.text()
        try:
            owner = self.ens.owner(ens_name)
            self.owner_result_label.setText(f"Owner: {owner}")
        except Exception as e:
            self.owner_result_label.setText(f"Error: {str(e)}")

        try:
            resolver = self.ens.resolver(ens_name)
            self.resolver_result_label.setText(f"Resolver: {resolver}")
        except Exception as e:
            self.resolver_result_label.setText(f"Error: {str(e)}")

        try:
            ttl = self.ens.ttl(ens_name)
            self.ttl_result_label.setText(f"TTL: {ttl}")
        except Exception as e:
            self.ttl_result_label.setText(f"Error: {str(e)}")


if __name__ == '__main__':
    app = QApplication(sys.argv)

    ens_resolver_app = ENSResolverApp()
    ens_resolver_app.setWindowTitle('ENS Resolver')
    ens_resolver_app.show()

    sys.exit(app.exec_())
