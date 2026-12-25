LINES = {
    "0": ["Dot ball", "No run", "A dot for the bowler"],
    "1": ["A single", "One run", "They take one"],
    "2": ["Two runs", "Back for two", "They pick up two"],
    "3": ["Three runs", "A triple", "Three added to the total"],
    "4": ["Four", "To the rope", "Four more"],
    "6": ["Six", "A maximum", "That’s six"],
    "W": ["Wicket", "A breakthrough", "Out"],
    "Wd": ["Wide", "An extra for a wide", "Wide ball"],
    "Nb": ["No-ball", "An extra for a no-ball", "No-ball called"],
}


def calls_for(ball):
    """Use only this delivery, including its recorded shot direction when available."""
    batter, bowler = ball["batter"], ball["bowler"]
    outcome = ball["outcome"]
    runs = ball["overRuns"]
    total = f"{runs} run" + ("" if runs == 1 else "s")
    if outcome == "W":
        return [f"{bowler} dismisses {batter}", f"{batter} falls to {bowler}"]
    if not ball["legal"]:
        return [f"An extra off {bowler}", "The delivery doesn't count towards the over"]
    if outcome == "0":
        options = [f"{bowler} keeps {batter} scoreless on this ball", "No change to the total"]
    elif outcome == "4":
        options = [f"{batter} adds four to the total", f"A boundary off {bowler}"]
    elif outcome == "6":
        options = [f"{batter} clears the rope", f"{bowler} concedes six"]
    else:
        options = [f"{batter} adds {ball['runs']} to the total"]
    if ball.get("overComplete") or ball.get("inningsEnd"):
        options.append(f"The over ends with {total}")
    else:
        options.append(f"That makes {total} from the over so far")
    if shot := ball.get("shot"):
        region = shot["region"]
        if region == "straight":
            direction = "straight down the ground"
        else:
            direction = ("over " if outcome == "6" else "towards ") + region
        if outcome == "6":
            call = f"{batter} clears the rope {direction}"
        elif outcome == "4":
            where = "straight down the ground" if region == "straight" else f"at {region}"
            call = f"{batter} finds the boundary {where}"
        else:
            call = f"{batter} plays it {direction}"
        options.insert(0, call)
    return options


def commentary(ball, opening=None):
    choices = LINES[ball["outcome"]]
    phrase = opening if opening in choices else choices[0]
    calls = calls_for(ball)
    detail = (
        calls[0]
        if ball.get("shot") and (ball["runs"] >= 4 or ball["seq"] % 2)
        else calls[ball["seq"] % len(calls)]
    )
    return f"{phrase}! {detail}. {ball['team']} {ball['totalRuns']}/{ball['wickets']}."


def fragments(b):
    score = f"{b['team']} {b['totalRuns']}/{b['wickets']}"
    return (LINES[b["outcome"]], calls_for(b), [f"{score}.", f"{score} after {b['overs']} overs."])


def from_parts(parts, options):
    if (
        isinstance(parts, list)
        and len(parts) == 3
        and all(type(i) is int and 0 <= i < len(group) for i, group in zip(parts, options))
    ):
        choices, calls, endings = options
        return f"{choices[parts[0]]}! {calls[parts[1]]}. {endings[parts[2]]}"
    return None


def fallback(b):
    choices = LINES[b["outcome"]]
    return commentary(b, choices[b["seq"] % len(choices)])


async def describe(provider, b):
    choices, calls, endings = fragments(b)
    valid = {f"{op}! {call}. {end}" for op in choices for call in calls for end in endings}
    r = await provider.generate(
        "Compose one lively cricket commentary line from this delivery alone. Choose one opening, "
        "one call and one ending from the supplied fragments, preserving all spelling and punctuation. "
        "Include the zero-based index of each chosen fragment as parts [opening,call,ending]. "
        'Use JSON {"parts":[0,0,0],"line":"<opening>! <call>. <ending>"}. Endings include a period.',
        dict(
            ball={k: b[k] for k in (
                "team", "batter", "bowler", "outcome", "overs",
                "totalRuns", "wickets", "overRuns",
            )},
            shot=b.get("shot"), openings=choices, calls=calls, endings=endings,
        ),
    )
    line = r.get("line")
    if isinstance(line, str) and line.strip() in valid:
        return line.strip(), "model"
    line = from_parts(r.get("parts"), (choices, calls, endings))
    return (line, "model") if line else (fallback(b), "rules")
