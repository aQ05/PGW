"""Fixed Gateway destinations and explicit response filtering."""
import secrets
import time
import httpx

SAFE = {'id','transactionId','merchant','amount','status','created','token','masked_pan',
        'valid','count','head','tampered_at','checked','original','modified_copy','original_after','skipped'}
ERRORS = {'Missing fields','Invalid amount','Card fields must be strings',
    'Unexpected fields or amount too large','Invalid card format','Invalid CVV format',
    'Expired or invalid expiry','Mock processor declined card','Invalid API key','Wrong merchant',
    'Transaction not found','Already refunded','Expired timestamp','Invalid nonce','Replay rejected',
    'Rate limit exceeded','Role not permitted','Invalid JSON','Request too large','Invalid transaction ID',
    'Not found','Database operation failed'}


def filtered(data):
    if isinstance(data,list):return [filtered(x) for x in data]
    if not isinstance(data,dict):return {'error':'Invalid Gateway response'}
    if 'error' in data:
        return {'error':data['error'] if isinstance(data['error'],str) and data['error'] in ERRORS else 'Gateway error'}
    output={k:(filtered(v) if isinstance(v,dict) else v) for k,v in data.items() if k in SAFE}
    return output


class GatewayClient:
    def __init__(self, urls, keys, tls):
        self.urls,self.keys,self.tls=urls,keys,tls

    def headers(self, actor, mode):
        headers={'X-Merchant-ID':actor,'X-Nonce':secrets.token_hex(16),
                 'X-Timestamp':str(int(time.time()))}
        if mode=='secured':headers['X-API-Key']=self.keys[actor]
        return headers

    async def send(self, actor, mode, method, path, body=None):
        started=time.perf_counter()
        try:
            async with httpx.AsyncClient(verify=self.tls,timeout=12,trust_env=False,follow_redirects=False) as client:
                response=await client.request(method,self.urls[mode]+path,
                    headers=self.headers(actor,mode),json=body if method=='POST' else None)
            data=response.json()
        except (httpx.HTTPError,ValueError):
            return 502,{'error':'Gateway connection failed; check history before resubmitting'},round((time.perf_counter()-started)*1000)
        return response.status_code,filtered(data),round((time.perf_counter()-started)*1000)

    async def health(self, mode):
        try:
            async with httpx.AsyncClient(verify=self.tls,timeout=8,trust_env=False) as client:
                response=await client.get(self.urls[mode]+'/health')
            data=response.json()
            return response.status_code,{k:data.get(k) for k in ['status','mode','storage']}
        except (httpx.HTTPError,ValueError):return 502,{'error':'Gateway connection failed'}
