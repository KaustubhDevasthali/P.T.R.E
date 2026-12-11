import argparse
import json
import sqlite3
from contextlib import closing
from .core import connect, ingest, reconcile

def main():
    parser = argparse.ArgumentParser(description='Offline payment reconciliation')
    parser.add_argument('--db', default='ptre.sqlite3')
    sub = parser.add_subparsers(dest='command', required=True)
    load = sub.add_parser('ingest')
    load.add_argument('csv')
    sub.add_parser('reconcile')
    args = parser.parse_args()
    try:
        with closing(connect(args.db)) as db:
            result = {'inserted': ingest(db, args.csv)} if args.command == 'ingest' else reconcile(db)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'error: {exc}\n')

if __name__ == '__main__':
    main()
