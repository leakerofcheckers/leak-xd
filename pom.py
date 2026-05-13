# ╔══════════════════════════════════════════════════════════════════╗
# ║           STANDALONE POMELO CHECKER  —  by lgfz               ║
# ║   No external project files needed. Just: pip install          ║
# ║   rich curl_cffi                                               ║
# ╚══════════════════════════════════════════════════════════════════╝

import concurrent.futures
import itertools
import json
import os
import random
import string
import threading
import time
import urllib.request

from curl_cffi import requests
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.table import Table
from rich.text import Text

# ── Console ────────────────────────────────────────────────────────────────
console = Console(highlight=False)

# ── Colors ─────────────────────────────────────────────────────────────────
C_NEBULA  = "bold magenta"
C_PLASMA  = "bold cyan"
C_VOID    = "bold blue"
C_AURORA  = "bold bright_cyan"
C_COMET   = "bold yellow"
C_STAR    = "bold white"
C_DANGER  = "bold red"
C_SUCCESS = "bold green"
C_DIM     = "dim white"

# ── Config ──────────────────────────────────────────────────────────────────
CONFIG_FILE = "pomelo_config.json"

def load_config() -> dict:
    defaults = {"webhook": "", "rotating_proxy": "", "output_file": "hits_pomelo.txt"}
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
                defaults.update(data)
        except: pass
    return defaults

def save_config(cfg: dict):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=4)

# ── Utilities ──────────────────────────────────────────────────────────────
def _clear():
    os.system("cls" if os.name == "nt" else "clear")

def send_webhook(content: str, title: str = "Pomelo Hit!", webhook_url: str = ""):
    if not webhook_url: return
    try:
        requests.post(
            webhook_url,
            json={"embeds": [{"title": title, "description": content, "color": 0x00ffff, "footer": {"text": "Standalone Pomelo Checker"}}]},
            timeout=8
        )
    except: pass

def load_dictionary(dict_file: str = "clean_words.txt") -> list:
    if not os.path.exists(dict_file):
        try:
            url = "https://raw.githubusercontent.com/first20hours/google-10000-english/master/google-10000-english-no-swears.txt"
            console.print(f"[{C_DIM}]Downloading word list...[/{C_DIM}]")
            urllib.request.urlretrieve(url, dict_file)
        except: return []
    with open(dict_file, "r") as f:
        return [w.strip().lower() for w in f if len(w.strip()) >= 3]

def print_banner(subtitle: str = ""):
    _clear()
    logo = [
        r" ::::::::   :::         :::     :::  ::::    ::::  :::       :::     :::   :::::::::: :::::::::: ",
        r":+:    :+:  :+:        :+: :+:   :+:  +:+:+: :+:+:+ :+:       :+:    :+: :+:  :+:    :+: :+:       ",
        r"+|         +:+       +:+   +:+  +:+  +:+ +:+:+ +:+ +:+       +:+   +:+   +:+ +:+    +:+ +:+       ",
        r"+#+         +#+      +#++:++#++: +#+  +#+  +:+  +#+ +#+  +:+  +#+  +#++:++#++: +#++:++#:  +#++:++#  ",
        r"+#+         +#+      +#+     +#+ +#+  +#+       +#+ +#+ +#+#+ +#+  +#+     +#+ +#+    +#+ +#+       ",
        r"#+#    #+#  #+#      #+#     #+# #+#  #+#       +#+  #+#+# #+#+#   #+#     #+# #+#    +#+ #+#       ",
        r" #########  ########## ###     ### ###  ###       ###   ###   ###    ###     ### ###    ### ##########",
    ]
    try: cols = os.get_terminal_size().columns
    except: cols = 110
    print("\n")
    for line in logo:
        console.print(Text(line.center(cols), no_wrap=True), style=C_AURORA)
    info = Text(justify="center")
    info.append("\n-  P O M E L O   S N I P E R  -", style=C_AURORA)
    info.append("  by ", style="dim white")
    info.append("lgfz", style=C_NEBULA)
    info.append("  -\n", style=C_AURORA)
    if subtitle:
        info.append(f"\n· {subtitle} ·\n", style=C_PLASMA)
    console.print(Panel(info, box=box.DOUBLE, border_style=C_VOID, expand=False, padding=(0, 4)), justify="center")

# ── Proxy Manager ──────────────────────────────────────────────────────────
class ProxyManager:
    def __init__(self, rotating: str = "", static_list: list = None):
        self.rotating = f"http://{rotating}" if rotating and not rotating.startswith("http") else rotating
        self.static   = static_list or []
        self._idx     = 0
        self._lock    = threading.Lock()

    def get(self) -> dict | None:
        p = None
        if self.rotating:
            p = self.rotating
        elif self.static:
            with self._lock:
                p = self.static[self._idx % len(self.static)]
                self._idx += 1
        return {"all": p} if p else None

    def rotate(self):
        """Force move to next static proxy (called after rate limit)."""
        if self.static and not self.rotating:
            with self._lock:
                self._idx += 1

    @property
    def count(self):
        n = len(self.static)
        if self.rotating: n += 1
        return n

# ── Checker ────────────────────────────────────────────────────────────────
IMPERSONATE_PROFILES = ["chrome110", "chrome116", "chrome120", "edge101", "safari15_5", "safari15_3"]
ENDPOINT = "https://discord.com/api/v9/unique-username/username-attempt-unauthed"

class PomeloChecker:
    def __init__(self, pm: ProxyManager, workers: int = 25, webhook_url: str = "", output_file: str = "hits_pomelo.txt"):
        self.pm          = pm
        self.workers     = workers
        self.webhook_url = webhook_url
        self.output_file = output_file
        self.hits        = []
        self.taken       = 0
        self.errors      = 0
        self.lock        = threading.Lock()

    def check(self, username: str, max_retries: int = 6):
        proxy   = self.pm.get()
        profile = random.choice(IMPERSONATE_PROFILES)

        for attempt in range(max_retries):
            try:
                r = requests.post(
                    ENDPOINT,
                    headers={"Content-Type": "application/json"},
                    json={"username": username},
                    proxies=proxy,
                    impersonate=profile,
                    timeout=12
                )
                if r.status_code in (200, 201, 204):
                    taken = r.json().get("taken", True)
                    return username, "available" if not taken else "taken"
                elif r.status_code == 429:
                    try:    wait = float(r.json().get("retry_after", 3.0))
                    except: wait = 3.0
                    if attempt < max_retries - 1:
                        time.sleep(min(wait, 8.0))
                    self.pm.rotate()
                    proxy = self.pm.get()
                    continue
                else:
                    time.sleep(0.5)
            except Exception:
                time.sleep(0.3)

        return username, "error"

    def run(self, usernames: list):
        total = len(usernames)
        console.print(f"\n[{C_PLASMA}]⚡ Starting — {self.workers} threads · {total:,} targets · {self.pm.count} proxies[/{C_PLASMA}]\n")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=35),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("·"),
            TextColumn(f"[{C_SUCCESS}]Hits: {{task.fields[hits]}}[/{C_SUCCESS}]"),
            TextColumn(f"[{C_DANGER}]Taken: {{task.fields[taken]}}[/{C_DANGER}]"),
            TextColumn(f"[{C_COMET}]Err: {{task.fields[errors]}}[/{C_COMET}]"),
            TimeElapsedColumn(),
            console=console, transient=False
        ) as progress:
            task_id = progress.add_task(
                f"[{C_AURORA}]Scanning...[/{C_AURORA}]",
                total=total, hits=0, taken=0, errors=0
            )
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.workers) as ex:
                futures = {ex.submit(self.check, u): u for u in usernames}
                for future in concurrent.futures.as_completed(futures):
                    username, status = future.result()

                    if status == "available":
                        with self.lock:
                            self.hits.append(username)
                        progress.console.print(f"[{C_SUCCESS}][+] {username:<20} — AVAILABLE! 🎯[/{C_SUCCESS}]")
                        with open(self.output_file, "a", encoding="utf-8") as f:
                            f.write(username + "\n")
                        send_webhook(
                            f"🎯 **Pomelo Available!**\n**Username:** `{username}`\n**URL:** https://discord.com",
                            title="Pomelo Hit!",
                            webhook_url=self.webhook_url
                        )
                    elif status == "taken":
                        with self.lock:
                            self.taken += 1
                        progress.console.print(f"[{C_DANGER}][-] {username:<20} — Taken[/{C_DANGER}]")
                    else:
                        with self.lock:
                            self.errors += 1

                    progress.update(task_id, advance=1,
                                    hits=len(self.hits), taken=self.taken, errors=self.errors)

        console.print(f"\n[{C_SUCCESS}]✓ Done. {len(self.hits)} hits → {self.output_file}[/{C_SUCCESS}]")

# ── Username Generation ────────────────────────────────────────────────────
def generate_usernames() -> list:
    chars_alpha = string.ascii_lowercase
    chars_num   = string.digits
    chars_all   = chars_alpha + chars_num
    vowels      = "aeiou"
    consonants  = "".join(c for c in chars_alpha if c not in vowels)

    def get_all(chars, length):
        return ["".join(p) for p in itertools.product(chars, repeat=length)]

    console.print(f"\n[{C_PLASMA}]── Generation Protocols ──────────────────────[/{C_PLASMA}]")
    protocols = [
        ("1",  "4C Mixed        (abcd, a1b2)"),
        ("2",  "4L Letters      (abcd)"),
        ("3",  "4N Numbers      (1234)"),
        ("4",  "3C Mixed        (a1b)"),
        ("5",  "3L Letters      (abc)"),
        ("6",  "3N Numbers      (123)"),
        ("7",  "2C Mixed        (a1)"),
        ("8",  "CVCV            (kata, bale)"),
        ("9",  "Repeater        (aaaa, bbb)"),
        ("10", "Symmetry        (aba, abba)"),
        ("11", "A-B Patterns    (abab)"),
        ("12", "4C Dot          (a.bc)"),
        ("13", "4C Underscore   (a_bc)"),
        ("14", "Dictionary      (word list)"),
        ("15", "Custom Length   (random)"),
    ]
    for num, desc in protocols:
        console.print(f"  [{C_COMET}]{num:>2}[/{C_COMET}] {desc}")

    choice    = Prompt.ask(f"\n[{C_PLASMA}]   ╰─▶ Protocol[/{C_PLASMA}]", choices=[str(i) for i in range(1, 16)], default="1")
    raw_count = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Count ('ALL' for every combo)[/{C_PLASMA}]", default="1000")
    do_all    = raw_count.upper() == "ALL"
    count     = 0 if do_all else int(raw_count)

    usernames = []
    if choice == "1":
        usernames = get_all(chars_all, 4) if do_all else ["".join(random.choices(chars_all, k=4)) for _ in range(count)]
    elif choice == "2":
        usernames = get_all(chars_alpha, 4) if do_all else ["".join(random.choices(chars_alpha, k=4)) for _ in range(count)]
    elif choice == "3":
        usernames = get_all(chars_num, 4) if do_all else ["".join(random.choices(chars_num, k=4)) for _ in range(count)]
    elif choice == "4":
        usernames = get_all(chars_all, 3) if do_all else ["".join(random.choices(chars_all, k=3)) for _ in range(count)]
    elif choice == "5":
        usernames = get_all(chars_alpha, 3) if do_all else ["".join(random.choices(chars_alpha, k=3)) for _ in range(count)]
    elif choice == "6":
        usernames = get_all(chars_num, 3) if do_all else ["".join(random.choices(chars_num, k=3)) for _ in range(count)]
    elif choice == "7":
        usernames = get_all(chars_all, 2) if do_all else ["".join(random.choices(chars_all, k=2)) for _ in range(count)]
    elif choice == "8":
        if do_all:
            usernames = ["".join(p) for p in itertools.product(consonants, vowels, consonants, vowels)]
        else:
            usernames = [random.choice(consonants)+random.choice(vowels)+random.choice(consonants)+random.choice(vowels) for _ in range(count)]
    elif choice == "9":
        if do_all:
            usernames = [c*3 for c in chars_all] + [c*4 for c in chars_all]
        else:
            usernames = [random.choice(chars_all)*random.choice([3,4]) for _ in range(count)]
    elif choice == "10":
        if do_all:
            ab = list(itertools.product(chars_alpha, chars_alpha))
            usernames = [f"{a}{b}{a}" for a,b in ab] + [f"{a}{b}{b}{a}" for a,b in ab]
        else:
            for _ in range(count):
                a, b = random.choice(chars_alpha), random.choice(chars_alpha)
                usernames.append(random.choice([f"{a}{b}{a}", f"{a}{b}{b}{a}"]))
    elif choice == "11":
        if do_all:
            ab = [(a,b) for a,b in itertools.product(chars_alpha, chars_alpha) if a != b]
            usernames = [f"{a}{b}{a}{b}" for a,b in ab]
        else:
            for _ in range(count):
                a, b = random.sample(chars_alpha, 2)
                usernames.append(f"{a}{b}{a}{b}")
    elif choice == "12":
        if do_all:
            for b in get_all(chars_all, 3):
                for i in range(4): usernames.append(b[:i] + "." + b[i:])
        else:
            for _ in range(count):
                b = "".join(random.choices(chars_all, k=3))
                usernames.append(b[:random.randint(0,3)] + "." + b[random.randint(0,3):])
    elif choice == "13":
        if do_all:
            for b in get_all(chars_all, 3):
                for i in range(4): usernames.append(b[:i] + "_" + b[i:])
        else:
            for _ in range(count):
                b = "".join(random.choices(chars_all, k=3))
                usernames.append(b[:random.randint(0,3)] + "_" + b[random.randint(0,3):])
    elif choice == "14":
        words = load_dictionary()
        if not words:
            console.print(f"[{C_DANGER}][!] No dictionary found.[/{C_DANGER}]")
            return []
        target_len = IntPrompt.ask(f"[{C_PLASMA}]   ╰─▶ Word length (0 = all)[/{C_PLASMA}]", default=4)
        filtered   = [w for w in words if len(w) == target_len] if target_len > 0 else words
        use_dots   = Confirm.ask(f"[{C_PLASMA}]   ╰─▶ Generate .word / word. variants?[/{C_PLASMA}]", default=True)
        base       = filtered if do_all else random.choices(filtered, k=count)
        if use_dots:
            for w in base:
                usernames += [w, f".{w}", f"{w}."]
        else:
            usernames = list(base)
    else:  # 15 — Custom length
        length = IntPrompt.ask(f"[{C_PLASMA}]   ╰─▶ Length[/{C_PLASMA}]", default=3)
        usernames = get_all(chars_all, length) if do_all else ["".join(random.choices(chars_all, k=length)) for _ in range(count)]

    return list(set(usernames))

# ── Setup Menu ─────────────────────────────────────────────────────────────
def setup_menu():
    cfg = load_config()
    print_banner("⚙  Settings")

    console.print(f"\n[{C_AURORA}]Current Configuration:[/{C_AURORA}]")
    wh  = cfg.get("webhook", "") or "Not set"
    rp  = cfg.get("rotating_proxy", "") or "Not set"
    out = cfg.get("output_file", "hits_pomelo.txt")
    console.print(f"  [{C_COMET}]Webhook:[/{C_COMET}]        {wh}")
    console.print(f"  [{C_COMET}]Rotating Proxy:[/{C_COMET}] {rp}")
    console.print(f"  [{C_COMET}]Output File:[/{C_COMET}]    {out}\n")

    action = Prompt.ask(
        f"[{C_PLASMA}]   ╰─▶ What to change? (1=Webhook  2=Proxy  3=Output  0=Back)[/{C_PLASMA}]",
        choices=["1","2","3","0"], default="0"
    )

    if action == "1":
        wh_new = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Webhook URL (empty to clear)[/{C_PLASMA}]", default="")
        cfg["webhook"] = wh_new.strip()
        save_config(cfg)
        console.print(f"[{C_SUCCESS}]✓ Webhook updated.[/{C_SUCCESS}]")
        time.sleep(1)
    elif action == "2":
        console.print(f"[{C_DIM}]Format: user:pass@host:port  (no http://)[/{C_DIM}]")
        rp_new = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Rotating proxy (empty to clear)[/{C_PLASMA}]", default="")
        cfg["rotating_proxy"] = rp_new.strip()
        save_config(cfg)
        console.print(f"[{C_SUCCESS}]✓ Proxy updated.[/{C_SUCCESS}]")
        time.sleep(1)
    elif action == "3":
        out_new = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Output filename[/{C_PLASMA}]", default=out)
        cfg["output_file"] = out_new.strip() or "hits_pomelo.txt"
        save_config(cfg)
        console.print(f"[{C_SUCCESS}]✓ Output file updated.[/{C_SUCCESS}]")
        time.sleep(1)

# ── Proxy Setup Flow ───────────────────────────────────────────────────────
def build_proxy_manager() -> ProxyManager:
    console.print(f"\n[{C_PLASMA}]── Proxy Setup ───────────────────────────────[/{C_PLASMA}]")
    console.print(f"  [{C_COMET}]1[/{C_COMET}] Rotating proxy  (paste one string)")
    console.print(f"  [{C_COMET}]2[/{C_COMET}] Proxy list file (load a .txt file)")
    console.print(f"  [{C_COMET}]0[/{C_COMET}] No proxy        (run proxyless)\n")

    choice = Prompt.ask(f"[{C_PLASMA}]   ╰─▶[/{C_PLASMA}]", choices=["1", "2", "0"], default="0", show_choices=False)

    rotating = ""
    static   = []

    if choice == "1":
        console.print(f"[{C_DIM}]  Format: user:pass@host:port[/{C_DIM}]")
        raw = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Paste proxy[/{C_PLASMA}]").strip()
        if raw:
            rotating = f"http://{raw}" if not raw.startswith("http") else raw
            console.print(f"[{C_SUCCESS}]  ✓ Rotating proxy set.[/{C_SUCCESS}]")

    elif choice == "2":
        path = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Path to proxy file[/{C_PLASMA}]", default="proxies.txt")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    p = line.strip()
                    if not p: continue
                    if not p.startswith("http"): p = f"http://{p}"
                    static.append(p)
            console.print(f"[{C_SUCCESS}]  ✓ Loaded {len(static)} proxies from {path}[/{C_SUCCESS}]")
        else:
            console.print(f"[{C_DANGER}]  [!] File not found — running proxyless.[/{C_DANGER}]")

    else:
        console.print(f"[{C_DANGER}]  ⚠  Proxyless — expect rate limits quickly![/{C_DANGER}]")

    pm = ProxyManager(rotating=rotating, static_list=static if static else None)
    return pm

# ── Main ───────────────────────────────────────────────────────────────────
def main():
    while True:
        print_banner()
        cfg = load_config()

        console.print(f"\n[{C_AURORA}]  Main Menu[/{C_AURORA}]\n")
        console.print(f"   [{C_PLASMA}]1[/{C_PLASMA}] Start Checker    [{C_PLASMA}]2[/{C_PLASMA}] Settings    [{C_PLASMA}]0[/{C_PLASMA}] Exit")

        choice = Prompt.ask(f"\n[{C_PLASMA}]   ╰─▶[/{C_PLASMA}]", choices=["1","2","0"], default="1", show_choices=False)

        if choice == "0":
            console.print(f"\n[{C_NEBULA}]See you in the stars. 🚀[/{C_NEBULA}]\n")
            break

        if choice == "2":
            setup_menu()
            continue

        # ── Start Checker ──────────────────────────────────────────────────
        print_banner("Pomelo Username Checker")

        # Input mode
        mode = Prompt.ask(f"[{C_PLASMA}]Mode[/{C_PLASMA}]", choices=["Generate","File"], default="Generate")
        usernames = []

        if mode == "File":
            path = Prompt.ask(f"[{C_PLASMA}]   ╰─▶ Path to file[/{C_PLASMA}]", default="usernames.txt")
            if not os.path.exists(path):
                console.print(f"[{C_DANGER}][!] File '{path}' not found.[/{C_DANGER}]")
                time.sleep(2); continue
            with open(path, "r", encoding="utf-8") as f:
                usernames = [l.strip() for l in f if l.strip()]
            console.print(f"[{C_SUCCESS}]Loaded {len(usernames):,} usernames.[/{C_SUCCESS}]")
        else:
            usernames = generate_usernames()

        usernames = list(set(usernames))
        if not usernames:
            console.print(f"[{C_DANGER}]No usernames to check.[/{C_DANGER}]")
            time.sleep(2); continue

        console.print(f"[{C_SUCCESS}]✓ {len(usernames):,} unique targets.[/{C_SUCCESS}]")

        # Workers
        workers = IntPrompt.ask(f"[{C_PLASMA}]   ╰─▶ Threads[/{C_PLASMA}]", default=25)

        # Proxies
        pm = build_proxy_manager()

        # Webhook
        webhook_url = cfg.get("webhook", "")
        if webhook_url:
            console.print(f"[{C_SUCCESS}]  Webhook active.[/{C_SUCCESS}]")
        else:
            console.print(f"[{C_DIM}]  No webhook configured (set in Settings).[/{C_DIM}]")

        # Output file
        output_file = cfg.get("output_file", "hits_pomelo.txt")

        console.print(f"\n[{C_COMET}]Launching in 2 seconds...[/{C_COMET}]")
        time.sleep(2)

        checker = PomeloChecker(pm=pm, workers=workers, webhook_url=webhook_url, output_file=output_file)
        try:
            checker.run(usernames)
        except KeyboardInterrupt:
            console.print(f"\n[{C_COMET}]Scan interrupted.[/{C_COMET}]")

        console.print(f"\n[{C_DIM}]Press Enter to return to menu...[/{C_DIM}]")
        input()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as e:
        console.print(f"[{C_DANGER}][!] Fatal: {e}[/{C_DANGER}]")
        input("\nPress Enter to exit...")
