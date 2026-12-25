"""Select one independently grounded sentence per private simulated delivery."""

import logging

from . import commentary, summary

log = logging.getLogger("uvicorn.error")
CHOICES = "ABC"


def options_for(ball):
    """Build three alternatives from the same delivery so any valid choice preserves its facts."""
    openings, calls, endings = commentary.fragments(ball)
    return [
        commentary.from_parts([i, (ball["seq"] + i) % len(calls), (ball["seq"] + i) % 2],
                              (openings, calls, endings))
        for i in range(3)
    ]


def selected_index(value):
    # Python booleans are integers but cannot represent a model selection.
    if isinstance(value, str):
        value = value.strip().upper()
        if len(value) == 1 and value in CHOICES:
            return CHOICES.index(value)
        if value in ("0", "1", "2"):
            return int(value)
    if type(value) is int and 0 <= value < len(CHOICES):
        return value
    return None


async def compose(provider, balls, recaps):
    # Reuse the same keys on retry so omissions cannot shift later selections.
    entries = {f"b{i:03}": (b, options_for(b)) for i, b in enumerate(balls, 1)}
    pending = dict(entries)
    pending_recaps = {f"r{i:02}": (seq, lines) for i, (seq, lines) in enumerate(recaps.items(), 1)}
    by_seq = {b["seq"]: b for b in balls}
    lines, highlights = {}, {}
    for attempt in range(2):
        if not pending and not pending_recaps:
            break
        rows = {key: dict(zip(CHOICES, options)) for key, (_, options) in pending.items()}
        candidates = {key: values for key, (_, values) in pending_recaps.items()}
        result = await provider.generate(
            "You are a live cricket commentary editor. Every delivery key has exactly three "
            "fully factual, distinct commentary lines A, B and C. Choose ONE of these letters "
            "independently for EVERY delivery key, favoring expressive calls and recorded shot "
            "directions. Return the complete map of original delivery keys to single letters. "
            "Never skip a key, repeat a key, rename it, return the line text, or use another letter. "
            "For each recap key, choose three distinct zero-based candidate highlight indices. "
            'Exact JSON shape: {"balls":{"b001":"A","b002":"C"},"recaps":{"r01":[0,2,1]}}. '
            "The example keys are illustrative: use all and only the actual keys supplied. "
            "If the recap map is empty, return an empty recaps object.",
            {"deliveries": rows, "recaps": candidates},
            max_tokens=8192,
            timeout=45,
            purpose="batch",
        )
        if not result:
            log.warning("Commentary batch response unavailable; %d deliveries and %d recaps pending.",
                        len(pending), len(pending_recaps))
            # Let the provider cooldown expire before requesting more work.
            break
        selected = result.get("balls")
        if isinstance(selected, dict):
            for key, (ball, options) in list(pending.items()):
                index = selected_index(selected.get(key))
                if index is not None:
                    lines[ball["seq"]] = (options[index], "model")
                    del pending[key]
        selected_recaps = result.get("recaps")
        if isinstance(selected_recaps, dict):
            for key, (seq, candidates) in list(pending_recaps.items()):
                recap = summary.render(by_seq[seq], candidates, selected_recaps.get(key))
                if recap["source"] == "model":
                    highlights[seq] = recap
                    del pending_recaps[key]
        log.info("Commentary batch attempt %d: %d/%d verified, %d awaiting selection; recaps %d/%d.",
                 attempt + 1, len(lines), len(balls), len(pending), len(highlights), len(recaps))
    if pending or pending_recaps:
        log.warning("Commentary batch incomplete: %d delivery lines, %d recaps require rules fallback.",
                    len(pending), len(pending_recaps))
    for ball, _ in pending.values():
        lines[ball["seq"]] = (commentary.fallback(ball), "rules")
    for seq, candidates in pending_recaps.values():
        highlights[seq] = summary.render(by_seq[seq], candidates, None)
    return lines, highlights
