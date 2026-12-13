# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Auth0 authentication for smart contracts.
# Conversation ID: 0529b739-db2c-4c17-aecd-1e8a3308d80d
# Created: 2023-05-06T07:16:29.998515+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0124--auth0-authentication-for-smart-contracts--0529b739-db2c-4c17-aecd-1e8a3308d80d/008.py  SHA256: 88c1feb30d7e58ce722e4b5d4ee7810a211180cd4713c7dbfca663b93820fa18
    def register_ens_name(self):
        ens_name = self.register_ens_input.text()
        if not ens_name:
            self.register_result_label.setText("Error: Enter a valid ENS name")
            return

        # Check if a wallet is selected
        wallet = self.wallet_combobox.currentData()
        if not wallet:
            self.register_result_label.setText("Error: No wallet selected")
            return

        try:
            # Get the ENS registry address
            ens_registry_address = self.web3.ens.registry.address

            # Get the ENS registrar address
            ens_registrar_address = self.web3.ens.registry.resolver('eth')

            # Interact with the ENS registrar contract
            ens_registrar = self.web3.eth.contract(
                address=ens_registrar_address,
                abi=self.web3.ens.registry.get_abi('eth')
            )

            # Get the labelhash of the ENS name
            labelhash = self.web3.ens._labelhash(ens_name)

            # Check if the name is available for registration
            available = ens_registrar.functions.available(labelhash).call()
            if not available:
                self.register_result_label.setText("Error: ENS name already registered")
                return

            # Calculate the cost of registration
            rent_price = ens_registrar.functions.rentPrice(ens_name, 31536000).call()
            registration_cost = self.web3.fromWei(rent_price, 'ether')

            # Prompt user to confirm registration cost
            confirm = QMessageBox.question(
                self,
                'Confirm Registration',
                f"Registering '{ens_name}' will cost {registration_cost} ETH. Proceed?",
                QMessageBox.Yes | QMessageBox.No
            )
            if confirm == QMessageBox.No:
                return

            # Send the transaction to register the name
            tx_hash = ens_registrar.functions.register(
                labelhash,
                wallet.address,
                31536000  # Register for one year
            ).transact({'from': wallet.address, 'value': rent_price})

            self.register_result_label.setText(f"Registration submitted: {tx_hash.hex()}")
        except Exception as e:
            self.register_result_label.setText(f"Error registering ENS name: {str(e)}")
