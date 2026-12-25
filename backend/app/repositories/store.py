"""Short database transactions. No HTTP calls or socket writes while holding a lock."""

import json
import os
import time

from fastapi import HTTPException

from backend.app.ai.commentary import fallback
from backend.app.db.database import Database
from backend.app.services.predictions import BUCKETS, points
from backend.app.simulator import engine as cricket

from .batch_jobs import BatchJobs


def encode(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


class Store(BatchJobs, Database):
    def setup(self):
        self.migrate(encode(cricket.initial()))

    def read(self, query, args=()):
        with self.conn() as db:
            return [dict(r) for r in db.execute(query, args)]

    def execute(self, query, args=()):
        with self.conn(True) as db:
            return db.execute(query, args).rowcount

    @staticmethod
    def emit(db, msg):
        tag = Store.mark(db) + 1
        db.execute("INSERT INTO events(id,payload) VALUES (?,?)", (tag, encode(msg)))
        if tag % 100 == 0:
            db.execute("DELETE FROM events WHERE id<=?", (tag - 1000,))
        return tag

    @staticmethod
    def mark(db):
        return db.execute("SELECT COALESCE(MAX(id),0) AS cursor FROM events").fetchone()["cursor"]

    @staticmethod
    def state(db):
        return json.loads(db.execute("SELECT state FROM matches WHERE id='demo'").fetchone()["state"])

    def checkpoint(self):
        with self.conn() as db:
            return self.mark(db), self.state(db)["seq"]

    @staticmethod
    def unpack(row):
        ball = json.loads(row["data"])
        ball.update(commentary=row["commentary"], source=row["source"])
        return ball

    def balls(self, since, until=None, limit=256):
        rows = self.read(
            "SELECT * FROM balls WHERE seq>? AND seq<=? ORDER BY seq LIMIT ?",
            (since, until if until is not None else 2**63 - 1, limit),
        )
        return [self.unpack(r) for r in rows]

    @staticmethod
    def leaders(db):
        rows = db.execute("""SELECT u.id AS "userId", u.name, SUM(p.points) points,
            COUNT(*) predictions, SUM(CASE WHEN p.points=10 THEN 1 ELSE 0 END) correct
            FROM predictions p JOIN users u ON u.id=p."user" WHERE p.points IS NOT NULL
            GROUP BY u.id, u.name ORDER BY points DESC, correct DESC, u.name, u.id LIMIT 100""")
        return [dict(r, rank=i) for i, r in enumerate(rows, 1)]

    def snapshot(self, user=None):
        with self.conn() as db:
            s = self.state(db)
            recent = db.execute(
                "SELECT * FROM balls WHERE game=? ORDER BY seq DESC LIMIT 40", (s["game"],)
            )
            messages = db.execute("""SELECT c.id,c.text,c.sent,u.name,c."user" AS "userId"
                FROM chat c JOIN users u ON c."user"=u.id ORDER BY c.id DESC LIMIT 60""")
            highlights = db.execute(
                "SELECT payload FROM summaries WHERE payload IS NOT NULL ORDER BY seq DESC LIMIT 2"
            )
            return dict(
                match=s,
                balls=[self.unpack(r) for r in recent],
                leaderboard=self.leaders(db),
                chat=list(reversed([dict(r) for r in messages])),
                predictions=self.mine(db, user),
                summaries=[json.loads(r["payload"]) for r in highlights],
            )

    @staticmethod
    def mine(db, user):
        if not user:
            return []
        return [
            dict(r)
            for r in db.execute(
                """SELECT game, innings, over_no AS "over", bucket, points
            FROM predictions WHERE "user"=? ORDER BY game DESC, innings DESC, over_no DESC LIMIT 10""",
                (user,),
            )
        ]

    def tick(self, outcome=None):
        with self.conn(True) as db:
            now = time.time()
            row = db.execute("SELECT * FROM matches WHERE id='demo'").fetchone()
            if outcome is None and row["due"] > now:
                return row["due"] - now
            state = json.loads(row["state"])
            planned = None
            if outcome is not None:
                # Only admin simulation can disrupt the unpublished plan.
                if self.batch_size:
                    self.discard_future(db, state["seq"])
            elif self.batch_size:
                self.extend_plan(db, state, 1)
                planned = db.execute(
                    "SELECT * FROM planned_deliveries WHERE seq=?", (state["seq"] + 1,)
                ).fetchone()
            chosen = json.loads(planned["data"])["outcome"] if planned else outcome or cricket.draw()
            b = cricket.deliver(state, chosen)
            if planned and b != json.loads(planned["data"]):
                self.discard_future(db, b["seq"] - 1)
                planned = None
            b["timestamp"] = round(now * 1000)
            line = (planned["line"] or fallback(b)) if planned else None
            source = (planned["source"] or "rules") if planned else None
            db.execute(
                "INSERT INTO balls(seq,game,innings,data,commentary,source) VALUES (?,?,?,?,?,?)",
                (b["seq"], b["game"], b["innings"], encode(b), line, source),
            )
            db.execute("UPDATE matches SET state=?,due=? WHERE id='demo'", (encode(state), now + 2.4))
            self.emit(db, dict(b, match=state, commentary=line, source=source))
            if b["overComplete"] or b["inningsEnd"]:
                # Score the runs actually made in a shortened last over.
                for bucket in BUCKETS:
                    db.execute(
                        """UPDATE predictions SET points=? WHERE game=? AND innings=?
                        AND over_no=? AND bucket=? AND points IS NULL""",
                        (
                            points(b["overRuns"], bucket),
                            b["game"],
                            b["innings"],
                            b["over"],
                            bucket,
                        ),
                    )
                self.emit(db, dict(type="leaderboard", leaderboard=self.leaders(db)))
            if b["inningsEnd"]:
                db.execute(
                    "INSERT INTO summaries(game,innings,seq) VALUES(?,?,?)",
                    (b["game"], b["innings"], b["seq"]),
                )
                if planned and planned["recap"]:
                    self.publish_recap(db, json.loads(planned["recap"]))
            if planned and planned["line"] is not None:
                db.execute("DELETE FROM planned_deliveries WHERE seq=?", (b["seq"],))
                self.clean_batches(db)
            if b["wicket"] and os.getenv("VAPID_PUBLIC_KEY"):
                db.execute("INSERT INTO alerts VALUES (?,?,?)", (b["seq"], encode(b), now + 60))
            if b["seq"] % 60 == 0:
                db.execute("DELETE FROM sessions WHERE expires<?", (now,))
                db.execute("DELETE FROM attempts WHERE at<?", (now - 600,))
                db.execute("DELETE FROM subscriptions WHERE expires<?", (now,))
            return b if outcome else 2.4

    def predict(self, user, innings, over, bucket, game=None):
        with self.conn(True) as db:
            state = self.state(db)
            target = state["nextPrediction"]
            if not target or (innings, over) != (target["innings"], target["over"]):
                raise HTTPException(409, "That over is closed. Check the next available over.")
            if game is not None and game != target["game"]:
                raise HTTPException(409, "Match has changed.")
            created = db.execute(
                "INSERT INTO predictions VALUES (?,?,?,?,?,NULL) ON CONFLICT DO NOTHING",
                (user, target["game"], innings, over, bucket),
            ).rowcount
            if not created:
                raise HTTPException(409, "Your prediction is already locked.")
            return dict(target, bucket=bucket, points=None)

    def limit(self, scope, count, seconds):
        with self.conn(True) as db:
            now = time.time()
            hits = db.execute(
                "SELECT COUNT(*) AS hits FROM attempts WHERE scope=? AND at>?", (scope, now - seconds)
            ).fetchone()["hits"]
            if hits >= count:
                raise HTTPException(
                    429,
                    f"Limit reached. Try again in {seconds} seconds.",
                    headers={"Retry-After": str(seconds)},
                )
            db.execute("INSERT INTO attempts VALUES (?,?)", (scope, now))

    def message(self, user, text):
        with self.conn(True) as db:
            sent = time.time()
            mid = db.execute("SELECT COALESCE(MAX(id),0)+1 AS next_id FROM chat").fetchone()["next_id"]
            db.execute(
                'INSERT INTO chat(id,"user",text,sent) VALUES (?,?,?,?)', (mid, user["id"], text, sent)
            )
            msg = dict(id=mid, text=text, sent=sent, name=user["name"], userId=user["id"])
            self.emit(db, dict(type="chat", message=msg))
            return msg

    def claim(self):
        with self.conn(True) as db:
            now = time.time()
            row = db.execute(
                "SELECT * FROM balls WHERE commentary IS NULL AND lease<? ORDER BY seq LIMIT 1", (now,)
            ).fetchone()
            if row:
                db.execute("UPDATE balls SET lease=? WHERE seq=?", (now + 45, row["seq"]))
                return json.loads(row["data"])

    def finish(self, seq, line, source):
        with self.conn(True) as db:
            changed = db.execute(
                "UPDATE balls SET commentary=?,source=? WHERE seq=? AND commentary IS NULL",
                (line, source, seq),
            ).rowcount
            if changed:
                self.emit(db, dict(type="commentary", seq=seq, commentary=line, source=source))

    def claim_summary(self):
        with self.conn(True) as db:
            now = time.time()
            row = db.execute(
                "SELECT * FROM summaries WHERE payload IS NULL AND lease<? AND NOT EXISTS "
                "(SELECT 1 FROM planned_deliveries p WHERE p.seq=summaries.seq) ORDER BY seq LIMIT 1",
                (now,)
            ).fetchone()
            if row:
                db.execute("UPDATE summaries SET lease=? WHERE seq=?", (now + 45, row["seq"]))
                return dict(row)

    def save_summary(self, data):
        with self.conn(True) as db:
            changed = db.execute(
                "UPDATE summaries SET payload=? WHERE seq=? AND payload IS NULL",
                (encode(data), data["seq"]),
            ).rowcount
            if changed:
                self.emit(db, dict(data, type="summary"))
