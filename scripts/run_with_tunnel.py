"""Run the bot with its cart API reachable from the internet through a Cloudflare quick tunnel.

    python -m scripts.run_with_tunnel --port 8081
    python -m scripts.run_with_tunnel --env .env.uz --port 8082 --cloudflared D:/tools/cloudflared.exe

The shop window (on GitHub Pages) talks to the bot's cart API (app/api.py), which listens on
127.0.0.1:<port>. A quick tunnel gives that port a public https address (https://<words>.trycloudflare.com)
without a Cloudflare account. This script starts the tunnel, waits for its address and starts the bot
with API_PORT and API_PUBLIC_URL set; when either stops, it stops the other.

The address changes every time the tunnel starts. Windows opened from an old "Browse and order" button
then keep their cart on the phone until checkout, as without the API; /start hands out a fresh button.
For a permanent address use a named tunnel or a server with a domain and set API_PUBLIC_URL yourself.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDRESS = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def start_tunnel(exe: str, port: int, log_path: Path, timeout: float = 60) -> tuple[subprocess.Popen, str]:
    """Starts cloudflared and returns it with its public address once the tunnel is connected."""
    proc = subprocess.Popen(
        [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    found: dict[str, str] = {}
    ready = threading.Event()

    def pump() -> None:  # cloudflared talks on stderr; keep all of it in a log file
        with open(log_path, "a", encoding="utf-8") as log:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                if "url" not in found and (match := ADDRESS.search(line)):
                    found["url"] = match.group(0)
                if "url" in found and "Registered tunnel connection" in line:
                    ready.set()

    threading.Thread(target=pump, daemon=True).start()
    deadline = time.monotonic() + timeout
    while not ready.wait(0.5):
        if proc.poll() is not None or time.monotonic() > deadline:
            proc.terminate()
            raise SystemExit(f"cloudflared did not open a tunnel; see {log_path}")
    return proc, found["url"]


def stop(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--env", default=os.environ.get("ENV_FILE", ".env"), help="the bot's settings file")
    parser.add_argument("--port", type=int, required=True, help="local port for the cart API, e.g. 8081")
    parser.add_argument("--cloudflared", default=os.environ.get("CLOUDFLARED", "cloudflared"),
                        help="path to cloudflared (default: from PATH or $CLOUDFLARED)")
    args = parser.parse_args()

    exe = shutil.which(args.cloudflared) or args.cloudflared
    if not Path(exe).exists():
        print("cloudflared not found. Get it from https://github.com/cloudflare/cloudflared/releases "
              "and pass --cloudflared <path>.")
        return 1
    name = Path(args.env).name.lstrip(".").replace(".", "-") or "env"
    log_path = ROOT / "data" / f"tunnel-{name}.log"
    log_path.parent.mkdir(exist_ok=True)

    tunnel, url = start_tunnel(exe, args.port, log_path)
    print(f"tunnel {url} -> 127.0.0.1:{args.port}", flush=True)
    env = {**os.environ, "ENV_FILE": args.env, "API_PORT": str(args.port), "API_PUBLIC_URL": url}
    # the bot itself rather than run.py: run.py starts it as a child that would outlive a stop here
    subprocess.run([sys.executable, "-m", "scripts.seed"], cwd=ROOT, env=env, check=False)
    bot = subprocess.Popen([sys.executable, "-m", "app"], cwd=ROOT, env=env)
    try:
        while tunnel.poll() is None and bot.poll() is None:
            time.sleep(1)
        print("tunnel stopped" if tunnel.poll() is not None else "bot stopped", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        stop(bot)
        stop(tunnel)
    return bot.returncode or 0


if __name__ == "__main__":
    sys.exit(main())
