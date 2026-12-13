# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Auth0 authentication for smart contracts.
# Conversation ID: 0529b739-db2c-4c17-aecd-1e8a3308d80d
# Created: 2023-05-06T07:16:29.998515+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0124--auth0-authentication-for-smart-contracts--0529b739-db2c-4c17-aecd-1e8a3308d80d/017.py  SHA256: 58d1e2731bb78c12748a78fe98a0d766d1eb5827881b3069f2e8986667fba89d
class EthereumGUI(QWidget):
    def __init__(self):
        super().__init__()

        self.web3 = None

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
        else:
            self.result_output.append("Please enter a provider URL.")

    def get_balance(self):
        if self.web3 and self.web3.isConnected():
            address = self.address_input.text()
            if address:
                try:
                    balance = self.web3.eth.getBalance(address)
                    balance_eth = self.web3.fromWei(balance, 'ether')
                    self.result_output.append(f"Balance of address {address}: {balance_eth} ETH")
                except Exception as e:
                    self.result_output.append(f"Error getting balance: {str(e)}")
            else:
                self.result_output.append("Please enter an address.")
        else:
            self.result_output.append("Please connect to a provider first.")
