"""Initialize a fresh lab only. Never overwrite an existing environment."""
import os
import secrets
from pathlib import Path
if os.getuid()==0:
    raise SystemExit('Chay bang tai khoan Ubuntu thong thuong, khong dung sudo.')
if not Path('compose.yaml').is_file():raise SystemExit('Mo Terminal trong thu muc pgw-blue truoc.')
values={name:secrets.token_hex(24) for name in ['POSTGRES_PASSWORD','DB_B1_PASSWORD','DB_S_PASSWORD',
    'DB_READER_PASSWORD','PGADMIN_PASSWORD','KEY_M1','KEY_M2','KEY_AUDIT','UI_PASSWORD_M001',
    'UI_PASSWORD_M002','SESSION_SECRET']}
values.update(KEK=secrets.token_hex(32),AUDIT_KEY=secrets.token_hex(32),
              PGW_UID=str(os.getuid()),PGW_GID=str(os.getgid()))
fd=os.open('.env',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'w') as stream:
    stream.write('\n'.join(k+'='+v for k,v in values.items())+'\n')
Path('result').mkdir(mode=0o700,exist_ok=True)
print('Done')
