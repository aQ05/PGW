import secrets,sys
from pathlib import Path
import pytest
from gateway.main import Settings,create_app
from support import MemoryStore

KEYS={'M001':'1'*48,'M002':'2'*48,'AUDITOR':'3'*48}
CARD=dict(amount=100000,cardNumber='4111111111111111',cvv='123',expiryMonth='12',expiryYear='2099')

@pytest.fixture
def gateways():
    apps={};stores={}
    for mode in ['baseline','secured']:
        store=MemoryStore();settings=Settings(mode=='secured','unused',
            {v:k for k,v in KEYS.items()},bytes.fromhex('11'*32),bytes.fromhex('22'*32))
        apps[mode]=create_app(settings,store);stores[mode]=store
    return apps,stores
