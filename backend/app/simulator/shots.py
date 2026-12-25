"""Directions in the demo are simulated at delivery time and saved with the score."""

from random import Random

# Clockwise from straight down the ground as viewed by the striker.
SECTORS = (
    ("straight", -12, 12),
    ("long-off", 13, 35),
    ("extra cover", 36, 65),
    ("point", 66, 98),
    ("third man", 99, 146),
    ("fine leg", -146, -111),
    ("square leg", -110, -79),
    ("midwicket", -78, -40),
    ("long-on", -39, -13),
)


def shot(seq, outcome):
    if outcome not in ("1", "2", "3", "4", "6"):
        return None
    # The sequence determines direction independently from the draw for runs.
    rng = Random(f"demo-shot-{seq}")
    region, start, stop = rng.choice(SECTORS)
    return {"angle": rng.randint(start, stop), "region": region}
