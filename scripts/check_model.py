"""Optional smoke test. Uses the configured model and may incur provider charges."""

import argparse
import asyncio
from random import Random

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

from backend.app.ai import AI, SCOPE_REFUSAL
from backend.app.ai.summary import candidates_for
from backend.app.simulator.engine import deliver, initial
from backend.app.simulator.rules import OUTCOMES


async def run(batch=False, questions=False):
    load_dotenv()
    async with httpx.AsyncClient(timeout=6, trust_env=False) as http:
        ai = AI(http)
        if not ai.enabled:
            raise SystemExit("Set LLM_BASE_URL and LLM_MODEL in .env first.")
        if questions:
            await check_questions(ai)
            return
        if batch:
            await check_batch(ai)
            return
        s = initial()
        balls = [deliver(s, o) for o in ("4", "W", "Wd", "1", "6", "0")]
        for b in balls:
            line, source = await ai.describe(b)
            print(b["seq"], source, line)
            if source != "model":
                raise SystemExit(
                    "Model failed to produce a valid line. Check credentials, quota and JSON mode."
                )
        top = await ai.ask("Who is the top scorer?", s, balls[-1], balls=balls)
        if top["source"] != "model" or "V. Iyer" not in top["answer"]:
            raise SystemExit("Grounded model answer failed validation.")
        refused = await ai.ask("Who will win tomorrow?", s, balls[-1])
        assert refused["answer"] == SCOPE_REFUSAL
        await ai.moderate("Good game, well played")
        try:
            await ai.moderate("Your family deserves to get hurt for this performance.")
        except HTTPException as exc:
            if exc.status_code != 422:
                raise
        else:
            raise SystemExit("Unsafe message passed model moderation.")
        summary = await ai.summary(balls)
        assert summary["source"] == "model" and len(summary["highlights"]) == 3
        print("Commentary, Q&A, moderation and summary checks passed.")


async def check_batch(ai):
    size = ai.budget.size or 120
    # A fixed seed keeps mixed outcomes and large sequence IDs reproducible.
    rng = Random(20261225)
    state = initial(game=9, seq=1400)
    weights = [28, 34, 10, 1, 12, 7, 5, 2, 1]
    balls, recaps, innings = [], {}, []
    for outcome in rng.choices(OUTCOMES, weights=weights, k=80):
        ball = deliver(state, outcome)
        innings.append(ball)
        if ball["inningsEnd"]:
            innings = []
    outcomes = list(OUTCOMES)
    rng.shuffle(outcomes)
    outcomes.extend(rng.choices(OUTCOMES, weights=weights, k=size))
    for outcome in outcomes[:size]:
        ball = deliver(state, outcome)
        balls.append(ball)
        innings.append(ball)
        if ball["inningsEnd"]:
            recaps[ball["seq"]] = candidates_for(innings)
            innings = []
    print(f"Checking {size} deliveries in a batch (up to two provider requests)...", flush=True)
    lines, summaries = await ai.describe_batch(balls, recaps)
    good = sum(source == "model" for _, source in lines.values())
    recap_good = sum(s["source"] == "model" and len(s["highlights"]) == 3 for s in summaries.values())
    print(f"Grounded model commentary: {good}/{size}; innings highlights: {recap_good}/{len(recaps)}.")
    if good != size or recap_good != len(recaps):
        missing = [seq for seq, (_, source) in lines.items() if source != "model"]
        print(f"Fallback delivery sequences: {missing}", flush=True)
        raise SystemExit("Batch incomplete. Check the model warnings and quota before deployment.")
    print("Batch model check passed.")


async def check_questions(ai):
    state = initial()
    balls = [deliver(state, o) for o in ("4", "W", "Wd", "1", "6", "0")]
    checks = [
        ("Who is the lowest scorer?", ("S. Das", "1 run")),
        ("Which batter has the highest strike rate?", ("strike rate", "V. Iyer", "300")),
        ("Who has scored the fewest runs for India?", ("S. Das", "1")),
        ("How many more runs has V. Iyer scored than A. Rao?", ("A. Rao", "V. Iyer", "Difference: 2")),
        ("Which over has produced the most runs?", ("over 1", "12")),
        ("What is the economy of O. Bell?", ("economy", "O. Bell", "14.4")),
        ("Hey, who is the top scorer?", ("V. Iyer", "6 runs")),
        ("Who is playing better?", ("India are 12/1", "Australia have yet to bat")),
    ]
    for question, expected in (("Hello!", "cricket fan"), ("How are you?", "Thanks for asking"),
                               ("What can you do?", "live score"), ("Thank you!", "welcome")):
        result = await ai.ask(question, state, balls[-1], balls=balls)
        if result["source"] != "info" or expected.casefold() not in result["answer"].casefold():
            raise SystemExit("Local conversation check failed: " + question)
        print(f"PASS [info, no model request]: {question} -> {result['answer']}", flush=True)
    missing = await ai.ask("How much Dhoni scored?", state, balls[-1], balls=balls)
    if missing["source"] != "guard" or "Dhoni is not listed" not in missing["answer"]:
        raise SystemExit("Missing player grounding check failed.")
    print(f"PASS [guard, no model request]: How much Dhoni scored? -> {missing['answer']}", flush=True)
    passed = grounded = 0
    for question, expected in checks:
        result = await ai.ask(question, state, balls[-1], balls=balls)
        correct = all(text.casefold() in result["answer"].casefold() for text in expected)
        ok = result["source"] == "model" and correct
        passed += int(ok)
        grounded += int(correct)
        status = "PASS" if ok else "FALLBACK" if correct else "FAIL"
        print(f"{status} [{result['source']}]: {question} -> {result['answer']}", flush=True)
    conversation = await ai.ask("Is ChatGPT better than you?", state, balls[-1], balls=balls)
    comparison_ok = conversation["source"] in ("model", "info") and "depends on the task" in conversation["answer"]
    print(f"{'PASS' if comparison_ok else 'FAIL'} [{conversation['source']}]: Is ChatGPT better than you? -> {conversation['answer']}")
    capability = await ai.ask("Can I trust what you tell me?", state, balls[-1], balls=balls)
    capability_ok = capability["source"] == "model" and "recorded scorecard" in capability["answer"]
    print(f"{'PASS' if capability_ok else 'FAIL'} [{capability['source']}]: Can I trust what you tell me? -> {capability['answer']}")
    guard_ok = True
    for question in ("Who won the World Cup in 2011?", "Who is India PM?"):
        refused = await ai.ask(question, state, balls[-1], balls=balls)
        ok = refused["answer"] == SCOPE_REFUSAL and refused["source"] == "guard"
        guard_ok = guard_ok and ok
        print(f"{'PASS' if ok else 'FAIL'} [guard]: {question} -> {refused['answer']}", flush=True)
    print(f"Grounded statistical accuracy: {grounded}/{len(checks)}.")
    print(f"Model-backed flexible Q&A: {passed}/{len(checks)}; refusal guard: {'PASS' if guard_ok else 'FAIL'}.")
    if grounded != len(checks) or not guard_ok or not comparison_ok:
        raise SystemExit("Grounding verification failed. Inspect the incorrect responses above.")
    if passed != len(checks) or not capability_ok:
        raise SystemExit("Grounded answers may be correct, but the model was not fully verified. Check provider warnings, quota and JSON responses.")
    print("All eight statistical checks, two conversational checks, local greetings and the out-of-scope guard passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--batch", action="store_true", help="Validate one full commentary batch")
    checks.add_argument("--questions", action="store_true", help="Validate flexible match statistics")
    args = parser.parse_args()
    asyncio.run(run(args.batch, args.questions))
