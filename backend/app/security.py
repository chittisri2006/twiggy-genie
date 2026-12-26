import hashlib,hmac,secrets
from typing import Optional
from fastapi import Header,HTTPException
from .database import connect
def hash_password(p):
    salt=secrets.token_hex(16); digest=hashlib.pbkdf2_hmac('sha256',p.encode(),salt.encode(),210000).hex(); return salt+'$'+digest
def verify_password(p,stored):
    try:
        salt,digest=stored.split('$',1); actual=hashlib.pbkdf2_hmac('sha256',p.encode(),salt.encode(),210000).hex(); return hmac.compare_digest(actual,digest)
    except ValueError:return False
def create_token(uid):
    token=secrets.token_urlsafe(36)
    with connect() as db: db.execute('INSERT INTO tokens VALUES(?,?)',(token,uid))
    return token
def current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.lower().startswith('bearer '): raise HTTPException(401,'Missing bearer token')
    with connect() as db: row=db.execute('SELECT u.* FROM users u JOIN tokens t ON t.user_id=u.id WHERE t.token=?',(authorization.split(' ',1)[1].strip(),)).fetchone()
    if not row: raise HTTPException(401,'Invalid bearer token')
    return dict(row)
