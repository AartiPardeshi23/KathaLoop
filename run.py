#!/usr/bin/env python3
"""Start the KathaLoop local demo with Python 3.10+ and no pip install."""
from __future__ import annotations
import argparse, os, sys, threading, webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def load_config():
    path=ROOT/'config.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line=line.strip()
            if not line or line.startswith('#') or '=' not in line:continue
            key,value=line.split('=',1)
            os.environ.setdefault(key.strip(),value.strip().strip('"').strip("'"))

def main():
    if sys.version_info<(3,10):raise SystemExit('Python 3.10 or newer is required.')
    load_config()
    parser=argparse.ArgumentParser(description='KathaLoop local demonstration server (not production).')
    parser.add_argument('--host',default=os.environ.get('HOST','127.0.0.1'));parser.add_argument('--port',type=int,default=int(os.environ.get('PORT',8000)))
    parser.add_argument('--open',action='store_true',help='Open the browser after startup')
    parser.add_argument('--db',type=Path,default=ROOT/'data/kathaloop.sqlite3')
    args=parser.parse_args()
    from app.server import DemoServer
    try:server=DemoServer(args.host,args.port,args.db)
    except OSError as exc:
        raise SystemExit(f'Cannot start server: {exc}\nTry another port: python run.py --port 8080 --open')
    url=f'http://localhost:{server.server_port}'
    print('\n'+'='*64+'\nKATHALOOP | local microdrama demo\n'+'='*64)
    print(f'Open:   {url}\nViewer: viewer@kathaloop.local / Demo@12345\nStudio: studio@kathaloop.local / Studio@12345')
    print('Data:   '+str(args.db.resolve()))
    print('DEMO ONLY: known demo accounts, no real payments, no production hosting.')
    print('Press Ctrl+C to stop.\n',flush=True)
    if args.open:threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try:server.serve_forever(poll_interval=.3)
    except KeyboardInterrupt:print('\nStopping KathaLoop.')
    finally:server.shutdown();server.server_close()

if __name__=='__main__':main()
