# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python Setup Script Guide
# Conversation ID: 9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3
# Created: 2024-05-23T18:18:07.216349+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1321--python-setup-script-guide--9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3/084.py  SHA256: afda68da38098aabf1476bc4ce7c685591860b6dadd470aa8b49aec62a943191
import shutil
import os

# Define the source directory and the destination zip file
source_dir = '/mnt/data/dnssec_proof'
destination_dir = '/mnt/data/dnssec_proof_copy'
zip_file = '/mnt/data/dnssec_proof.zip'

# Ensure the destination directory is empty
if os.path.exists(destination_dir):
    shutil.rmtree(destination_dir)

# Copy the directory
shutil.copytree(source_dir, destination_dir)

# Create a zip file of the copied directory
shutil.make_archive(destination_dir, 'zip', destination_dir)

zip_file_path = destination_dir + '.zip'
zip_file_path
