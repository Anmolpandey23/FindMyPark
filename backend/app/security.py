import os
import hashlib
import secrets
import time
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session as DB
from .db import Session, User, get_db


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return f'{salt}:{digest}'


def verify_password(password, stored):
    salt, expected = stored.split(':')
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return secrets.compare_digest(actual, expected)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request, db: DB = Depends(get_db)):
    token = request.cookies.get(os.getenv('SESSION_COOKIE_NAME', 'fmp_session'))
    return session_user(db, token)


def session_user(db, token):
    session = db.get(Session, digest(token)) if token else None
    if not session or session.expires <= time.time():
        raise HTTPException(401, 'Authentication required')
    user = db.get(User, session.user_id)
    if not user:
        raise HTTPException(401, 'Authentication required')
    return user


def admin(request: Request, db: DB = Depends(get_db)):
    token = request.cookies.get('fmp_admin')
    user = session_user(db, token) if token else current_user(request, db)
    if not user.admin:
        raise HTTPException(403, 'Administrator permission required')
    return user
