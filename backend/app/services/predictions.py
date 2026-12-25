from backend.app.simulator.rules import OVERS

BUCKETS = ("0-5", "6-10", "11+")


def points(runs, bucket):
    actual = 0 if runs < 6 else 1 if runs < 11 else 2
    return (10, 3, 0)[abs(actual - BUCKETS.index(bucket))]


def window(state):
    c = state["cards"][-1]
    game, number = state["game"], state["innings"]
    if c["ended"]:
        return dict(game=game + int(number == 2), innings=3 - number, over=1)
    # At 6.0, over seven remains open until its first delivery, including a wide or no-ball.
    started = bool(c["thisOver"]) and not c.get("completeOver")
    nxt = c["legalBalls"] // 6 + 1 + int(started)
    return dict(game=game, innings=number, over=nxt) if nxt <= OVERS else None
