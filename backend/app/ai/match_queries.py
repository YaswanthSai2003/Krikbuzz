"""A read-only query language over the published match snapshot.

The LLM selects a query, never SQL, numbers to display or arbitrary answer text.
Only the server computes statistics, validates arguments and formats results.
"""
from collections import defaultdict
from math import isfinite

from backend.app.simulator.rules import OUTCOMES
from backend.app.simulator.teams import TEAMS


# field -> display label. Every other field is a filter or row identity.
METRICS = {
    "batting": dict(runs="runs", balls="balls faced", fours="fours", sixes="sixes",
                    boundaries="boundaries", strike_rate="strike rate"),
    "bowling": dict(wickets="wickets", runs="runs conceded", balls="legal balls",
                    economy="economy", dots="dot balls", extras="extras"),
    "innings": dict(runs="runs", wickets="wickets lost", balls="legal balls", extras="extras",
                    rate="run rate", fours="fours", sixes="sixes", boundaries="boundaries",
                    remaining="balls remaining", partnership="current partnership runs"),
    "overs": dict(runs="runs", wickets="wickets", balls="legal balls", extras="extras",
                  fours="fours", sixes="sixes", dots="dot balls"),
    "partnerships": dict(runs="runs", balls="legal balls"),
    "deliveries": dict(runs="total delivery runs", batting_runs="batter runs", extras="extras",
                       score="team score", wickets="team wickets", seq="delivery sequence"),
}
IDENTITIES = {
    "batting": ("player", "team", "innings", "out"),
    "bowling": ("player", "team", "innings"),
    "innings": ("team", "innings", "overs", "ended"),
    "overs": ("team", "innings", "over", "complete"),
    "partnerships": ("team", "innings", "stand", "ended"),
    "deliveries": ("team", "innings", "over", "batter", "bowler", "outcome", "legal",
                   "wicket", "ball"),
}
SCHEMA = {
    table: {"fields": list(metrics), "labels": metrics, "filters": list(IDENTITIES[table]) + list(metrics)}
    for table, metrics in METRICS.items()
}


def build_tables(state, balls):
    """Use committed scorecards and the same game's committed ball log only."""
    tables = {key: [] for key in METRICS}
    bowlers, overs, stands = {}, {}, {}
    wicket_number = defaultdict(lambda: 1)
    team_by_player = {player: team for team, _, roster in TEAMS for player in roster}
    for card in state["cards"]:
        team, innings = card["team"], card["innings"]
        fours = sum(p["fours"] for p in card["batters"])
        sixes = sum(p["sixes"] for p in card["batters"])
        tables["innings"].append(dict(
            team=team, innings=innings, runs=card["runs"], wickets=card["wickets"],
            balls=card["legalBalls"], extras=card["extras"], rate=card["runRate"],
            overs=card["overs"], ended=card["ended"], fours=fours, sixes=sixes,
            boundaries=fours + sixes, remaining=0 if card["ended"] else 120-card["legalBalls"],
            partnership=card.get("partnership", {}).get("runs"),
        ))
        for p in card["batters"]:
            # A batter who has never faced a legal delivery is not a low scorer.
            if not p["balls"] and not p["out"]:
                continue
            tables["batting"].append(dict(
                player=p["name"], team=team, innings=innings, runs=p["runs"], balls=p["balls"],
                fours=p["fours"], sixes=p["sixes"], boundaries=p["fours"]+p["sixes"],
                strike_rate=round(100*p["runs"]/p["balls"], 2) if p["balls"] else None,
                out=p["out"],
            ))
    for b in balls:
        team, inning, over = b["team"], b["innings"], b["over"]
        legal, runs = int(b["legal"]), b["runs"]
        extras, wicket = b["extras"], int(b["wicket"])
        bowler = bowlers.setdefault((inning, b["bowler"]), dict(
            player=b["bowler"], team=team_by_player[b["bowler"]], innings=inning,
            runs=0, balls=0, wickets=0, dots=0, extras=0,
        ))
        for k, v in (("runs", runs), ("balls", legal), ("wickets", wicket),
                     ("dots", int(legal and runs == 0)), ("extras", extras)):
            bowler[k] += v
        o = overs.setdefault((inning, over), dict(
            team=team, innings=inning, over=over, runs=0, wickets=0, balls=0,
            extras=0, fours=0, sixes=0, dots=0, complete=False,
        ))
        for k, v in (("runs", runs), ("balls", legal), ("wickets", wicket), ("extras", extras),
                     ("fours", int(b["outcome"] == "4")), ("sixes", int(b["outcome"] == "6")),
                     ("dots", int(legal and runs == 0))):
            o[k] += v
        o["complete"] = b["overComplete"]
        stand = stands.setdefault((inning, wicket_number[inning]), dict(
            team=team, innings=inning, stand=wicket_number[inning], runs=0, balls=0, ended=False,
        ))
        stand["runs"] += runs
        stand["balls"] += legal
        if wicket or b["inningsEnd"]:
            stand["ended"] = True
            wicket_number[inning] += 1
        tables["deliveries"].append(dict(
            team=team, innings=inning, over=over, seq=b["seq"], batter=b["batter"],
            bowler=b["bowler"], outcome=b["outcome"], legal=b["legal"], wicket=b["wicket"],
            ball=b["overs"], runs=runs, batting_runs=runs if legal else 0, extras=extras,
            score=b["totalRuns"], wickets=b["wickets"],
        ))
    for row in bowlers.values():
        row["economy"] = round(6*row["runs"]/row["balls"], 2) if row["balls"] else None
    tables["bowling"] = list(bowlers.values())
    tables["overs"] = list(overs.values())
    tables["partnerships"] = list(stands.values())
    return tables


def same(actual, expected):
    if isinstance(actual, str) and isinstance(expected, str):
        return actual.casefold() == expected.casefold()
    if type(actual) in (int, float) and type(expected) in (int, float):
        return actual == expected
    return type(actual) is type(expected) and actual == expected


def valid_filter(value):
    if type(value) in (int, float):
        return abs(value) <= 10**9 and isfinite(value)
    if type(value) in (str, bool):
        return not isinstance(value, str) or len(value) <= 80
    if isinstance(value, list):
        return 1 <= len(value) <= 12 and all(type(v) in (str, int, float, bool) and valid_filter(v) for v in value)
    if isinstance(value, dict):
        return len(value) == 1 and next(iter(value)) in ("gt", "gte", "lt", "lte") and all(
            type(v) in (int, float) and abs(v) <= 10**9 and isfinite(v) for v in value.values()
        )
    return False


def filter_type(key, value):
    if isinstance(value, dict):
        return key not in {"player", "team", "batter", "bowler", "outcome", "ball", "overs",
                           "out", "ended", "complete", "legal", "wicket"}
    values = value if isinstance(value, list) else [value]
    if key in {"out", "ended", "complete", "legal", "wicket"}:
        return all(type(v) is bool for v in values)
    if key in {"player", "team", "batter", "bowler", "outcome", "ball", "overs"}:
        return all(isinstance(v, str) for v in values)
    return all(type(v) in (int, float) for v in values)


def matches(actual, expected):
    if isinstance(expected, list):
        return any(same(actual, v) for v in expected)
    if isinstance(expected, dict):
        if type(actual) not in (int, float):
            return False
        op, value = next(iter(expected.items()))
        return {"gt": actual>value, "gte": actual>=value, "lt": actual<value, "lte": actual<=value}[op]
    return same(actual, expected)


def label(table, row):
    team = row["team"]
    if table in ("batting", "bowling"):
        return f"{row['player']} ({team})"
    if table == "overs":
        return f"{team} over {row['over']}" + ("" if row["complete"] else " (in progress/shortened)")
    if table == "partnerships":
        return f"{team} wicket stand {row['stand']}" + ("" if row["ended"] else " (ongoing)")
    if table == "deliveries":
        return f"{team} delivery #{row['seq']} ({row['ball']} overs; {row['bowler']} to {row['batter']}, {row['outcome']})"
    return f"{team} innings {row['innings']} ({row['overs']} overs)"


def format_value(value):
    return f"{value:.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


def execute(query, tables):
    """Return a grounded answer or None; never evaluate code or use arbitrary field names."""
    if not isinstance(query, dict) or not set(query) <= {
        "table", "op", "metric", "filters", "fields", "limit", "direction"
    }:
        return None
    table, op = query.get("table"), query.get("op")
    if not isinstance(table, str) or table not in tables or not isinstance(op, str) or op not in {
        "min", "max", "rank", "list", "sum", "count", "avg", "difference"
    }:
        return None
    metrics = METRICS[table]
    filters = query.get("filters", {})
    if not isinstance(filters, dict) or not set(filters) <= set(SCHEMA[table]["filters"]):
        return None
    if any(not valid_filter(v) or not filter_type(k, v) for k, v in filters.items()):
        return None
    if "outcome" in filters:
        outcomes = filters["outcome"] if isinstance(filters["outcome"], list) else [filters["outcome"]]
        if not all(isinstance(v, str) and v in OUTCOMES for v in outcomes):
            return None
    for key, value in filters.items():
        if key in ("player", "team", "innings", "batter", "bowler", "over", "stand") and not isinstance(value, dict):
            values = value if isinstance(value, list) else [value]
            if not all(any(same(row.get(key), v) for row in tables[table]) for v in values):
                return None
    rows = [r for r in tables[table] if all(matches(r.get(k), v) for k, v in filters.items())]
    # An empty filter can yield a count of zero only after the entity and innings are validated.
    if not rows:
        if op == "count" and tables[table] and filters:
            return f"Matching {table}: 0."
        return None
    limit = query.get("limit", 6)
    if type(limit) is not int or not 1 <= limit <= 12:
        return None
    if op == "count":
        return f"Matching {table}: {len(rows)}."
    if op == "list":
        fields = query.get("fields", list(metrics)[:3])
        if not isinstance(fields, list) or not 1 <= len(fields) <= 6 or any(
            not isinstance(f, str) or f not in metrics for f in fields
        ):
            return None
        return "; ".join(
            f"{label(table, r)} — " + ", ".join(
                f"{metrics[f]}: {format_value(r[f]) if r[f] is not None else 'not available'}" for f in fields
            ) for r in rows[:limit]
        ) + (f"; showing {limit} of {len(rows)}." if len(rows)>limit else ".")
    metric = query.get("metric")
    if not isinstance(metric, str) or metric not in metrics:
        return None
    rows = [r for r in rows if type(r[metric]) in (int, float)]
    if not rows:
        return None
    name = metrics[metric]
    if op in ("sum", "avg", "difference"):
        # Rate and cumulative snapshot sums do not have cricket meaning.
        if op == "sum" and (metric in ("strike_rate", "economy", "rate", "score", "seq", "remaining")
                            or (table=="deliveries" and metric=="wickets")):
            return None
        values = [r[metric] for r in rows]
        if op == "difference":
            if len(rows) != 2:
                return None
            return (f"{label(table, rows[0])}: {format_value(values[0])} {name}; "
                    f"{label(table, rows[1])}: {format_value(values[1])} {name}. "
                    f"Difference: {format_value(abs(values[0]-values[1]))}.")
        value = sum(values) if op == "sum" else sum(values)/len(values)
        scope = label(table, rows[0]) if len(rows)==1 else f"{len(rows)} matching {table} records"
        return f"{'Total' if op == 'sum' else 'Average'} {name} ({scope}): {format_value(value)}."
    direction = query.get("direction", "desc")
    if direction not in ("asc", "desc"):
        return None
    if op in ("min", "max"):
        extreme = (min if op=="min" else max)(r[metric] for r in rows)
        tied = [r for r in rows if r[metric] == extreme]
        return (f"{'Lowest' if op == 'min' else 'Highest'} {name} — "
                + ", ".join(label(table, r) for r in tied) + f": {format_value(extreme)}.")
    ordered = sorted(rows, key=lambda r: r[metric], reverse=direction=="desc")[:limit]
    return f"{name.capitalize()} ranking — " + "; ".join(
        f"{label(table, r)}: {format_value(r[metric])}" for r in ordered
    ) + "."
