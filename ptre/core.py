import csv
import sqlite3
from dataclasses import dataclass
from collections import defaultdict
from datetime import date

@dataclass(frozen=True)
class Transaction:
    source: str
    record_id: str
    provider: str
    reference: str
    currency: str
    amount_minor: int
    booked_on: str

    def __post_init__(self):
        if self.source not in ('merchant', 'processor'):
            raise ValueError('invalid source')
        if not all(x.strip() for x in (self.record_id, self.provider)):
            raise ValueError('missing identifier')
        if len(self.currency) != 3 or not self.currency.isascii() or not self.currency.isalpha() or self.currency != self.currency.upper():
            raise ValueError('invalid currency')
        if type(self.amount_minor) is not int or not 0 < self.amount_minor <= 2**63-1:
            raise ValueError('expected positive integer minor units')
        if date.fromisoformat(self.booked_on).isoformat() != self.booked_on:
            raise ValueError('expected ISO date')

SCHEMA = '''CREATE TABLE IF NOT EXISTS transactions (
source TEXT NOT NULL, record_id TEXT NOT NULL, provider TEXT NOT NULL,
reference TEXT NOT NULL, currency TEXT NOT NULL, amount_minor INTEGER NOT NULL,
booked_on TEXT NOT NULL, PRIMARY KEY(source, record_id))'''

def connect(path):
    db = sqlite3.connect(path)
    db.execute(SCHEMA)
    return db

def ingest(db, path):
    inserted = 0
    with open(path, newline='', encoding='utf-8') as f, db:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or len(reader.fieldnames) != 7 or set(reader.fieldnames) != set(Transaction.__dataclass_fields__):
            raise ValueError('unexpected CSV columns')
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError('malformed CSV row')
            row['amount_minor'] = int(row['amount_minor'])
            t = Transaction(**row)
            values = tuple(getattr(t, k) for k in Transaction.__dataclass_fields__)
            old = db.execute('SELECT * FROM transactions WHERE source=? AND record_id=?', values[:2]).fetchone()
            if old is not None:
                if old != values:
                    raise ValueError(f'conflicting record: {t.source}/{t.record_id}')
                continue
            db.execute('INSERT INTO transactions VALUES (?,?,?,?,?,?,?)', values)
            inserted += 1
    return inserted

def reconcile(db):
    groups = defaultdict(lambda: {'merchant': [], 'processor': []})
    findings = []
    matches = []
    totals = defaultdict(lambda: {'merchant': 0, 'processor': 0, 'matched': 0})
    for row in db.execute('SELECT * FROM transactions ORDER BY source, record_id'):
        t = Transaction(*row)
        totals[t.currency][t.source] += t.amount_minor
        if not t.reference.strip():
            findings.append({'reason': 'missing_reference', 'source': t.source, 'record_id': t.record_id})
            continue
        groups[(t.provider, t.reference, t.currency)][t.source].append(t)
    for (provider, reference, currency), sides in sorted(groups.items()):
        m, p = sides['merchant'], sides['processor']
        key = dict(provider=provider, reference=reference, currency=currency)
        if len(m) == len(p) == 1 and m[0].amount_minor == p[0].amount_minor:
            matches.append(dict(**key, merchant_id=m[0].record_id, processor_id=p[0].record_id, amount_minor=m[0].amount_minor))
            totals[currency]['matched'] += m[0].amount_minor
        else:
            reason = 'ambiguous' if max(len(m), len(p)) > 1 else 'missing_counterpart' if not m or not p else 'amount_mismatch'
            findings.append(dict(**key, reason=reason, merchant_ids=[t.record_id for t in m], processor_ids=[t.record_id for t in p]))
    for v in totals.values():
        v['unmatched_merchant'] = v['merchant'] - v['matched']
        v['unmatched_processor'] = v['processor'] - v['matched']
    return {'matches': matches, 'findings': findings, 'totals_by_currency': dict(sorted(totals.items()))}
