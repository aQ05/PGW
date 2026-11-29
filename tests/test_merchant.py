import json,os,secrets
from pathlib import Path
import httpx,pytest
from fastapi.testclient import TestClient
from merchant.main import Settings,create_app
from conftest import KEYS,CARD

ORIGIN='https://localhost:4000'

class RoutingTransport(httpx.AsyncBaseTransport):
    def __init__(self,apps,calls):self.apps,self.calls=apps,calls
    async def handle_async_request(self,request):
        self.calls.append(request)
        mode='secured' if request.url.host=='secured' else 'baseline'
        async with httpx.ASGITransport(app=self.apps[mode]) as transport:return await transport.handle_async_request(request)

@pytest.fixture
def merchant(gateways,monkeypatch):
    apps,stores=gateways;calls=[];real=httpx.AsyncClient
    def client(**kwargs):kwargs['transport']=RoutingTransport(apps,calls);return real(**kwargs)
    monkeypatch.setattr(httpx,'AsyncClient',client)
    settings=Settings(ORIGIN,secrets.token_hex(24),{'M001':'password-merchant-1','M002':'password-merchant-2'},KEYS,
        os.environ['TEST_GATEWAY_CA'],{'baseline':'http://baseline:8000','secured':'https://secured:8443'})
    app=create_app(settings)
    with TestClient(app,base_url=ORIGIN) as client:yield client,apps,stores,calls

def login(client,user='M001'):
    csrf=client.get('/api/session').json()['csrf']
    response=client.post('/api/login',headers={'Origin':ORIGIN,'X-CSRF-Token':csrf},json={'username':user,'password':'password-merchant-'+('1' if user=='M001' else '2')})
    assert response.status_code==200
    return {'Origin':ORIGIN,'X-CSRF-Token':response.json()['csrf']}

def test_session_csrf_and_ui_has_required_controls(merchant):
    client,apps,stores,calls=merchant
    response=client.get('/api/session');cookie=response.headers['set-cookie'].lower()
    assert all(s in cookie for s in ['httponly','secure','samesite=strict'])
    assert client.get('/api/transactions').status_code==401
    assert client.post('/api/test/run',json={'case_id':'F01'}).status_code==404
    headers=login(client)
    assert client.post('/api/pay',json=CARD).status_code==403
    assert client.post('/api/pay',headers={**headers,'Origin':'https://other.test'},json=CARD).status_code==403
    page=client.get('/merchant').text
    assert all('id="'+name+'"' in page for name in ['payment-form','lookup-form','refund'])
    assert all(x not in page for x in ['copy-link','order-form','nav-tests','tests-panel','Kiểm thử API'])
    assert client.get('/api/test/cases').status_code==404
    assert client.post('/api/test/run',headers=headers,json={'case_id':'F01'}).status_code==404
    assert calls==[]

@pytest.mark.parametrize('mode',['baseline','secured'])
def test_payment_body_identity_and_safe_business_response(merchant,mode):
    client,apps,stores,calls=merchant;headers=login(client)
    client.post('/api/mode',headers=headers,json={'mode':mode})
    response=client.post('/api/pay',headers={**headers,'X-Merchant-ID':'M002'},json=CARD)
    assert response.status_code==200 and 'pan' not in response.json()
    assert json.loads(calls[-1].content)==CARD and calls[-1].headers['x-merchant-id']=='M001'
    tx=response.json()['transactionId']
    assert client.get('/api/transactions/'+tx).json()['merchant']=='M001'
    assert client.post('/api/refund/'+tx,headers=headers,json={}).json()['status']=='refunded'


def test_cross_merchant_business_lookup_does_not_change_state(merchant):
    client,apps,stores,calls=merchant;headers=login(client)
    tx=client.post('/api/pay',headers=headers,json=CARD).json()['transactionId']
    headers=login(client,'M002')
    assert client.get('/api/transactions/'+tx).status_code==403
    assert client.post('/api/refund/'+tx,headers=headers,json={}).status_code==403
    assert stores['secured'].tx[tx]['status']=='approved'
    assert client.get('/api/transactions').json()==[]
