"""Private lookahead plans and shared inference accounting.

All methods that modify a plan use the match transaction lock. Inference runs
after the transaction is released. Neither plans nor usage rows are public events.
"""
import json
import logging
import time
from uuid import uuid4

from backend.app.ai.summary import candidates_for
from backend.app.simulator import engine as cricket

log = logging.getLogger("uvicorn.error")


def encode(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


class BatchJobs:
    batch_size = 0

    def configure_batches(self, size):
        self.batch_size = size
        with self.conn(True) as db:
            if not size:
                db.execute("DELETE FROM planned_deliveries")
                db.execute("DELETE FROM ai_batches")
                return
            # A shared revision marker prevents duplicate repairs across workers and restarts.
            revision = db.execute("SELECT revision FROM ai_protocol WHERE id=1").fetchone()
            if not revision or revision["revision"] < 2:
                self.requeue_legacy_rules(db, size)
                db.execute(
                    "INSERT INTO ai_protocol(id,revision) VALUES(1,2) "
                    "ON CONFLICT(id) DO UPDATE SET revision=excluded.revision"
                )

    def requeue_legacy_rules(self, db, size):
        head = self.state(db)["seq"]
        # Only replace fallback commentary. Published scores and model selections are immutable here.
        published = list(db.execute(
            "SELECT b.seq,b.data FROM balls b WHERE b.seq>? AND b.source='rules' "
            "AND NOT EXISTS (SELECT 1 FROM planned_deliveries p WHERE p.seq=b.seq) ORDER BY b.seq",
            (max(0, head-40),),
        ))
        future = list(db.execute(
            "SELECT p.seq,p.data FROM planned_deliveries p JOIN ai_batches a ON p.batch_id=a.id "
            "WHERE p.seq>? AND p.source='rules' AND a.completed=1 ORDER BY p.seq", (head,)
        ))
        for i in range(0, len(published)+len(future), size):
            chunk = (published+future)[i:i+size]
            identity = uuid4().hex
            db.execute("INSERT INTO ai_batches(id,first_seq) VALUES (?,?)", (identity, chunk[0]["seq"]))
            for row in chunk:
                if row["seq"] > head:
                    # Keep the original planned delivery and recap candidates.
                    db.execute(
                        "UPDATE planned_deliveries SET batch_id=?,line=NULL,source=NULL,recap=NULL WHERE seq=?",
                        (identity, row["seq"]),
                    )
                else:
                    data = json.loads(row["data"])
                    data.pop("timestamp", None)
                    db.execute(
                        "INSERT INTO planned_deliveries(seq,batch_id,data) VALUES (?,?,?)",
                        (row["seq"], identity, encode(data)),
                    )
        self.clean_batches(db)
        if published or future:
            log.info("Commentary protocol upgraded: queued %d recent and %d future rules lines for repair.",
                     len(published), len(future))

    @staticmethod
    def discard_future(db, head):
        db.execute("DELETE FROM planned_deliveries WHERE seq>?", (head,))
        BatchJobs.clean_batches(db)

    @staticmethod
    def clean_batches(db):
        db.execute(
            "DELETE FROM ai_batches WHERE NOT EXISTS "
            "(SELECT 1 FROM planned_deliveries p WHERE p.batch_id=ai_batches.id)"
        )

    def extend_plan(self, db, state, threshold):
        """Append one batch when fewer than threshold unreleased deliveries remain."""
        if not self.batch_size:
            return
        head = state["seq"]
        count = db.execute(
            "SELECT COUNT(*) AS n FROM planned_deliveries WHERE seq>?", (head,)
        ).fetchone()["n"]
        if count >= threshold:
            return
        future = [
            json.loads(r["data"])
            for r in db.execute("SELECT data FROM planned_deliveries WHERE seq>? ORDER BY seq", (head,))
        ]
        # Work on a copy. The published match is only advanced by tick().
        simulated = json.loads(encode(state))
        for ball in future:
            if cricket.deliver(simulated, ball["outcome"]) != ball:
                # Handles a changed simulator implementation or an invalid old plan.
                self.discard_future(db, head)
                simulated = json.loads(encode(state))
                future = []
                break
        identity = uuid4().hex
        db.execute(
            "INSERT INTO ai_batches(id,first_seq) VALUES (?,?)",
            (identity, simulated["seq"] + 1),
        )
        for _ in range(self.batch_size):
            ball = cricket.deliver(simulated, cricket.draw())
            future.append(ball)
            recap = None
            if ball["inningsEnd"]:
                # Restrict recap candidates to this innings, up to its final delivery.
                prior = [
                    json.loads(r["data"])
                    for r in db.execute(
                        "SELECT data FROM balls WHERE game=? AND innings=? ORDER BY seq",
                        (ball["game"], ball["innings"]),
                    )
                ]
                innings = prior + [
                    b for b in future if b["game"] == ball["game"] and b["innings"] == ball["innings"]
                ]
                recap = encode(candidates_for(innings))
            db.execute(
                "INSERT INTO planned_deliveries(seq,batch_id,data,recap_candidates) VALUES (?,?,?,?)",
                (ball["seq"], identity, encode(ball), recap),
            )

    def claim_batch(self, prefetch=True):
        with self.conn(True) as db:
            if prefetch:
                self.extend_plan(db, self.state(db), min(45, self.batch_size))
            now = time.time()
            row = db.execute(
                "SELECT id FROM ai_batches WHERE completed=0 AND lease<? ORDER BY first_seq LIMIT 1",
                (now,),
            ).fetchone()
            if not row:
                return None
            lease = now + 180
            db.execute("UPDATE ai_batches SET lease=? WHERE id=?", (lease, row["id"]))
            rows = list(db.execute(
                "SELECT * FROM planned_deliveries WHERE batch_id=? ORDER BY seq", (row["id"],)
            ))
            return (
                row["id"], lease,
                [json.loads(r["data"]) for r in rows],
                {r["seq"]: json.loads(r["recap_candidates"]) for r in rows if r["recap_candidates"]},
            )

    def finish_batch(self, identity, lease, lines, recaps):
        with self.conn(True) as db:
            changed = db.execute(
                "UPDATE ai_batches SET completed=1 WHERE id=? AND lease=? AND completed=0",
                (identity, lease),
            ).rowcount
            if not changed:
                return
            head = self.state(db)["seq"]
            rows = list(db.execute(
                "SELECT * FROM planned_deliveries WHERE batch_id=? ORDER BY seq", (identity,)
            ))
            for row in rows:
                seq = row["seq"]
                line, source = lines[seq]
                recap = recaps.get(seq)
                if seq > head:
                    db.execute(
                        "UPDATE planned_deliveries SET line=?,source=?,recap=? WHERE seq=?",
                        (line, source, encode(recap) if recap else None, seq),
                    )
                    continue
                # A simulation override may invalidate the plan while the provider is responding.
                actual = db.execute("SELECT data FROM balls WHERE seq=?", (seq,)).fetchone()
                if actual:
                    published = json.loads(actual["data"])
                    published.pop("timestamp", None)
                    if published == json.loads(row["data"]):
                        if source == "model":
                            updated = db.execute(
                                "UPDATE balls SET commentary=?,source=? WHERE seq=?",
                                (line, source, seq),
                            ).rowcount
                            if updated:
                                self.emit(db, dict(type="commentary", seq=seq, commentary=line, source=source))
                        if recap:
                            self.publish_recap(db, recap)
                db.execute("DELETE FROM planned_deliveries WHERE seq=?", (seq,))
            self.clean_batches(db)

    def publish_recap(self, db, recap):
        changed = db.execute(
            "UPDATE summaries SET payload=? WHERE seq=? AND payload IS NULL",
            (encode(recap), recap["seq"]),
        ).rowcount
        if changed:
            self.emit(db, dict(recap, type="summary"))

    def reserve_ai(self, purpose, budget):
        # Use rolling windows, which are conservative across provider reset zones.
        with self.conn(True) as db:
            now = time.time()
            cooldown = db.execute("SELECT until_at FROM ai_cooldown WHERE id=1").fetchone()
            if cooldown and cooldown["until_at"] > now:
                return False
            db.execute("DELETE FROM ai_requests WHERE at<=?", (now - 86400,))
            counts = {r["kind"]: r["n"] for r in db.execute(
                "SELECT kind,COUNT(*) AS n FROM ai_requests GROUP BY kind"
            )}
            if sum(counts.values()) >= budget.daily:
                return False
            ceiling = budget.batch_daily if purpose == "batch" else budget.daily - budget.batch_daily
            if counts.get(purpose, 0) >= ceiling:
                return False
            minute = {r["kind"]: r["n"] for r in db.execute(
                "SELECT kind,COUNT(*) AS n FROM ai_requests WHERE at>? GROUP BY kind", (now - 60,)
            )}
            if sum(minute.values()) >= budget.rpm:
                return False
            # Leave room for the next batch while a chat burst is ongoing.
            if purpose != "batch" and minute.get("interactive", 0) >= budget.rpm - 1:
                return False
            db.execute("INSERT INTO ai_requests(kind,at) VALUES (?,?)", (purpose, now))
            return True

    def backoff_ai(self, seconds):
        with self.conn(True) as db:
            until = time.time() + seconds
            db.execute(
                "INSERT INTO ai_cooldown(id,until_at) VALUES (1,?) ON CONFLICT(id) DO UPDATE SET "
                "until_at=CASE WHEN ai_cooldown.until_at>excluded.until_at THEN ai_cooldown.until_at "
                "ELSE excluded.until_at END",
                (until,),
            )

    def quota_status(self, budget):
        now = time.time()
        with self.conn() as db:
            counts = {r["kind"]: r["n"] for r in db.execute(
                "SELECT kind,COUNT(*) AS n FROM ai_requests WHERE at>? GROUP BY kind", (now - 86400,)
            )}
            return dict(
                batchSize=budget.size,
                dailyLimit=budget.daily,
                used=sum(counts.values()),
                batchUsed=counts.get("batch", 0),
                batchLimit=budget.batch_daily,
                interactiveRemaining=max(0, budget.daily-budget.batch_daily-counts.get("interactive", 0)),
            )
