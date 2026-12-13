# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: ICC Profile Data Analysis
# Conversation ID: 674d8a11-a3c4-8004-8491-29474b8a6f32
# Created: 2024-12-02T10:21:05.824341+00:00  Concepts: Kangaroo/BSGS/Pollard
# Export path: scripts/1733--icc-profile-data-analysis--674d8a11-a3c4-8004-8491-29474b8a6f32/010.py  SHA256: 894f1f88df988186ae38bd27e0c2cef187fa59aebf399b7a5e84f38c071507a9
#!/usr/bin/env python3

import asyncio
import aiohttp
import ipaddress
import logging
from typing import List, Dict
from datetime import datetime
import json
from pathlib import Path
from colorama import init, Fore, Style

# Initialize colorama for cross-platform color support
init(autoreset=True)

class TerminalStyles:
    """Terminal styling constants"""
    HEADER = f"{Fore.CYAN}{Style.BRIGHT}"
    SUCCESS = f"{Fore.GREEN}{Style.BRIGHT}"
    ERROR = f"{Fore.RED}{Style.BRIGHT}"
    WARNING = f"{Fore.YELLOW}{Style.BRIGHT}"
    INFO = f"{Fore.BLUE}{Style.BRIGHT}"
    RESET = Style.RESET_ALL
    SEPARATOR = f"{Fore.MAGENTA}{Style.BRIGHT}{'─' * 50}{Style.RESET_ALL}"

class LocalHTTPScanner:
    def __init__(self, timeout: int = 5):
        self.timeout = timeout
        self.results: Dict = {}
        self.logger = self._setup_logger()
        self.styles = TerminalStyles()

    def _setup_logger(self) -> logging.Logger:
        """Configure logging for the scanner"""
        logger = logging.getLogger('LocalHTTPScanner')
        logger.setLevel(logging.INFO)
        
        # Create handlers with colored output
        c_handler = logging.StreamHandler()
        f_handler = logging.FileHandler('scan_results.log')
        
        # Create formatters and add to handlers
        log_format = f'{Fore.CYAN}%(asctime)s{Fore.RESET} - {Fore.GREEN}%(name)s{Fore.RESET} - {Fore.YELLOW}%(levelname)s{Fore.RESET} - %(message)s'
        c_handler.setFormatter(logging.Formatter(log_format))
        f_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        
        logger.addHandler(c_handler)
        logger.addHandler(f_handler)
        
        return logger

    async def scan_address(self, ip: str, ports: List[int]) -> Dict:
        """Scan a single IP address across specified ports"""
        results = {}
        async with aiohttp.ClientSession() as session:
            for port in ports:
                for protocol in ['http', 'https']:
                    url = f"{protocol}://{ip}:{port}"
                    try:
                        async with session.get(
                            url, 
                            timeout=self.timeout,
                            ssl=False  # Disable SSL verification for local scanning
                        ) as response:
                            results[f"{protocol}:{port}"] = {
                                'status': response.status,
                                'headers': dict(response.headers)
                            }
                    except Exception as e:
                        results[f"{protocol}:{port}"] = {
                            'status': 'error',
                            'message': str(e)
                        }
        return results

    async def scan_network(self, network: str, ports: List[int] = [80, 443, 8080]) -> Dict:
        """Scan an entire network range"""
        try:
            network = ipaddress.ip_network(network)
        except ValueError as e:
            self.logger.error(f"Invalid network address: {e}")
            return {}

        tasks = []
        for ip in network.hosts():
            tasks.append(self.scan_address(str(ip), ports))

        results = await asyncio.gather(*tasks)
        
        # Combine results with IP addresses
        for ip, result in zip(network.hosts(), results):
            self.results[str(ip)] = result

        return self.results

    def save_results(self, filename: str = None) -> None:
        """Save scan results to a JSON file"""
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'scan_results_{timestamp}.json'

        output_path = Path(filename)
        with output_path.open('w') as f:
            json.dump(self.results, f, indent=4)
        
        self.logger.info(f"{self.styles.SUCCESS}Results saved to {output_path.absolute()}")

    @staticmethod
    def parse_results(results: Dict) -> None:
        """Parse and print results in a readable format"""
        for ip, data in results.items():
            print(f"\n{TerminalStyles.HEADER}Results for {ip}:{TerminalStyles.RESET}")
            print(TerminalStyles.SEPARATOR)
            
            for service, info in data.items():
                status = info.get('status', 'N/A')
                if status == 'error':
                    status_color = TerminalStyles.ERROR
                    message = f"{status_color}{service}: {info.get('message', 'Unknown error')}"
                else:
                    # Color code based on HTTP status
                    if status in range(200, 300):
                        status_color = TerminalStyles.SUCCESS
                    elif status in range(300, 400):
                        status_color = TerminalStyles.INFO
                    elif status in range(400, 500):
                        status_color = TerminalStyles.WARNING
                    else:
                        status_color = TerminalStyles.ERROR
                    
                    message = f"{status_color}{service}: Status {status}"
                
                print(f"  {message}{TerminalStyles.RESET}")

async def main():
    print(f"\n{TerminalStyles.HEADER}Local Network HTTP Scanner{TerminalStyles.RESET}")
    print(f"{TerminalStyles.INFO}Initializing scanner...{TerminalStyles.RESET}\n")
    
    scanner = LocalHTTPScanner(timeout=2)
    
    # Define subnet to scan (change as needed)
    network = '10.1.10.0/24'
    ports = [80, 443, 8080]
    
    print(f"{TerminalStyles.INFO}Scanning network: {network}")
    print(f"Ports: {', '.join(map(str, ports))}{TerminalStyles.RESET}\n")
    
    results = await scanner.scan_network(network, ports=ports)
    scanner.parse_results(results)
    scanner.save_results()
    
    print(f"\n{TerminalStyles.SUCCESS}Scan completed!{TerminalStyles.RESET}\n")

if __name__ == "__main__":
    asyncio.run(main())
