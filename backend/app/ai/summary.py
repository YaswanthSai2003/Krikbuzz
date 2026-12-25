from .commentary import commentary


def candidates_for(balls):
    candidates = sorted(balls, key=lambda b: (b["wicket"], b["runs"]), reverse=True)[:12]
    lines = [f"{b['overs']} · {commentary(b)}" for b in candidates]
    last = balls[-1]
    if len(lines) < 3:
        # A short chase can finish with a single delivery.
        lines.extend(
            [
                f"Target reached by {last['team']}.",
                f"{last['legalBalls']} legal balls used in the chase.",
            ]
        )
    return lines


def render(last, lines, picks):
    valid = (
        isinstance(picks, list)
        and len(picks) == 3
        and all(type(i) is int and 0 <= i < len(lines) for i in picks)
        and len(set(picks)) == 3
    )
    return dict(
        seq=last["seq"],
        game=last["game"],
        innings=last["innings"],
        title=f"{last['team']} finished on {last['totalRuns']}/{last['wickets']} in {last['overs']} overs.",
        highlights=[lines[i] for i in picks] if valid else lines[:3],
        source="model" if valid else "rules",
    )


async def summary(provider, balls):
    lines = candidates_for(balls)
    result = await provider.generate(
        "Rank three distinct highlights from this innings. Use zero-based indices. "
        'Return {"picks":[0,1,2]}.',
        lines,
    )
    return render(balls[-1], lines, result.get("picks"))
