# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python Setup Script Guide
# Conversation ID: 9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3
# Created: 2024-05-23T18:18:07.216349+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1321--python-setup-script-guide--9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3/109.py  SHA256: 0ded55d70fb0df9cd67a997c6bc159abe49b224bf93756a4478dae559b98d1cf
from setuptools import setup, find_packages

setup(
    name='dnssec_proof',
    version='0.1',
    packages=find_packages(),
    install_requires=[
        'web3',
        'dnspython',
        'cryptography',
    ],
    entry_points={
        'console_scripts': [
            'dnssec_proof=dnssec_proof.client:main',
        ],
    },
    author='Your Name',
    author_email='acc@accessor.io',  # Fix the email address here
    description='A tool to convince an Ethereum DNSSEC oracle of the contents of DNS records',
    long_description=open('README.md').read(),
    long_description_content_type='text/markdown',
    url='https://github.com/yourusername/dnssec_proof',
    classifiers=[
        'Programming Language :: Python :: 3',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.6',
)
