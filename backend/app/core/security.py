from fastapi import Depends, Header, HTTPException

from backend.app.services import auth

from .config import store


def signed(authorization: str | None = Header(default=None)):
    return auth.identify(store, authorization)


def match_ok(match_id: str):
    if match_id != "demo":
        raise HTTPException(404, "Match not found.")


def admin(user=Depends(signed)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required.")
    return user
