import unittest
import tempfile
from pathlib import Path
from contextlib import closing
from ptre.core import connect, ingest, reconcile

ROOT = Path(__file__).resolve().parents[1]
class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.db'
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
    def load(self, name):
        return ingest(self.db, ROOT / 'samples' / (name + '.csv'))
    def test_matching(self):
        self.load('merchant'); self.load('processor')
        r = reconcile(self.db)
        self.assertEqual(len(r['matches']), 1)
        self.assertEqual({x['reason'] for x in r['findings']}, {'ambiguous','amount_mismatch','missing_counterpart'})
        self.assertEqual(r['totals_by_currency']['INR'], dict(merchant=47000, processor=48000, matched=10000, unmatched_merchant=37000, unmatched_processor=38000))
    def test_idempotency(self):
        self.assertEqual(self.load('merchant'), 4)
        self.assertEqual(self.load('merchant'), 0)
    def test_persistence(self):
        self.load('merchant'); self.load('processor')
        with closing(connect(self.path)) as other:
            self.assertEqual(reconcile(self.db), reconcile(other))
    def test_order(self):
        self.load('merchant'); self.load('processor')
        with closing(connect(':memory:')) as other:
            ingest(other, ROOT/'samples/processor.csv'); ingest(other, ROOT/'samples/merchant.csv')
            self.assertEqual(reconcile(self.db), reconcile(other))
    def test_atomic_conflict(self):
        self.load('merchant')
        p = Path(self.tmp.name)/'bad.csv'
        lines = (ROOT/'samples/merchant.csv').read_text().splitlines()
        p.write_text('\n'.join([lines[0],lines[1].replace('M1','M9'),lines[1].replace('10000','999')])+'\n')
        with self.assertRaises(ValueError): ingest(self.db,p)
        self.assertEqual(self.db.execute('SELECT count(*) FROM transactions').fetchone()[0],4)
    def test_invalid_amount(self):
        p = Path(self.tmp.name)/'bad.csv'
        p.write_text((ROOT/'samples/merchant.csv').read_text().replace('10000','-1'))
        with self.assertRaises(ValueError): ingest(self.db,p)
        self.assertEqual(self.db.execute('SELECT count(*) FROM transactions').fetchone()[0],0)
