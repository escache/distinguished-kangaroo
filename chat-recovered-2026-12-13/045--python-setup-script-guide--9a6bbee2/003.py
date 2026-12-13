# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python Setup Script Guide
# Conversation ID: 9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3
# Created: 2024-05-23T18:18:07.216349+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1321--python-setup-script-guide--9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3/107.py  SHA256: d27d52a7f27092d8b145e6705f4fb88935f9df8df1132321d7afb30bd0499b44
from setuptools import setup, find_packages

setup(
    name='dnssec_proof',
    version='0.1',
    packages=find_packages(),
    install_requires=[
        'web3',
        'dnspython',
        'cryptography',
        'ensdomains'  # Ensure this is the correct package
    ],
    entry_points={
        'console_scripts': [
            'dnssec_proof=dnssec_proof.client:main',
        ],
    },
    author='Your Name',
    author_email='acc@accessor.io',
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
