# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/010.py  SHA256: a233fab158b014f6d788d414ee037d389b9532ac85c9cc1b8e82adef1ee452f5
  import requests
  import json
  from bitcoinrpc.authproxy import AuthServiceProxy, JSONRPCException

  # Bitcoin node RPC credentials
  rpc_user = "your_rpc_user"
  rpc_password = "your_rpc_password"
  rpc_host = "127.0.0.1"
  rpc_port = "8332"

  def get_rpc_connection():
      return AuthServiceProxy(f"http://{rpc_user}:{rpc_password}@{rpc_host}:{rpc_port}")

  def create_and_send_transaction(to_address, amount, fee):
      rpc_connection = get_rpc_connection()
      from_address = "your_bitcoin_address"
      
      # Create a raw transaction
      unspent = rpc_connection.listunspent(0, 9999999, [from_address])
      inputs = [{"txid": utxo["txid"], "vout": utxo["vout"]} for utxo in unspent]
      outputs = {to_address: amount}
      raw_tx = rpc_connection.createrawtransaction(inputs, outputs)

      # Sign the transaction
      signed_tx = rpc_connection.signrawtransactionwithwallet(raw_tx)

      if signed_tx["complete"]:
          txid = rpc_connection.sendrawtransaction(signed_tx["hex"])
          print(f"Transaction sent with txid: {txid}")
      else:
          print("Transaction signing failed")

  # Webhook handler example (Flask)
  from flask import Flask, request

  app = Flask(__name__)

  @app.route('/webhook', methods=['POST'])
  def webhook():
      data = request.get_json()
      tx = data["hash"]
      amount = data["outputs"][0]["value"] / 1e8  # convert from satoshis to BTC

      # Specify withdrawal address and fee
      to_address = "withdrawal_bitcoin_address"
      fee = 0.0001  # example fee

      # Create and send the transaction
      create_and_send_transaction(to_address, amount - fee, fee)
      return "Success", 200

  if __name__ == '__main__':
      app.run(port=5000)
  
