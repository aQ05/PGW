import json,secrets,time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from cryptography.exceptions import InvalidTag
from gateway.security import seal,unseal,verify_chain
from conftest import CARD,KEYS

CASES=json.loads((Path(__file__).parents[1]/'merchant/cases.json').read_text())

def headers(actor='M001',nonce=None):return {'X-API-Key':KEYS[actor],'X-Merchant-ID':actor,'X-Nonce':nonce or secrets.token_hex(16),'X-Timestamp':str(int(time.time()))}

@pytest.mark.parametrize('mode',['baseline','secured'])
@pytest.mark.parametrize('case',CASES,ids=lambda case:case['id'])
def test_input_cases_reach_actual_gateway_logic(gateways,mode,case):
    apps,stores=gateways
    with TestClient(apps[mode]) as client:
        response=client.post('/pay',headers=headers(),json=case['body'])
    assert response.status_code==case['expected_'+mode]
    if response.status_code!=200:assert len(stores[mode].tx)==0


def test_secured_storage_payload_and_owner_checks(gateways):
    apps,stores=gateways;store=stores['secured']
    with TestClient(apps['secured']) as client:
        tx=client.post('/pay',headers=headers(),json=CARD).json()['transactionId']
        row=client.get('/transactions/'+tx,headers=headers()).json()
        assert 'pan' not in row and 'cvv' not in row
        assert row['masked_pan']=='************1111' and row['token'].startswith('tok_')
        assert unseal(next(iter(store.vault.values())),bytes.fromhex('11'*32))==CARD['cardNumber']
        assert store.cards=={}
        assert client.get('/transactions/'+tx,headers=headers('M002')).status_code==403
        assert client.post('/refund/'+tx,headers=headers('M002'),json={}).status_code==403
        assert client.get('/transactions/'+tx,headers=headers()).json()['status']=='approved'
        assert client.post('/refund/'+tx,headers=headers(),json={}).json()['status']=='refunded'
        assert client.post('/refund/'+tx,headers=headers(),json={}).status_code==409


def test_baseline_keeps_declared_weak_controls(gateways):
    apps,stores=gateways
    with TestClient(apps['baseline']) as client:
        tx=client.post('/pay',json=CARD).json()['transactionId']
        row=client.get('/transactions/'+tx,headers={'X-Merchant-ID':'M002'}).json()
        assert row['pan']==CARD['cardNumber'] and row['cvv']=='123'
        assert row['token']==row['masked_pan']==''
        assert client.post('/refund/'+tx,headers={'X-Merchant-ID':'M002'},json={}).status_code==200
        assert client.post('/refund/'+tx,json={}).status_code==409


def test_missing_wrong_and_auditor_keys(gateways):
    apps,stores=gateways
    with TestClient(apps['secured']) as client:
        assert client.post('/pay',json=CARD).status_code==401
        assert client.post('/pay',headers={**headers(),'X-API-Key':'wrong'},json=CARD).status_code==401
        assert client.post('/pay',headers=headers('AUDITOR'),json=CARD).status_code==403
        assert stores['secured'].tx=={}


def test_replay_and_same_nonce_between_distinct_merchants(gateways):
    apps,stores=gateways;nonce=secrets.token_hex(16)
    with TestClient(apps['secured']) as client:
        assert [client.post('/pay',headers=headers(nonce=nonce),json=CARD).status_code for _ in range(3)]==[200,409,409]
        assert client.post('/pay',headers=headers('M002',nonce),json=CARD).status_code==200
        assert len(stores['secured'].tx)==2


def test_expired_timestamp_invalid_nonce_and_forged_merchant(gateways):
    apps,stores=gateways
    with TestClient(apps['secured']) as client:
        assert client.post('/pay',headers={**headers(),'X-Timestamp':str(int(time.time())-1000)},json=CARD).status_code==400
        assert client.post('/pay',headers={**headers(),'X-Nonce':'short'},json=CARD).status_code==400
        result=client.post('/pay',headers={**headers(),'X-Merchant-ID':'M002'},json=CARD).json()
        assert stores['secured'].tx[result['transactionId']]['merchant']=='M001'


def test_rate_limiting_counts_new_nonces(gateways):
    apps,stores=gateways
    with TestClient(apps['secured']) as client:
        assert [client.post('/pay',headers=headers(),json=CARD).status_code for _ in range(30)]==[200]*20+[429]*10
        assert len(stores['secured'].tx)==20


def test_audit_detects_tampering_and_copy_check_preserves_original(gateways):
    apps,stores=gateways;store=stores['secured']
    with TestClient(apps['secured']) as client:
        client.post('/pay',headers=headers(),json=CARD)
        assert client.get('/audit/verify',headers=headers()).status_code==403
        result=client.get('/audit/verify?copy=1',headers=headers('AUDITOR')).json()
        assert result['original']['valid'] and result['original_after']['valid']
        assert result['modified_copy']['valid'] is False
        assert verify_chain(store.audit,bytes.fromhex('22'*32))['valid']
        assert all('cardNumber' not in json.loads(row['payload']) and 'cvv' not in json.loads(row['payload']) for row in store.audit)
        # No independent final checkpoint: truncating the tail cannot be established by this chain alone.
        assert verify_chain(store.audit[:-1],bytes.fromhex('22'*32))['valid']


def test_gcm_modified_ciphertext_is_rejected():
    key=bytes.fromhex('11'*32);row=seal(CARD['cardNumber'],'tok_example',key,'k1')
    assert unseal(row,key)==CARD['cardNumber']
    bad=bytearray.fromhex(row['ct']);bad[0]^=1
    with pytest.raises(InvalidTag):unseal({**row,'ct':bad.hex()},key)
