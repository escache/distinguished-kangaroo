# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Auth0 authentication for smart contracts.
# Conversation ID: 0529b739-db2c-4c17-aecd-1e8a3308d80d
# Created: 2023-05-06T07:16:29.998515+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0124--auth0-authentication-for-smart-contracts--0529b739-db2c-4c17-aecd-1e8a3308d80d/006.py  SHA256: 784304f436e3d81a63318966b6d2c46941e795d759264a1c5c2847d671eaa5dd
    def set_ens_address(self):
        ens_name = self.set_ens_input.text()
        ens_address = self.set_ens_address_input.text()
        try:
            tx_hash = self.web3.ens.set_address(ens_name, ens_address)
            self.result_output.append(f"Transaction hash: {tx_hash.hex()}")
        except Exception as e:
            self.result_output.append(f"Error setting ENS address: {str(e)}")

    def get_owner(self):
        ens_name = self.ens_input.text()
        try:
            owner = self.web3.ens.owner(ens_name)
            self.owner_result_label.setText(f"Owner: {owner}")
        except Exception as e:
            self.owner_result_label.setText(f"Error: {str(e)}")

    def get_resolver(self):
        ens_name = self.ens_input.text()
        try:
            resolver = self.web3.ens.resolver(ens_name)
            self.resolver_result_label.setText(f"Resolver: {resolver}")
        except Exception as e:
            self.resolver_result_label.setText(f"Error: {str(e)}")

    def get_ttl(self):
        ens_name = self.ens_input.text()
        try:
            ttl = self.web3.ens.get_ttl(ens_name)
            self.ttl_result_label.setText(f"TTL: {ttl}")
        except Exception as e:
            self.ttl_result_label.setText(f"Error: {str(e)}")
