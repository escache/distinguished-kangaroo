# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Auth0 authentication for smart contracts.
# Conversation ID: 0529b739-db2c-4c17-aecd-1e8a3308d80d
# Created: 2023-05-06T07:16:29.998515+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0124--auth0-authentication-for-smart-contracts--0529b739-db2c-4c17-aecd-1e8a3308d80d/018.py  SHA256: 0abb841263bf1ec1071682fc9eab4f047680ba9495179b1e6f93ba4d1582e4ac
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
        self.connect_button.clicked.connect(self.connect_to_provider)  # <-- Connect to method
        layout.addWidget(self.connect_button)

        # ...

    def connect_to_provider(self):
        provider_url = self.provider_input.text()
        if provider_url:
            # Connect to the provider
            self.web3 = Web3(Web3.HTTPProvider(provider_url))
            self.web3.middleware_onion.inject(geth_poa_middleware, layer=0)

            # Check connection status
            if self.web3.isConnected():
                self.result_output.append(f"Connected to {provider_url}")
            else:
                self.result_output.append(f"Could not connect to {provider_url}")
        else:
            self.result_output.append("Please enter a valid provider URL")
