#!/usr/bin/env python3
"""
Simple HTTP server to serve job scraper results with a browser UI.
Usage: python3 serve_results.py [--port PORT]
"""

import http.server
import socketserver
import argparse
import os
from pathlib import Path

DEFAULT_PORT = 8765
SCRIPT_DIR = Path(__file__).parent

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SCRIPT_DIR), **kwargs)
    
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()
    
    def log_message(self, format, *args):
        print(f"  {args[0]}")

def main():
    parser = argparse.ArgumentParser(description='Serve job scraper results')
    parser.add_argument('--port', '-p', type=int, default=DEFAULT_PORT, help=f'Port to serve on')
    args = parser.parse_args()
    
    os.chdir(str(SCRIPT_DIR))
    socketserver.TCPServer.allow_reuse_address = True
    
    viewer_url = f"http://localhost:{args.port}/data/viewer.html"
    
    print(f"""
╔═══════════════════════════════════════════════════════╗
║       AI/Tech Job Scraper Results Viewer              ║
╠═══════════════════════════════════════════════════════╣
║  Serving at: http://localhost:{args.port}                           
║  Directory:  {SCRIPT_DIR}
║                                                       ║
║  Open in browser:                                     ║
║  ➜  {viewer_url}
╚═══════════════════════════════════════════════════════╝
    """)
    
    with socketserver.TCPServer(("", args.port), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")

if __name__ == "__main__":
    main()
