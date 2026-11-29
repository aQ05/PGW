"""Run inside a Gateway container; print counts and booleans, never clear PAN."""
import json
import os
import psycopg
from psycopg.rows import dict_row
from gateway.security import mask,unseal,verify_chain
from gateway.domain import CARDS

def inspect():
    secured=os.environ.get('MODE')=='secured'
    with psycopg.connect(os.environ['DATABASE_URL'],row_factory=dict_row) as connection:
        count=connection.execute('SELECT count(*) AS n FROM tx').fetchone()['n']
        result={'mode':'secured' if secured else 'baseline','transactions':count}
        if not secured:
            result['clear_pan_rows']=connection.execute('SELECT count(*) AS n FROM cards WHERE pan IS NOT NULL').fetchone()['n']
            result['stored_cvv_rows']=connection.execute('SELECT count(*) AS n FROM cards WHERE cvv IS NOT NULL').fetchone()['n']
        else:
            rows=connection.execute('SELECT * FROM vault').fetchall()
            result['vault_rows']=len(rows)
            result['roundtrip_checked']=len(rows)
            masks={row['token']:row['masked_pan'] for row in connection.execute('SELECT token,masked_pan FROM tx')}
            recovered=[(row['token'],unseal(row,bytes.fromhex(os.environ['KEK']))) for row in rows]
            result['encrypted_roundtrip_ok']=all(pan in CARDS and mask(pan)==masks.get(token) for token,pan in recovered) if rows else None
            columns=connection.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public'").fetchall()
            result['cvv_column_absent']=all(row['column_name']!='cvv' for row in columns)
            dump=''.join(row['text'] for table in ['tx','vault','nonces','audit'] for row in connection.execute('SELECT row_to_json(t)::text AS text FROM '+table+' AS t'))
            result['known_pan_absent_in_logical_rows']=all(pan not in dump for pan in CARDS)
            audit=connection.execute('SELECT * FROM audit ORDER BY seq').fetchall()
            result['audit']=verify_chain(audit,bytes.fromhex(os.environ['AUDIT_KEY']))
            result['audit_has_no_card_fields']=all(not any(k in json.loads(row['payload']) for k in ['pan','cvv','cardNumber']) for row in audit)
    return result
if __name__=='__main__':print(json.dumps(inspect(),ensure_ascii=False,indent=2))
