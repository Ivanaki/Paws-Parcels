"""Run with Python, playwright, psutil and installed Chrome against Tools/serve-web.mjs."""
from pathlib import Path
import argparse
import threading
import time
from statistics import median

import psutil
from playwright.sync_api import sync_playwright


def monitor(renderers, gpu, done, samples):
    if gpu is None:
        sample_memory(renderers, done, samples, lambda: None)
        return

    import win32pdh as pdh
    query = pdh.OpenQuery()
    try:
        counter = pdh.AddEnglishCounter(query, r"\GPU Process Memory(*)\Dedicated Usage")

        def dedicated():
            pdh.CollectQueryData(query)
            values = pdh.GetFormattedCounterArray(counter, pdh.PDH_FMT_LARGE)
            return sum(value for key, value in values.items() if key.startswith(f"pid_{gpu}_")) / 2**20

        sample_memory(renderers, done, samples, dedicated)
    finally:
        pdh.CloseQuery(query)


def sample_memory(renderers, done, samples, dedicated):
    while not done.is_set():
        active = [p for p in renderers if p.is_running()]
        if not active:
            break
        info = max(active, key=lambda p: p.memory_info().rss).memory_full_info()
        samples.append((time.monotonic(), info.uss / 2**20, info.rss / 2**20, dedicated()))
        done.wait(0.1)


def report(label, samples):
    if not samples or time.monotonic() - samples[-1][0] > 2:
        raise RuntimeError("Renderer sampling failed")
    last = [row for row in samples if row[0] >= samples[-1][0] - 3]
    for i, metric in enumerate(("USS", "RSS"), 1):
        print(f"{label} {metric} MiB   peak {max(r[i] for r in samples):.0f}"
              f"   last 3s median {median(r[i] for r in last):.0f}")

    if samples[0][3] is not None:
        if not any(row[3] for row in samples):
            raise RuntimeError("No dedicated GPU memory reported")
        for i, metric in enumerate(("USS", "RSS"), 1):
            peak = max(samples, key=lambda row: row[i] + row[3])
            total = peak[i] + peak[3]
            print(f"{label} {metric} + dedicated VRAM peak {total:.1f} MiB / {total * 2**20 / 1e6:.1f} MB"
                  f" ({peak[i]:.1f} + {peak[3]:.1f})")


def run(browser, url, width, gpu):
    context = browser.new_context(viewport={"width": width, "height": round(width * 9 / 16)})
    context.add_init_script(path=Path(__file__).resolve().with_name("disable-pointer-lock.js"))
    page = context.new_page()
    session = browser.new_browser_cdp_session()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.add_init_script("""
        window.transitions = [];
        document.addEventListener("DOMContentLoaded", () => {
          const video = document.querySelector("#loading-video");
          new MutationObserver(() => transitions.push(video.hidden))
            .observe(video, {attributes:true, attributeFilter:["hidden"]});
        });
        window.players = [];
        const play = HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play = function(...args) {
          if (this instanceof HTMLAudioElement && !players.includes(this)) players.push(this);
          return play.apply(this, args);
        };
    """)
    page.goto(url, wait_until="commit")
    processes = session.send("SystemInfo.getProcessInfo")["processInfo"]
    gpu_id = next(t["id"] for t in processes if t["type"] == "GPU") if gpu else None
    ids = [t["id"] for t in processes
           if t["type"] == "renderer"]
    renderers = list(map(psutil.Process, ids))
    samples = []
    done = threading.Event()
    worker = threading.Thread(target=monitor, args=(renderers, gpu_id, done, samples))
    worker.start()
    try:
        for name in ("menu", "game"):
            index = len(samples)
            if name == "game":
                if not page.evaluate("""() => {
                    const stub = window.__pawsPointerLockStub;
                    return typeof stub === "function" &&
                        document.querySelector("#game")?.requestPointerLock === stub;
                }"""):
                    raise RuntimeError("Pointer lock guard missing. Refusing to click.")
                page.mouse.dblclick(690 * width / 960, 350 * width / 960, delay=70)
            page.wait_for_function("transitions.length >= " + ("2" if name == "menu" else "4")
                                   + " && transitions.at(-1)", timeout=90000)
            page.wait_for_timeout(12000 if name == "menu" else 25000)
            report(name, samples[index:])
            print("Render resolution", page.locator("#game").evaluate("c => [c.width, c.height]"))
            if name == "menu":
                transferred = page.evaluate("""performance.getEntriesByType('resource')
                    .concat(performance.getEntriesByType('navigation'))
                    .reduce((sum, entry) => sum + entry.transferSize, 0)""")
                print("Startup transfer (Resource Timing bytes)", transferred)
            if samples[-1][1] < 100:
                raise RuntimeError("Lost the game renderer")
            print("Audio", page.evaluate("players.map(a=>[a.getAttribute('src'),a.currentTime,a.paused,a.error?.message])"))
            page.screenshot(path=Path(__file__).resolve().parents[1] / "Logs" / (name + "-memory.jpg"))
        if errors:
            raise RuntimeError(errors)
    finally:
        done.set()
        worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:18473/")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--gpu", action="store_true", help="Windows dedicated VRAM via pywin32")
    args = parser.parse_args()
    if args.gpu:
        import win32pdh  # Fail before launching Chrome if pywin32 is missing.
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
        try:
            run(chrome, args.url, args.width, args.gpu)
        finally:
            chrome.close()
