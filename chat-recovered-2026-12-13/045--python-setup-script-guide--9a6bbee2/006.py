# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python Setup Script Guide
# Conversation ID: 9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3
# Created: 2024-05-23T18:18:07.216349+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1321--python-setup-script-guide--9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3/114.py  SHA256: fa6284f0ffad31be3dd4272c95d1aaa1249feac9f9d89a5500918b4baa0168c8
from setuptools import setup, find_packages

setup(
    name='dnssec_proof',
    version='0.1',
    packages=find_packages(),
    install_requires=[
        'web3',
        'dnspython',
        'cryptography',
        # Ensure to add other dependencies as needed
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
