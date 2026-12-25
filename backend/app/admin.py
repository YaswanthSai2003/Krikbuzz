"""Promote an existing account using access to the server console."""

import argparse

from dotenv import load_dotenv

from backend.app.repositories.store import Store


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    args = parser.parse_args()
    store = Store()
    store.setup()
    with store.conn(True) as db:
        row = db.execute("SELECT id FROM users WHERE email=?", (args.email.casefold(),)).fetchone()
        if not row:
            parser.error("Register this account first.")
        db.execute("UPDATE users SET role='admin' WHERE id=?", (row["id"],))
        db.execute('DELETE FROM sessions WHERE "user"=?', (row["id"],))
    print("Role changed. Sign in again.")


if __name__ == "__main__":
    main()
