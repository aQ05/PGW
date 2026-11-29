"""PostgreSQL adapter. A request commits or rolls back as one transaction."""
from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from .security import canonical, event_mac


class PostgreSQL:
    def __init__(self, dsn):
        self.dsn = dsn

    @contextmanager
    def session(self):
        with psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=8) as connection:
            yield Session(connection)


class Session:
    def __init__(self, connection):
        self.connection = connection

    def ping(self):
        self.connection.execute('SELECT 1').fetchone()

    def consume_nonce(self, merchant, nonce, timestamp):
        row = self.connection.execute(
            'INSERT INTO nonces(merchant,nonce,ts) VALUES(%s,%s,%s) '
            'ON CONFLICT DO NOTHING RETURNING merchant', (merchant,nonce,timestamp)).fetchone()
        return row is not None

    def add_payment(self, tx, vault, card):
        self.connection.execute(
            'INSERT INTO tx(id,merchant,amount,status,created,token,masked_pan) '
            'VALUES(%s,%s,%s,%s,%s,%s,%s)',
            tuple(tx[k] for k in ['id','merchant','amount','status','created','token','masked_pan']))
        if vault:
            self.connection.execute('INSERT INTO vault(token,kid,n,ct,wn,wrapped_dek) '
                'VALUES(%s,%s,%s,%s,%s,%s)',
                tuple(vault[k] for k in ['token','kid','n','ct','wn','wrapped_dek']))
        if card:
            self.connection.execute('INSERT INTO cards(id,pan,cvv) VALUES(%s,%s,%s)',
                                    (tx['id'],card['pan'],card['cvv']))

    @staticmethod
    def normalize(row):
        if row and hasattr(row['created'], 'isoformat'):
            row['created'] = row['created'].isoformat()
        return row

    def get_transaction(self, identifier, lock=False):
        query = 'SELECT * FROM tx WHERE id=%s' + (' FOR UPDATE' if lock else '')
        return self.normalize(self.connection.execute(query,(identifier,)).fetchone())

    def card_for(self, identifier):
        return self.connection.execute('SELECT pan,cvv FROM cards WHERE id=%s',
                                        (identifier,)).fetchone() or {}

    def list_transactions(self, merchant=None):
        query, args = 'SELECT * FROM tx', ()
        if merchant is not None:
            query += ' WHERE merchant=%s'; args = (merchant,)
        rows = self.connection.execute(query+' ORDER BY created DESC,id LIMIT 100',args).fetchall()
        return [self.normalize(row) for row in rows]

    def mark_refunded(self, identifier):
        self.connection.execute("UPDATE tx SET status='refunded' WHERE id=%s",(identifier,))

    def append_audit(self, key, event):
        self.connection.execute('SELECT pg_advisory_xact_lock(%s)',(734190203,))
        last = self.connection.execute('SELECT seq,mac FROM audit ORDER BY seq DESC LIMIT 1').fetchone()
        seq, previous = (last['seq']+1,last['mac']) if last else (1,'0'*64)
        payload = canonical({'seq':seq,**event})
        self.connection.execute('INSERT INTO audit(seq,payload,prev,mac) VALUES(%s,%s,%s,%s)',
                                (seq,payload,previous,event_mac(key,previous,payload)))

    def audit_rows(self):
        return self.connection.execute('SELECT seq,payload,prev,mac FROM audit ORDER BY seq').fetchall()
