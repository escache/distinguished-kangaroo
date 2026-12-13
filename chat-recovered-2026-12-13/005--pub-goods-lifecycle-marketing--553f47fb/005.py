# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Pub. Goods: Lifecycle & Marketing
# Conversation ID: 553f47fb-2b35-4777-9ad1-dadf177a17a7
# Created: 2023-05-03T09:59:12.075513+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0121--pub-goods-lifecycle-marketing--553f47fb-2b35-4777-9ad1-dadf177a17a7/006.py  SHA256: b815266c2b5136479f29b7e3040e5a087267ecdb72bc11b139671aee47bd0e05
# ... (other imports)
from web3.auto.infura import w3

class EthereumGUI(QWidget):
    # ... (previous code)

    def log_in(self):
        # ... (previous code)

        address = self.wallet_combobox.currentData().address
        if address in self.profiles:
            # ... (previous code)

            ens_name = self.profiles[address]['ens_name']
            if ens_name and self.is_ens_registered(ens_name):
                self.profile_name.setText(ens_name)
            else:
                self.profile_name.setText(address)

    # ... (previous code)

    def is_ens_registered(self, ens_name):
        try:
            resolved_address = w3.ens.address(ens_name)
            return resolved_address is not None
        except Exception as e:
            self.result_output.append(f"Error checking ENS registration: {str(e)}")
            return False

# ... (rest of the code)
