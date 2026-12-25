"""A small deterministic cricket engine. The simulator chooses an outcome separately."""

from random import choices

from backend.app.services.predictions import window

from .rules import OUTCOMES, OVERS, initial, innings
from .shots import shot
from .teams import TEAMS


def draw():
    return choices(OUTCOMES, weights=[28, 34, 10, 1, 12, 7, 5, 2, 1])[0]


def deliver(state, outcome):
    """Mutate a deserialised match. Never reset the global sequence across games."""
    if outcome not in OUTCOMES:
        raise ValueError("Unknown outcome")
    if state["cards"][-1]["ended"]:
        if state["innings"] == 2:
            state.update(initial(state["game"] + 1, state["seq"]))
        else:
            state["innings"] = 2
            state["cards"].append(innings(2))
    c = state["cards"][-1]
    if c.get("completeOver"):
        c.update(thisOver=[], overRuns=0)
    state["seq"] += 1
    over = c["legalBalls"] // 6 + 1
    bowler = TEAMS[2 - state["innings"]][2][10 - (over - 1) % 5]
    batter = c["batters"][c["striker"]]
    legal = outcome not in ("Wd", "Nb")
    wicket = outcome == "W"
    runs = int(outcome) if outcome.isdigit() else int(not legal)
    # A pre-upgrade innings may lack these totals. Leave it unlabelled until
    # the next innings instead of displaying partial bowling figures as totals.
    c["lastBowler"] = bowler
    if "bowlers" in c:
        figures = c["bowlers"].setdefault(bowler, {"runs": 0, "balls": 0, "wickets": 0})
        figures["runs"] += runs
        figures["balls"] += int(legal)
        figures["wickets"] += int(wicket)
    if wicket:
        c["partnership"] = {"runs": 0, "balls": 0}
    elif "partnership" in c:
        c["partnership"]["runs"] += runs
        c["partnership"]["balls"] += int(legal)
    contact = shot(state["seq"], outcome)
    if contact:
        c.setdefault("shots", []).append([contact["angle"], runs])
    c["thisOver"].append(outcome)
    c["overRuns"] += runs
    c["runs"] += runs
    c["legalBalls"] += int(legal)
    c["extras"] += int(not legal)
    batter["balls"] += int(legal)
    if wicket:
        batter["out"] = True
        c["wickets"] += 1
        if c["wickets"] < 10:
            c["striker"] = c["wickets"] + 1
    elif legal:
        batter["runs"] += runs
        batter["fours"] += int(runs == 4)
        batter["sixes"] += int(runs == 6)
        if runs % 2:
            c["striker"], c["partner"] = c["partner"], c["striker"]
    completed, remainder = divmod(c["legalBalls"], 6)
    c["overs"] = f"{completed}.{remainder}"
    c["runRate"] = round(c["runs"] * 6 / c["legalBalls"], 2) if c["legalBalls"] else 0
    c["completeOver"] = legal and remainder == 0
    if c["completeOver"]:
        c.setdefault("oversHistory", []).append(c["overRuns"])
        c["striker"], c["partner"] = c["partner"], c["striker"]
    chased = state["innings"] == 2 and c["runs"] >= state["target"]
    c["ended"] = completed == OVERS or c["wickets"] == 10 or chased
    if c["ended"] and state["innings"] == 1:
        state["target"] = c["runs"] + 1
    elif c["ended"]:
        diff = state["target"] - 1 - c["runs"]
        if chased:
            left = 10 - c["wickets"]
            state["result"] = f"Australia won by {left} wicket" + ("s" if left != 1 else "")
        elif diff:
            state["result"] = f"India won by {diff} run" + ("s" if diff != 1 else "")
        else:
            state["result"] = "Match tied"
    state["nextPrediction"] = window(state)
    return dict(
        type="ball",
        matchId="demo",
        game=state["game"],
        seq=state["seq"],
        innings=state["innings"],
        team=c["team"],
        over=over,
        outcome=outcome,
        shot=contact,
        batter=batter["name"],
        bowler=bowler,
        runs=runs,
        wicket=wicket,
        legal=legal,
        extras=int(not legal),
        totalRuns=c["runs"],
        wickets=c["wickets"],
        overs=c["overs"],
        legalBalls=c["legalBalls"],
        runRate=c["runRate"],
        overRuns=c["overRuns"],
        overComplete=c["completeOver"],
        inningsEnd=c["ended"],
        nextPrediction=state["nextPrediction"],
        result=state["result"],
    )
