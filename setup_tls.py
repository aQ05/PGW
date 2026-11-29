"""Create a local CA and two server certificates in a new lab directory."""
import os
import secrets
import subprocess
from pathlib import Path
if os.getuid()==0:raise SystemExit('Khong dung sudo khi tao chung thu.')
if not Path('compose.yaml').is_file():raise SystemExit('Mo Terminal trong thu muc pgw-blue truoc.')
os.umask(0o077)
root=Path('certs');root.mkdir(mode=0o700,exist_ok=False)
authority=root/'authority';authority.mkdir(mode=0o700)
def openssl(*args):
    result=subprocess.run(['openssl',*args],capture_output=True,text=True)
    if result.returncode:raise SystemExit('OpenSSL failed: '+result.stderr)
openssl('req','-x509','-newkey','rsa:2048','-sha256','-nodes','-days','365',
    '-keyout',str(authority/'ca.key'),'-out',str(root/'ca.crt'),'-subj','/CN=PGW Blue Local CA',
    '-addext','basicConstraints=critical,CA:TRUE,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign')
for service,dns in [('gateway','secured'),('merchant','merchant')]:
    target=root/service;target.mkdir(mode=0o700)
    openssl('req','-new','-newkey','rsa:2048','-sha256','-nodes','-keyout',str(target/'server.key'),
        '-out',str(target/'server.csr'),'-subj','/CN='+dns)
    extensions=target/'extensions.cnf'
    extensions.write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n'
        'extendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost,IP:127.0.0.1,DNS:'+dns+'\n')
    openssl('x509','-req','-in',str(target/'server.csr'),'-CA',str(root/'ca.crt'),'-CAkey',str(authority/'ca.key'),
        '-set_serial','0x'+secrets.token_hex(16),'-days','365','-sha256','-extfile',str(extensions),'-out',str(target/'server.crt'))
    (target/'ca.crt').write_bytes((root/'ca.crt').read_bytes())
    for name in ['server.crt','ca.crt']:(target/name).chmod(0o644)
(root/'ca.crt').chmod(0o644)
print('Done')
