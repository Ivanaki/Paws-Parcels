"""Profile a local WebGL build with a fresh Chrome profile and no desktop input."""
import argparse
import importlib.util
import json
import mimetypes
from statistics import median, mean
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psutil
from playwright.sync_api import sync_playwright

tools = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("memory", tools / "measure-web-memory.py")
memory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(memory)
root = tools.parent / "Builds/WebGL"
logs = tools.parent / "Logs"
origin = "http://127.0.0.1:18473/"


def local(route):
    # Intercept the whole origin, including bundles. No connection to a running preview.
    url = route.request.url
    if not url.startswith(origin):
        return route.abort()
    path = (root / (unquote(urlsplit(url).path[1:]) or "index.html")).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return route.fulfill(status=404)
    headers = {}
    raw = path
    if path.suffix in (".br", ".unityweb"):
        headers["content-encoding"] = "br"
        raw = path.with_suffix("")
    headers["content-type"] = {".wasm": "application/wasm", ".js": "application/javascript"}.get(
        raw.suffix, mimetypes.guess_type(str(raw))[0] or "application/octet-stream")
    route.fulfill(path=path, headers=headers)


def summarize(result, stage, samples):
    data = result[stage]
    start, end = result[stage+"Start"], result[stage+"End"]
    frames = data["frames"]
    memory_rows = [row for row in samples if start <= row[0] <= end]
    if not frames or not memory_rows:
        raise RuntimeError(f"No data for {stage}")
    intervals = sorted(row[0] for row in frames)
    fps = len(frames) / (end - start)
    metrics = {
        "fps": fps,
        "frame_ms_p50_p95_p99_max": [intervals[int((len(frames)-1)*p)] for p in (.5, .95, .99, 1)],
        "over_50ms": sum(ms > 50 for ms in intervals),
        "median_draws": median(row[1] for row in frames),
        "median_uss_rss_gpu_mib": [median(col) for col in list(zip(*memory_rows))[1:]],
    }
    if data["gpu"]:
        metrics["median_gpu_ms"] = median(data["gpu"])
        metrics["estimated_gpu_ms_per_second"] = mean(data["gpu"]) * fps
    return metrics


def run(browser, args):
    context = browser.new_context(viewport={"width": 1920, "height": 1080}, service_workers="block")
    context.add_init_script(path=tools / "disable-pointer-lock.js")
    context.add_init_script(path=tools / "profile-player.js")
    context.route("**/*", local)
    page = context.new_page()
    if args.save:
        page.route(origin+"seed", lambda r: r.fulfill(content_type="text/html", body="<html></html>"))
        page.goto(origin+"seed")
        page.evaluate("""async files => {
            const req = indexedDB.open('/idbfs',21);
            req.onupgradeneeded = () => req.result.createObjectStore('FILE_DATA').createIndex('timestamp','timestamp');
            await new Promise((ok,fail) => {req.onsuccess=ok; req.onerror=fail});
            const db=req.result, tx=db.transaction('FILE_DATA','readwrite');
            for (let [key,mode,data] of files) {
                if (key.endsWith('.png')) continue;
                if (key.endsWith('GameState.json'))
                    data=JSON.stringify({...JSON.parse(data), IsPlayerInCar:true, HasGas:true});
                const entry={mode,timestamp:new Date()};
                if (data) entry.contents=new TextEncoder().encode(data);
                tx.objectStore('FILE_DATA').put(entry,key);
            }
            await new Promise((ok,fail) => {tx.oncomplete=ok; tx.onabort=fail});
            db.close();
        }""", json.loads(args.save.read_text(encoding="utf-8-sig")))
    events = []
    start = time.monotonic()

    def record(message):
        if len(events) < 10000:
            events.append((time.monotonic()-start, message.type, message.text))

    page.on("console", record)
    page.on("pageerror", lambda e: events.append((time.monotonic()-start, "exception", str(e))))
    cdp = browser.new_browser_cdp_session()
    page.goto(origin + "?" + args.mode, wait_until="commit")
    ids = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
    gpu = next(t["id"] for t in ids if t["type"] == "GPU")
    renderers = [psutil.Process(t["id"]) for t in ids if t["type"] == "renderer"]
    samples = []
    done = threading.Event()
    worker = threading.Thread(target=memory.monitor, args=(renderers, gpu, done, samples))
    worker.start()
    result = dict(events=events, version=browser.version)
    try:
        for i, stage in enumerate(("menu", "game")):
            if i:
                assert_guard = page.evaluate("""typeof window.__pawsPointerLockStub === 'function'
                    && document.querySelector('#game')?.requestPointerLock === window.__pawsPointerLockStub""")
                if not assert_guard:
                    raise RuntimeError("Missing cursor protection")
                if args.save:
                    page.mouse.dblclick(1380, 540, delay=90)
                    page.wait_for_timeout(1800)
                    page.mouse.click(1130, 850, delay=100)
                else:
                    page.mouse.dblclick(1380, 700, delay=70)
            page.wait_for_function(f"transitions.length >= {2+2*i} && transitions.at(-1)", timeout=120000)
            result[stage+"Ready"] = time.monotonic()-start
            if i and args.save:
                page.wait_for_timeout(9000)
                page.keyboard.press("Tab", delay=120)
                page.wait_for_timeout(5000)
            else:
                page.wait_for_timeout(12000)
            page.evaluate("resetProfile()")
            result[stage+"Start"] = time.monotonic()-start
            if i and args.cycles:
                for cycle in range(args.cycles):
                    if cycle % 5 == 0:
                        print("cycle", cycle, samples[-1][1:], flush=True)
                    for key in ("w", "s", "s", "w"):
                        page.keyboard.press(key, delay=4300)
                        page.wait_for_timeout(500)
                page.wait_for_timeout(12000)
            else:
                page.wait_for_timeout(1000*(args.seconds if i else 10))
            # Exclude the transient Chrome allocations while copying the capture to Python.
            result[stage+"End"] = time.monotonic()-start
            result[stage] = page.evaluate("readProfile()")
            if len(events) >= 10000:
                raise RuntimeError("Too many console events, check Player log")
            page.screenshot(path=logs / f"{args.label}-{stage}.jpg")
            rows = [[t-start,*values] for t,*values in samples]
            result[stage+"Metrics"] = summarize(result, stage, rows)
            print(stage, result[stage+"Metrics"], flush=True)
        if not any(r[3] for r in samples):
            raise RuntimeError("No dedicated GPU memory samples")
        if not samples or time.monotonic()-samples[-1][0]>2:
            raise RuntimeError("Renderer sampling failed")
    finally:
        done.set()
        worker.join()
        result["memory"] = [[t-start,*values] for t,*values in samples]
        (logs / (args.label+".json")).write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--build", type=Path, default=root)
    parser.add_argument("--mode", default="")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--cycles", type=int, default=0)
    args = parser.parse_args()
    if not args.label.replace("-", "").replace("_", "").isalnum():
        parser.error("Use a simple test name")
    logs.mkdir(exist_ok=True)
    root = args.build.resolve()
    if not (root / "index.html").is_file():
        parser.error("Build has no index.html")
    if args.cycles and not args.save:
        parser.error("--cycles requires --save")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            run(browser, args)
        finally:
            browser.close()
