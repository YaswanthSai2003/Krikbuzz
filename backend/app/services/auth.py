import hashlib
import hmac
import re
import secrets
import time

from fastapi import HTTPException

PASSWORD_PATTERN = re.compile(
    r"(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[\x21-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e])[\s\S]{8,128}",
    re.DOTALL,
)
PASSWORD_MESSAGE = (
    "Use 8–128 characters, with an uppercase letter, a lowercase letter, "
    "a number and a special character."
)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=32768,
        r=8,
        p=3,
        maxmem=128 * 1024 * 1024,
        dklen=32,
    )
    return salt + ":" + digest.hex()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def signup(store, email, password, name):
    # Apply the new-account policy before hashing; existing credentials remain valid at login.
    if not PASSWORD_PATTERN.fullmatch(password):
        raise HTTPException(422, PASSWORD_MESSAGE)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Enter a valid email address.")
    user = dict(id=secrets.token_hex(16), name=name, email=email.casefold(), role="fan")
    created = store.execute(
        "INSERT INTO users VALUES (?,?,?,?,'fan') ON CONFLICT DO NOTHING",
        (user["id"], user["email"], name, password_hash(password)),
    )
    if not created:
        raise HTTPException(409, "This email is registered. Try signing in.")
    return session(store, user)


def login(store, email, password):
    rows = store.read("SELECT * FROM users WHERE email=?", (email.casefold(),))
    saved = rows[0].pop("password") if rows else ""
    candidate = password_hash(password, saved.split(":")[0])
    if not hmac.compare_digest(candidate, saved):
        raise HTTPException(401, "Check your email and password.")
    return session(store, rows[0])


def session(store, user):
    token = secrets.token_urlsafe(36)
    store.execute(
        "INSERT INTO sessions VALUES (?,?,?)", (digest(token), user["id"], int(time.time()) + 86400)
    )
    return dict(user=user, token=token)


def identify(store, header):
    scheme, _, token = (header or "").partition(" ")
    if scheme.lower() == "bearer" and token:
        rows = store.read(
            """SELECT u.id,u.email,u.name,u.role FROM users u JOIN sessions s
            ON u.id=s."user" WHERE s.digest=? AND s.expires>?""",
            (digest(token), time.time()),
        )
        if rows:
            return rows[0]
    raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
