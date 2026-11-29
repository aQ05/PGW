"""Mock Payment Gateway. Public test cards only; no bank integration."""
import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from .domain import lookup, pay
from .security import RateLimiter, Rejected, replay_headers, verify_chain
from .storage import PostgreSQL


@dataclass
class Settings:
    secured: bool
    dsn: str
    keys: dict
    kek: bytes = b''
    audit_key: bytes = b''
    kid: str = 'k1'
    limit: int = 20

    @classmethod
    def environment(cls):
        mode = os.environ.get('MODE','baseline')
        if mode not in ('baseline','secured'):
            raise RuntimeError('Invalid MODE')
        keys = {os.environ.get('KEY_M1',''):'M001',os.environ.get('KEY_M2',''):'M002',
                os.environ.get('KEY_AUDIT',''):'AUDITOR'}
        settings = cls(mode=='secured',os.environ['DATABASE_URL'],keys,
            bytes.fromhex(os.environ.get('KEK','')),bytes.fromhex(os.environ.get('AUDIT_KEY','')),
            os.environ.get('KEY_ID','k1'),int(os.environ.get('RATE_LIMIT','20')))
        if settings.secured and (len(keys)!=3 or any(len(k)<32 for k in keys)
                                  or len(settings.kek)!=32 or len(settings.audit_key)!=32):
            raise RuntimeError('Missing or duplicate Gateway secrets')
        return settings


def create_app(settings, store=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.store = store or PostgreSQL(settings.dsn)
    app.state.limiter = RateLimiter(settings.limit)

    @app.get('/health')
    def health():
        try:
            with app.state.store.session() as db:
                db.ping()
        except psycopg.Error:
            return JSONResponse({'status':'unavailable','storage':'postgresql'},status_code=503)
        return {'status':'ok','mode':'secured' if settings.secured else 'baseline','storage':'postgresql'}

    def execute(path, method, headers, data, parse_error, copy_test):
        actor, identifier = 'UNKNOWN', ''
        try:
            with app.state.store.session() as db:
                try:
                    actor = (settings.keys.get(headers.get('x-api-key','')) if settings.secured
                             else headers.get('x-merchant-id','M001'))
                    if not actor:
                        actor = 'UNKNOWN'; raise Rejected(401,'Invalid API key')
                    if settings.secured:
                        app.state.limiter.check(actor)
                        if actor=='AUDITOR' and path!='/audit/verify':
                            raise Rejected(403,'Role not permitted')
                        if path=='/audit/verify' and actor!='AUDITOR':
                            raise Rejected(403,'Role not permitted')
                        if method=='POST':
                            nonce, timestamp = replay_headers(headers)
                            if not db.consume_nonce(actor,nonce,timestamp):
                                raise Rejected(409,'Replay rejected')
                    if parse_error:
                        raise parse_error
                    if path=='/pay':
                        result = pay(db,actor,data,settings); identifier=result['transactionId']
                    elif path=='/transactions':
                        result = db.list_transactions(actor if settings.secured else None)
                    elif path.startswith('/transactions/') or path.startswith('/refund/'):
                        identifier = path.rsplit('/',1)[-1]
                        result = lookup(db,actor,identifier,settings,refund=method=='POST')
                    elif path=='/audit/verify' and settings.secured:
                        rows = db.audit_rows()
                        result = verify_chain(rows,settings.audit_key)
                        if copy_test:
                            copied = [dict(row) for row in rows]
                            if copied:copied[0]['payload'] += '_tampered'
                            result = {'original':result,'modified_copy':verify_chain(copied,settings.audit_key),
                                      'original_after':verify_chain(db.audit_rows(),settings.audit_key),
                                      'skipped':not bool(copied)}
                    else:
                        raise Rejected(404,'Not found')
                    code = 200
                except Rejected as error:
                    code, result = error.code, {'error':error.message}
                if settings.secured:
                    # Allowlist event metadata; never include request body or card fields.
                    db.append_audit(settings.audit_key,dict(time=datetime.now(timezone.utc).isoformat(),
                        actor=actor, event=method+' '+re.sub(r'/[0-9a-f]{32}$','/{id}',path),
                        status=code, transactionId=identifier if re.fullmatch(r'[0-9a-f]{32}',identifier) else ''))
            return JSONResponse(result,status_code=code)
        except psycopg.Error:
            return JSONResponse({'error':'Database operation failed'},status_code=503)

    @app.post('/pay')
    @app.get('/transactions')
    @app.get('/transactions/{identifier}')
    @app.post('/refund/{identifier}')
    @app.get('/audit/verify')
    async def dispatch(request: Request):
        data, failure = None, None
        if request.method=='POST':
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body)>4096:
                    failure=Rejected(413,'Request too large');break
            if failure is None:
                try:
                    data = json.loads(body) if body else {}
                    if not isinstance(data,dict): raise ValueError()
                except (ValueError,UnicodeError): failure=Rejected(400,'Invalid JSON')
        return await run_in_threadpool(execute,request.url.path,request.method,
                                        dict(request.headers),data,failure,request.query_params.get('copy')=='1')
    return app


def app_factory():
    return create_app(Settings.environment())
