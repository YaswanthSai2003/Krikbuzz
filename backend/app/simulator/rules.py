from .teams import TEAMS

OUTCOMES = ("0", "1", "2", "3", "4", "6", "W", "Wd", "Nb")
OVERS = 20


def innings(number):
    bat = TEAMS[number - 1]
    return dict(
        innings=number,
        team=bat[0],
        name=bat[1],
        runs=0,
        wickets=0,
        legalBalls=0,
        overs="0.0",
        runRate=0,
        extras=0,
        striker=0,
        partner=1,
        thisOver=[],
        overRuns=0,
        bowlers={},
        lastBowler=None,
        partnership={"runs": 0, "balls": 0},
        oversHistory=[],
        shots=[],
        ended=False,
        batters=[dict(name=n, runs=0, balls=0, fours=0, sixes=0, out=False) for n in bat[2]],
    )


def initial(game=1, seq=0):
    return dict(
        id="demo",
        game=game,
        seq=seq,
        innings=1,
        cards=[innings(1)],
        target=None,
        result=None,
        nextPrediction=dict(game=game, innings=1, over=1),
    )
