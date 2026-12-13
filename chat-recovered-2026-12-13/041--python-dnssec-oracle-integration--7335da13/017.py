# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/058.py  SHA256: 059a6d85028c6528ea5a9291f7524e99242db27aa5e1614b01999088a69017d5
from setuptools import setup, find_packages

setup(
    name='dnssec_proof',
    version='0.1',
    packages=find_packages(),
    install_requires=[
        'web3',  # Add any other dependencies here
        'dnspython',  # DNS library
    ],
    entry_points={
        'console_scripts': [
            'dnssec_proof=dnssec_proof.dnsprover:main',  # Adjust as necessary
        ],
    },
    author='Your Name',
    author_email='your.email@example.com',
    description='A tool to convince an Ethereum DNSSEC oracle of the contents of DNS records',
    long_description=open('README.md').read(),
    long_description_content_type='text/markdown',
    url='https://github.com/yourusername/dnssec_proof',  # Replace with your repo URL
    classifiers=[
        'Programming Language :: Python :: 3',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.6',
)
