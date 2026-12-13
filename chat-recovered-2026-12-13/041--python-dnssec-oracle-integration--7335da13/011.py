# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/021.py  SHA256: cc90c80c945e35add6ff83c81920a06289220ac88dce5556ce24eec20cca2fac
   from setuptools import setup, find_packages

   setup(
       name='dnssec_proof',
       version='0.1',
       packages=find_packages(),
       install_requires=[
           'dnspython',
           'web3',
       ],
       entry_points={
           'console_scripts': [
               'dnssec_proof=dnssec_proof:main',
           ],
       },
       author='Your Name',
       author_email='your.email@example.com',
       description='A package to construct and submit DNSSEC proofs to an Ethereum Oracle',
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
   
