"""Merchant business UI: payment, lookup and refund."""
import hashlib
import hmac
import json
import os
import secrets
import ssl
import time
from collections import defaultdict,deque
from dataclasses import dataclass
from pathlib import Path
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from .transport import GatewayClient
ROOT=Path(__file__).resolve().parent


@dataclass
class Settings:
    origin:str
    session_secret:str
    passwords:dict
    keys:dict
    ca:str
    urls:dict

    @classmethod
    def environment(cls):
        return cls(os.environ.get('UI_ORIGIN','https://localhost:4000').rstrip('/'),
            os.environ['SESSION_SECRET'],{x:os.environ['UI_PASSWORD_'+x] for x in ['M001','M002']},
            {'M001':os.environ['KEY_M1'],'M002':os.environ['KEY_M2']},
            os.environ['GATEWAY_CA'],{'baseline':os.environ.get('BASELINE_URL','http://baseline:8000'),
                                    'secured':os.environ.get('SECURED_URL','https://secured:8443')})


def create_app(settings,client=None):
    if len(settings.session_secret)<32 or any(len(v)<16 for v in [*settings.passwords.values(),*settings.keys.values()]):
        raise RuntimeError('Missing Merchant secrets')
    tls=ssl.create_default_context(cafile=settings.ca);tls.minimum_version=ssl.TLSVersion.TLSv1_2
    gateway=client or GatewayClient(settings.urls,settings.keys,tls)
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.state.gateway=gateway;app.state.settings=settings;attempts=defaultdict(deque)
    app.add_middleware(SessionMiddleware,secret_key=settings.session_secret,session_cookie='pgw_blue',
                       max_age=3600,same_site='strict',https_only=True)
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
    templates=Jinja2Templates(directory=ROOT/'templates')

    @app.middleware('http')
    async def headers(request,call_next):
        response=await call_next(request)
        response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
            'Referrer-Policy':'no-referrer','X-Frame-Options':'DENY',
            'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"})
        return response

    @app.exception_handler(HTTPException)
    async def error_response(request,error):return JSONResponse({'error':error.detail},status_code=error.status_code)

    def actor(request):
        user=request.session.get('user')
        if user not in settings.passwords:raise HTTPException(401,'Bạn cần đăng nhập.')
        return user

    def csrf(request):
        wanted=request.session.get('csrf','');given=request.headers.get('x-csrf-token','')
        if (request.headers.get('origin')!=settings.origin or not wanted
                or not hmac.compare_digest(wanted.encode(),given.encode())):
            raise HTTPException(403,'Phiên hoặc Origin không hợp lệ. Mở đúng địa chỉ và tải lại trang.')

    async def payload(request,maximum=8192):
        data=bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data)>maximum:raise HTTPException(413,'Yêu cầu quá lớn.')
        try:
            value=json.loads(data)
            if not isinstance(value,dict):raise ValueError()
            return value
        except (ValueError,UnicodeError):raise HTTPException(400,'Body cần là một đối tượng JSON hợp lệ.')

    @app.get('/')
    @app.get('/merchant')
    async def home(request:Request):return templates.TemplateResponse(request=request,name='index.html')

    @app.get('/health')
    def health():return {'status':'ok','service':'merchant','version':'blue-fresh-1'}

    @app.get('/api/session')
    def session(request:Request):
        token=request.session.setdefault('csrf',secrets.token_hex(24))
        return {'user':request.session.get('user'),'mode':request.session.get('mode','secured'),'csrf':token}

    @app.post('/api/login')
    async def login(request:Request):
        csrf(request);address=request.client.host if request.client else 'local';now=time.monotonic()
        queue=attempts[address]
        while queue and queue[0]<=now-60:queue.popleft()
        if len(queue)>=10:raise HTTPException(429,'Chờ hơn 60 giây trước khi đăng nhập lại.')
        queue.append(now);body=await payload(request)
        user,password=body.get('username'),body.get('password')
        if not isinstance(user,str) or not isinstance(password,str):raise HTTPException(401,'Sai tài khoản hoặc mật khẩu.')
        expected=settings.passwords.get(user,secrets.token_hex(24))
        if not hmac.compare_digest(hashlib.sha256(password.encode()).digest(),hashlib.sha256(expected.encode()).digest()) or user not in settings.passwords:
            raise HTTPException(401,'Sai tài khoản hoặc mật khẩu.')
        request.session.clear();request.session.update(user=user,mode='secured',csrf=secrets.token_hex(24))
        return dict(request.session)

    @app.post('/api/logout')
    def logout(request:Request):csrf(request);request.session.clear();return {'status':'signed_out'}

    @app.post('/api/mode')
    async def mode(request:Request):
        actor(request);csrf(request);body=await payload(request)
        if body.get('mode') not in ('baseline','secured'):raise HTTPException(422,'Chọn Baseline hoặc Secured.')
        request.session['mode']=body['mode'];return {'mode':body['mode']}

    @app.get('/api/gateway-health')
    async def health_gateway(request:Request):
        actor(request);code,data=await gateway.health(request.session.get('mode','secured'))
        return JSONResponse(data,status_code=code)

    @app.post('/api/pay')
    @app.get('/api/transactions')
    @app.get('/api/transactions/{identifier}')
    @app.post('/api/refund/{identifier}')
    async def business(request:Request):
        name=actor(request)
        if request.method=='POST':csrf(request)
        body=await payload(request) if request.method=='POST' else None
        code,data,elapsed=await gateway.send(name,request.session.get('mode','secured'),request.method,request.url.path[4:],body)
        return JSONResponse(data,status_code=code,headers={'X-Gateway-Elapsed-Ms':str(elapsed)})

    return app


def app_factory():return create_app(Settings.environment())
