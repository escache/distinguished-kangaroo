# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/022.py  SHA256: d27e2ec258e81cb55145478d4432af510af6cc804d7baa5eabf3cbca36f1797c
def detect_change_address(inputs, outputs):
    input_addresses = set(inp['Addresses'][0] for inp in inputs if inp['Addresses'])
    for out in outputs:
        if out['Addresses']:
            address = out['Addresses'][0]
            if address in input_addresses:
                return address
    return None

def get_comprehensive_details(tx):
    details = {
        "Transaction Hash": tx.get("hash"),
        "Block Height": tx.get("block_height"),
        "Block Index": tx.get("block_index"),
        "Received Time": tx.get("received"),
        "Confirmed Time": tx.get("confirmed"),
        "Total": tx.get("total"),
        "Fees": tx.get("fees"),
        "Size": tx.get("size"),
        "Preference": tx.get("preference"),
        "Double Spend": tx.get("double_spend"),
        "Confirmations": tx.get("confirmations"),
        "Relayed By": tx.get("relayed_by"),
        "Confidence": tx.get("confidence"),
        "Ver": tx.get("ver"),
        "Vin Size": tx.get("vin_sz"),
        "Vout Size": tx.get("vout_sz"),
        "Transaction Time": tx.get("received"),
        "Inputs": [],
        "Outputs": [],
        "Change Address": None
    }
    for inp in tx.get("inputs", []):
        input_details = {
            "Previous Transaction Hash": inp.get("prev_hash"),
            "Output Index": inp.get("output_index"),
            "Script": inp.get("script"),
            "Addresses": inp.get("addresses"),
            "Output Value": inp.get("output_value"),
            "Sequence": inp.get("sequence"),
            "Age": inp.get("age"),
            "Witness": inp.get("witness"),
            "Public Key": extract_public_key(inp.get("script")),
            "Address Type": identify_address_type(inp.get("script")),
            "Nonce": inp.get("nonce")
        }
        details["Inputs"].append(input_details)
    
    for out in tx.get("outputs", []):
        output_details = {
            "Value": out.get("value"),
            "Script": out.get("script"),
            "Addresses": out.get("addresses"),
            "Spent By": out.get("spent_by"),
            "Data Hex": out.get("data_hex"),
            "Data String": out.get("data_string"),
            "Output Index": out.get("n"),
            "Public Key": extract_public_key(out.get("script")),
            "Address Type": identify_address_type(out.get("script"))
        }
        details["Outputs"].append(output_details)
    
    details["Change Address"] = detect_change_address(details["Inputs"], details["Outputs"])
    
    received_time = datetime.strptime(tx.get("received"), '%Y-%m-%dT%H:%M:%S.%fZ')
    confirmed_time = datetime.strptime(tx.get("confirmed"), '%Y-%m-%dT%H:%M:%S.%fZ') if tx.get("confirmed") else None
    details["Time to Confirm"] = (confirmed_time - received_time).total_seconds() if confirmed_time else None
    
    return details
