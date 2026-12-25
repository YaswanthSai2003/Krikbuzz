"""Local-only end-to-end check. Creates one synthetic fan and posts a message in a temporary test match."""

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright


def wait_until(page, condition, timeout=12000):
    # Evaluate the function directly so the page can keep its strict CSP.
    deadline = time.monotonic() + timeout / 1000
    while time.monotonic() < deadline:
        if page.evaluate(condition):
            return
        page.wait_for_timeout(100)
    raise AssertionError(condition)


def check_live_layout(page):
    # Sample each rendered frame, including the short delivery animation,
    # rather than testing only the final settled geometry.
    result = page.evaluate("""() => new Promise(resolve => {
        const feed = document.querySelector('.feedGroup')
        const card = document.querySelector('#live')
        const rounds = document.querySelector('.over .rounds')
        const root = document.documentElement
        const initial = [feed.clientHeight, card.offsetHeight, rounds.clientWidth, root.clientWidth]
        let previous = feed.querySelector('[data-delivery]')?.dataset.delivery
        let changes = 0, maxShift = 0, overflow = false
        const start = performance.now()
        let lastUpdate = start
        function frame(now) {
            const seq = feed.querySelector('[data-delivery]')?.dataset.delivery
            if (seq !== previous) { changes++; previous = seq; lastUpdate = now }
            const current = [feed.clientHeight, card.offsetHeight, rounds.clientWidth, root.clientWidth]
            maxShift = Math.max(maxShift, ...current.map((x, i) => Math.abs(x - initial[i])))
            overflow ||= getComputedStyle(rounds).overflowY !== 'hidden'
                || root.scrollWidth > innerWidth
            if ((changes >= 3 && now - lastUpdate >= 550) || now - start > 18000)
                resolve({ changes, maxShift, overflow })
            else requestAnimationFrame(frame)
        }
        requestAnimationFrame(frame)
    })""")
    assert result["changes"] >= 3 and result["maxShift"] <= 1 and not result["overflow"], result


def check_score_toolbar(page, width):
    # Keep match status and phase clear of the artwork at every breakpoint.
    assert page.evaluate("""() => {
        const rect = q => document.querySelector(q).getBoundingClientRect()
        const toolbar = rect('.scoreToolbar'), details = rect('.meta')
        const phase = rect('.scoreToolbar .phase'), hero = rect('#score')
        return (details.right <= phase.left + 1 || details.bottom <= phase.top + 1)
            && toolbar.bottom <= hero.top + 1 && phase.right <= toolbar.right
            && phase.bottom <= toolbar.bottom && details.left >= toolbar.left
            && !document.querySelector('.scoreToolbar button')
            && document.documentElement.scrollWidth <= innerWidth
    }"""), width

    if width <= 820:
        assert page.evaluate("""() => {
            const bounds = q => document.querySelector(q)?.getBoundingClientRect()
            const portraits = [...document.querySelectorAll('.portraits i')]
            const total = bounds('#score .total'), waiting = bounds('#score .yet')
            const strip = document.querySelector('.over .rounds')
            const slot = parseFloat(getComputedStyle(strip.firstElementChild).width)
            const gap = parseFloat(getComputedStyle(strip).columnGap)
            return portraits.length === 2
                && portraits.every(p => p.offsetTop === portraits[0].offsetTop)
                && portraits.every((p, i) => {
                    const art = p.getBoundingClientRect()
                    const team = bounds(i === 0 ? '.side.IND .team' : '.side.AUS .team')
                    return Math.abs(art.left + art.width / 2 - team.left - team.width / 2) <= 1
                })
                && (!waiting || Math.abs(total.top + total.bottom - waiting.top - waiting.bottom) <= 2)
                && 6 * slot + 5 * gap <= strip.clientWidth + 1
        }"""), width


def check(base):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        expect.set_options(timeout=12000)
        failures = []
        page.on("pageerror", lambda e: failures.append(str(e)))
        # A headless CI browser need not have an installed English voice.
        # Keep real Web Audio rendering and replace only the speech output.
        page.add_init_script("""
          window.calls = []
          Object.defineProperty(window, 'speechSynthesis', {value: {
            speak: u => {calls.push(u.text); setTimeout(()=>u.onend?.(), 30)},
            cancel: () => {}, getVoices: () => []
          }})
          window.SpeechSynthesisUtterance = class {constructor(text){this.text=text}}
          window.clips=[]
          window.engines=[]
          const Original = window.AudioContext
          window.AudioContext = class extends Original {
            constructor(...args) {super(...args); window.testAudio=this; engines.push(this)}
            createBufferSource(){
              const src=super.createBufferSource(), start=src.start.bind(src)
              src.start=(...args)=>{
                if(src.buffer?.duration>10) clips.push([src.buffer.duration,...args])
                return start(...args)
              }
              return src
            }
            createDynamicsCompressor() {
              const node=super.createDynamicsCompressor()
              window.meter=this.createAnalyser()
              node.connect(meter)
              return node
            }
          }
        """)
        # Exercise the initial connection error without changing the live test database.
        page.route("**/api/matches/demo/state", lambda route: route.abort())
        page.goto(base)
        expect(page.locator(".matchBoot")).to_be_visible()
        expect(page.get_by_role("button", name="Retry now")).to_be_visible()
        page.unroute("**/api/matches/demo/state")
        page.get_by_role("button", name="Retry now").click()
        expect(page.locator("#status")).to_have_text("Connected")
        expect(page.locator(".matchBoot")).to_have_count(0)
        expect(page.locator(".feedRow").first).to_be_visible()
        for width in [320, 350, 360, 375, 390, 430, 610, 611, 768, 820, 821, 981, 1024, 1440, 390]:
            page.set_viewport_size({"width": width, "height": 844})
            if os.getenv("QA_SCREENSHOTS"):
                page.screenshot(path=str(Path(os.environ["QA_SCREENSHOTS"]) / f"krik{width}.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            check_score_toolbar(page, width)
        page.locator('[data-panel="predict"]').click()
        expect(page.locator("#top")).to_be_visible()
        expect(page.locator("#top .firstPick")).to_be_visible()
        page.locator('[data-view="card"]').click()
        expect(page.locator("#highlights li")).to_have_count(3)
        expect(page.locator(".inningsTabs button")).to_have_count(2)
        expect(page.locator(".inningsTabs button").last).to_be_disabled()
        page.locator('[data-view="live"]').click()
        page.locator('[data-panel="players"]').click()
        expect(page.locator(".onField")).to_be_visible()
        expect(page.locator("#predict")).to_be_hidden()
        page.locator('[data-panel="analysis"]').click()
        expect(page.locator("#insights")).to_be_visible()
        page.locator(".category4").click()
        expect(page.locator(".category4")).to_have_attribute("aria-pressed", "true")
        page.locator(".clearFilter").click()
        expect(page.locator(".category4")).to_have_attribute("aria-pressed", "false")
        page.locator('[data-panel="feed"]').click()
        expect(page.locator("#insights")).to_be_hidden()
        expect(page.locator(".more")).to_be_enabled(timeout=30000)
        page.locator(".more").click()
        expect(page.locator(".feedRow").nth(8)).to_be_attached()
        check_live_layout(page)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        expect(page.locator(".ticker")).to_be_visible()
        page.locator(".up").click()
        expect(page.locator(".ticker")).to_have_count(0)
        expect(page.locator("#scoreboard")).to_be_focused()
        page.set_viewport_size({"width": 1536, "height": 696})
        # Incoming balls must not change the dimensions of the feed or score
        # strip, even for a single rendered frame.
        check_live_layout(page)
        before = page.locator(".feedGroup").evaluate("""el => {
            el.scrollTop = 200
            const top = el.getBoundingClientRect().top
            const row = [...el.querySelectorAll('[data-delivery]')].find(r => r.getBoundingClientRect().bottom > top + 1)
            return {seq: row.dataset.delivery, offset: row.getBoundingClientRect().top - top,
                    latest: el.firstElementChild.dataset.delivery}
        }""")
        wait_until(page, f"document.querySelector('.feedGroup [data-delivery]').dataset.delivery !== '{before['latest']}'")
        after = page.locator(".feedGroup").evaluate("""(el, seq) => {
            const row = el.querySelector('[data-delivery="' + seq + '"]')
            return row.getBoundingClientRect().top - el.getBoundingClientRect().top
        }""", before["seq"])
        assert abs(after - before["offset"]) <= 1, (before, after)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        expect(page.locator(".ticker")).to_be_visible()
        # The final delivery must remain reachable without an analysis overlay.
        expect(page.locator("#insights")).to_have_count(0)
        page.locator(".feedGroup").evaluate("el => el.scrollTop = el.scrollHeight")
        page.locator(".feedRow").last.scroll_into_view_if_needed()
        expect(page.locator(".feedRow").last).to_be_in_viewport()
        assert page.locator(".stream").evaluate("el => getComputedStyle(el).position === 'static'")
        page.locator(".up").click()
        page.locator('[data-view="analysis"]').click()
        expect(page.locator("#live")).to_be_hidden()
        expect(page.locator(".wheelCard")).to_be_visible()
        expect(page.locator(".histogram")).to_be_visible()
        for width in (1536, 821, 820, 390, 320):
            page.set_viewport_size({"width": width, "height": 696})
            assert page.evaluate("""() => {
                const rect = q => document.querySelector(q).getBoundingClientRect()
                const score=rect('.board'), wheel=rect('.wheelCard'), bars=rect('.momentum')
                return wheel.top > score.bottom && (bars.left > wheel.right || bars.top > wheel.bottom)
                    && document.documentElement.scrollWidth <= innerWidth
            }"""), width
        page.set_viewport_size({"width": 1536, "height": 696})
        page.locator('[data-view="live"]').click()
        expect(page.locator("#insights")).to_have_count(0)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("window.testAudio === undefined && calls.length===0")
        page.locator(".soundKey").click()
        stadium = page.get_by_role("switch", name="Stadium sounds")
        speech = page.get_by_role("switch", name="Live commentator")
        page.get_by_role("button", name="Start broadcast").click()
        expect(stadium).to_have_attribute("aria-checked", "true")
        wait_until(page, """() => {
          if(!window.meter) return false
          const samples=new Float32Array(meter.fftSize)
          meter.getFloatTimeDomainData(samples)
          return samples.some(value => Math.abs(value) > .0001)
        }""", timeout=9000)
        wait_until(page, "clips.filter(([duration])=>duration>30).length>=2", timeout=12000)
        assert page.evaluate("clips.some(([n])=>n>15&&n<20) && calls.length===0")
        expect(page.get_by_role("button", name="Match flow")).to_have_attribute("aria-pressed", "true")
        page.get_by_role("button", name="Highlights only").click()
        page.get_by_role("button", name="Every ball").click()
        page.get_by_role("button", name="Read latest").click()
        wait_until(page, "calls.length===1")
        page.get_by_role("button", name="Mute all").click()
        expect(speech).to_have_attribute("aria-checked", "false")
        wait_until(page, "engines.every(c=>c.state==='closed')")
        page.keyboard.press("Escape")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator(".actions .iconBtn").first.click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.locator(".freeze").click()
        expect(page.locator(".resume")).to_be_visible()
        page.locator(".filterToggle").click()
        page.get_by_role("button", name="Wickets", exact=True).click()
        assert all(row == "W" for row in page.locator(".run").all_text_contents())
        page.get_by_role("button", name="All", exact=True).click()
        page.locator(".resume").click()
        expect(page.locator(".feedRow").first).to_be_visible()
        page.locator("#alerts").click()
        expect(page.locator("#alerts")).to_have_attribute("aria-pressed", "true")
        page.locator("#alerts").click()
        page.locator("#account").click()
        page.locator("#submitAuth").click()
        expect(page.locator(".fieldError")).to_have_count(2)
        page.locator("#switchAuth").click()
        page.get_by_label("Display name").fill("Test fan")
        page.get_by_label("Email").fill("fan@example.test")
        page.get_by_label("Password", exact=True).fill("testing@")
        expect(page.locator(".passwordRequirements [data-met='true']")).to_have_count(3)
        expect(page.locator(".passwordRequirements [data-rule='uppercase']")).to_have_attribute("data-met", "false")
        page.locator("#submitAuth").click()
        expect(page.locator("#auth-password")).to_have_attribute("aria-invalid", "true")
        page.get_by_label("Password", exact=True).fill("Only-for-qa1!")
        expect(page.locator(".passwordRequirements [data-met='true']")).to_have_count(5)
        page.locator("#submitAuth").click()
        expect(page.locator("#account")).to_have_text("Test fan")
        page.locator("#account").click()
        page.locator("#submitAuth").click()
        expect(page.locator("#account")).to_have_text("Sign in")
        page.locator("#account").click()
        page.get_by_label("Email").fill("fan@example.test")
        page.get_by_label("Password", exact=True).fill("Only-for-qa1!")
        page.get_by_role("button", name="Show password").click()
        expect(page.locator("#auth-password")).to_have_attribute("type", "text")
        page.get_by_role("button", name="Hide password").click()
        page.locator("#submitAuth").click()
        expect(page.locator("#account")).to_have_text("Test fan")
        page.locator('[data-panel="predict"]').click()
        # Select early enough that a valid pick cannot expire between the two clicks.
        wait_until(page, "document.querySelectorAll('.over .missing').length >= 3", timeout=25000)
        page.locator('[data-bucket="6-10"]').click()
        page.locator("#lock").click()
        expect(page.locator("#lock")).to_contain_text("Locked")
        page.locator('[data-view="rank"]').click()
        expect(page.locator("#rank h2")).to_have_text("Leaderboard")
        page.locator('[data-view="chat"]').click()
        page.locator("#message").fill("Great shot")
        page.locator("#message").press("Enter")
        expect(page.locator("#messages")).to_contain_text("Great shot")
        page.locator('[data-view="ask"]').click()
        page.get_by_text("Who is the top scorer?", exact=True).click()
        expect(page.locator("#answer")).to_contain_text(re.compile(r"Top score this match|No batter has scored yet"))
        expect(page.locator("#answer")).not_to_contain_text("Ball #")
        question = page.get_by_role("textbox", name="Ask the match")
        question.fill("Hi, how are you?")
        question.press("Enter")
        expect(page.locator("#answer")).to_contain_text("Thanks for asking")
        question.fill("What can you do?")
        question.press("Enter")
        expect(page.locator("#answer")).to_contain_text("live score")
        question.fill("Hey, who is the top scorer?")
        question.press("Enter")
        expect(page.locator("#answer")).to_contain_text(re.compile(r"Top score this match|No batter has scored yet"))
        question.fill("Which model are you?")
        question.press("Enter")
        expect(page.locator("#answer")).to_contain_text("Krikbuzz Live's match assistant")
        expect(page.locator("#answer")).not_to_contain_text("Ball #")
        question.fill("Is ChatGPT better than you?")
        question.press("Enter")
        expect(page.locator("#answer")).to_contain_text("depends on the task")
        question.fill("Who will win tomorrow?")
        question.press("Enter")
        expect(page.locator("#answer")).to_contain_text("rather than unrelated topics or predictions")
        expect(page.locator("#answer")).not_to_contain_text("Ball #")
        page.locator('[data-view="card"]').click()
        expect(page.locator("table").first).to_be_visible()
        page.evaluate("navigator.serviceWorker.ready.then(() => true)")
        context.set_offline(True)
        page.reload()
        page.locator('[data-view="card"]').click()
        expect(page.locator("table").first).to_be_visible()
        expect(page.locator(".scoreToolbar")).to_contain_text("SAVED")
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        assert page.locator(".flag").first.evaluate("el => el.naturalWidth") > 0
        context.set_offline(False)
        expect(page.locator("#status")).to_have_text("Connected", timeout=15000)
        browser.close()
        assert not failures, failures
        print("Browser, responsive layout, fan actions, offline scorecard and reconnect passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        env = dict(
            os.environ,
            DATABASE_URL="",
            DATABASE_PATH=str(Path(tmp) / "qa.db"),
            REDIS_URL="",
            APP_ENV="test",
            LLM_BASE_URL="",
            SIMULATOR="on",
            VAPID_PUBLIC_KEY="",
        )
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app.main:app",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            env=env,
        )
        try:
            for _ in range(150):
                try:
                    if httpx.get(base + "/api/health", trust_env=False).is_success:
                        break
                except httpx.ConnectError:
                    time.sleep(0.1)
            check(base)
        finally:
            server.terminate()
            server.wait(10)
