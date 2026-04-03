"""
Arc Raiders Session Tracker v6
Run as admin: python arc_tracker.py
Install: pip install keyboard requests Pillow pystray
Build: pyinstaller --onefile --noconsole --name "ArcTracker" --icon=arc_tracker.ico arc_tracker.py
"""

import tkinter as tk
import keyboard
import json
import time
import threading
import requests
import sys
import os
import ctypes
from datetime import datetime, timedelta
from pathlib import Path

try:
    from PIL import Image, ImageTk, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import pystray
    from pystray import MenuItem as TrayItem
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

# ── Config ──────────────────────────────────────────────────────────────────

DATA_DIR = Path.home() / "ArcTracker"
ICONS_DIR = DATA_DIR / "icons"
ITEMS_DB_FILE = DATA_DIR / "items_db.json"
PRICE_CACHE_FILE = DATA_DIR / "price_cache.json"
LOADOUTS_FILE = DATA_DIR / "loadouts.json"
SESSIONS_DIR = DATA_DIR / "sessions"
CONFIG_FILE = DATA_DIR / "config.json"

OVERLAY_OPACITY = 0.88
OVERLAY_WIDTH = 320
OVERLAY_HEIGHT = 540
UPDATE_INTERVAL_MS = 1000
PRICE_CACHE_MAX_AGE_HOURS = 6
DEFAULT_X = 50
DEFAULT_Y = 100

ARDB_API = "https://ardb.app/api/items"
METAFORGE_API = "https://metaforge.app/api/arc-raiders/items"

VERSION = "1.2.0"

# ── Wiki Icons ──────────────────────────────────────────────────────────────

WIKI_BASE = "https://arcraiders.wiki/w/images"
ICON_URLS = {
    "coins":      f"{WIKI_BASE}/7/7b/Icon_Coins.png",
    "shield":     f"{WIKI_BASE}/a/aa/Icon_Shield.png",
    "weapon":     f"{WIKI_BASE}/8/8b/Icon_Weapon.png",
    "allitems":   f"{WIKI_BASE}/7/7f/Icon_AllItems.png",
    "weight":     f"{WIKI_BASE}/e/e8/Icon_Weight.png",
    "timereset":  f"{WIKI_BASE}/f/f7/Icon_TimeReset.png",
    "ammo":       f"{WIKI_BASE}/0/03/Icon_Ammo.png",
    "material":   f"{WIKI_BASE}/d/d6/Icon_Material.png",
    "weaponmod":  f"{WIKI_BASE}/5/5c/Icon_WeaponMod.png",
    "grenade":    f"{WIKI_BASE}/7/78/Icon_Grenade.png",
    "quickuse":   f"{WIKI_BASE}/7/71/Icon_QuickUse.png",
    "key":        f"{WIKI_BASE}/4/49/Icon_Key.png",
    "merit":      f"{WIKI_BASE}/e/e9/Icon_Merit.png",
    "cred":       f"{WIKI_BASE}/2/27/Icon_Cred.png",
    "skillpoint": f"{WIKI_BASE}/f/f9/Icon_Skill_Points.png",
}
ICON_MAP = {
    "profit": "coins", "gained": "coins", "lost": "coins", "pph": "coins",
    "kills": "weapon", "kd": "weaponmod", "raids": "grenade",
    "avg_raid": "coins", "loadout": "shield", "loot": "allitems", "session": "timereset",
}

# ── Colours ─────────────────────────────────────────────────────────────────

BG = "#0c0e11"
BG_PANEL = "#131720"
BG_CARD = "#161b24"
BG_ENTRY = "#1c2230"
ACCENT = "#00e5a0"
ACCENT_DIM = "#00b37d"
RED = "#ff4d6a"
YELLOW = "#ffc845"
WHITE = "#e4e8ee"
GREY = "#5a6377"
GREY_LIGHT = "#8892a4"
BORDER = "#242c3a"
BLUE = "#4da6ff"
ORANGE = "#ff9f43"

# ── Emoji fallbacks ─────────────────────────────────────────────────────────

ICO_SKULL = "\U0001F480"; ICO_UP = "\u25B2"; ICO_DOWN = "\u25BC"
ICO_CHART = "\u2197"; ICO_FIRE = "\U0001F525"; ICO_CHECK = "\u2714"
ICO_CROSS = "\u2718"; ICO_RAID = "\u26A1"; ICO_HELP = "\u2753"
ICO_PLUS = "\u2795"; ICO_TARGET = "\U0001F3AF"; ICO_MONEY = "\U0001F4B0"
ICO_ROCKET = "\U0001F680"; ICO_STAR = "\u2B50"; ICO_SWORD = "\u2694"
ICO_LOOT = "\U0001F4E6"; ICO_SHIELD = "\U0001F6E1"; ICO_COIN = "\U0001FA99"
ICO_CLOCK = "\u23F1"; ICO_GEAR = "\u2699"

FE = "Segoe UI Emoji"
FM = "Consolas"


# ── Tray Icon Image Generator ──────────────────────────────────────────────

def create_tray_image():
    """Generate a small tray icon image. Uses cached game icon if available."""
    # Try to use the coins icon from cache
    coins_path = ICONS_DIR / "coins.png"
    if HAS_PIL and coins_path.exists():
        try:
            return Image.open(coins_path).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
        except Exception:
            pass

    # Fallback: generate a simple icon
    if HAS_PIL:
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([4, 4, 60, 60], radius=10, fill=(12, 14, 17, 240))
        draw.ellipse([16, 16, 48, 48], outline=(0, 229, 160, 255), width=3)
        draw.ellipse([26, 26, 38, 38], fill=(0, 229, 160, 255))
        return img
    return None


# ── Icon Manager ───────────────────────────────────────────────────────────

class IconManager:
    def __init__(self):
        self.tk_icons = {}
        self._raw = {}
        ICONS_DIR.mkdir(parents=True, exist_ok=True)

    def fetch_all(self, callback=None):
        def _do():
            count = 0
            for name, url in ICON_URLS.items():
                p = ICONS_DIR / f"{name}.png"
                if p.exists():
                    count += 1
                    continue
                try:
                    r = requests.get(url, timeout=8)
                    if r.status_code == 200:
                        with open(p, "wb") as f:
                            f.write(r.content)
                        count += 1
                except Exception:
                    pass
            if callback:
                callback(count, len(ICON_URLS))
        threading.Thread(target=_do, daemon=True).start()

    def load_all(self):
        if not HAS_PIL:
            return
        for name in ICON_URLS:
            p = ICONS_DIR / f"{name}.png"
            if p.exists():
                try:
                    self._raw[name] = Image.open(p).convert("RGBA")
                except Exception:
                    pass

    def get(self, name, size=20):
        if not HAS_PIL:
            return None
        key = f"{name}_{size}"
        if key in self.tk_icons:
            return self.tk_icons[key]
        raw = self._raw.get(name)
        if raw is None:
            p = ICONS_DIR / f"{name}.png"
            if p.exists():
                try:
                    raw = Image.open(p).convert("RGBA")
                    self._raw[name] = raw
                except Exception:
                    return None
            else:
                return None
        try:
            resized = raw.resize((size, size), Image.Resampling.LANCZOS)
            tk_img = ImageTk.PhotoImage(resized)
            self.tk_icons[key] = tk_img
            return tk_img
        except Exception:
            return None

    def get_for(self, ui_key, size=20):
        n = ICON_MAP.get(ui_key)
        return self.get(n, size) if n else None

    @property
    def loaded_count(self):
        return len(self._raw)


def icon_label(parent, im, icon_key, text, size=16, **kw):
    img = im.get_for(icon_key, size) if im else None
    if img:
        l = tk.Label(parent, image=img, text=f" {text}", compound="left", **kw)
        l._ico = img
    else:
        l = tk.Label(parent, text=text, **kw)
    return l


# ── Data Classes ────────────────────────────────────────────────────────────

class PriceFetcher:
    def __init__(self):
        self.prices = {}; self.item_data = {}; self.last_fetch = None; self.source = None
        DATA_DIR.mkdir(parents=True, exist_ok=True); self._load()

    def _load(self):
        if PRICE_CACHE_FILE.exists():
            try:
                with open(PRICE_CACHE_FILE, "r") as f:
                    c = json.load(f)
                self.prices = c.get("prices", {}); self.item_data = c.get("item_data", {})
                self.last_fetch = c.get("last_fetch"); self.source = c.get("source")
            except (json.JSONDecodeError, IOError):
                pass

    def _save(self):
        with open(PRICE_CACHE_FILE, "w") as f:
            json.dump({"prices": self.prices, "item_data": self.item_data,
                        "last_fetch": self.last_fetch, "source": self.source}, f, indent=2)

    def needs_refresh(self):
        if not self.last_fetch or not self.prices: return True
        try: return (datetime.now() - datetime.fromisoformat(self.last_fetch)).total_seconds() > PRICE_CACHE_MAX_AGE_HOURS * 3600
        except: return True

    def fetch(self, callback=None):
        def _do():
            s, m = self._try()
            if callback: callback(s, m)
        threading.Thread(target=_do, daemon=True).start()

    def _try(self):
        try:
            r = requests.get(ARDB_API, timeout=10)
            if r.status_code == 200:
                items = r.json()
                if isinstance(items, list) and items: return self._parse(items, "ardb.app")
        except: pass
        try: return self._mf()
        except Exception as e: return False, f"APIs failed: {e}"

    def _parse(self, items, src):
        c = 0
        for it in items:
            n = it.get("name", "").strip()
            if not n: continue
            k = n.lower()
            s = (it.get("sellPrice") or it.get("sell_price") or it.get("price")
                 or it.get("value") or it.get("sellValue") or it.get("sell_value"))
            if s is not None:
                try: self.prices[k] = int(s); c += 1
                except: pass
            self.item_data[k] = {"name": n, "rarity": it.get("rarity", ""),
                                  "weight": it.get("weight"),
                                  "category": it.get("category", it.get("type", ""))}
        self.last_fetch = datetime.now().isoformat(); self.source = src; self._save()
        return True, f"Loaded {c} prices from {src}"

    def _mf(self):
        all_items, page = [], 1
        while page <= 50:
            r = requests.get(METAFORGE_API, params={"page": page, "limit": 100}, timeout=10)
            if r.status_code != 200: break
            d = r.json()
            items = d.get("items", d.get("data", [])) if isinstance(d, dict) else d if isinstance(d, list) else []
            if not items: break
            all_items.extend(items)
            p = d.get("pagination", {}) if isinstance(d, dict) else {}
            if not p.get("hasNextPage", False) and page >= p.get("totalPages", page): break
            page += 1
        if not all_items: return False, "MetaForge returned no items"
        return self._parse(all_items, "metaforge.app")

    def get_price(self, name): return self.prices.get(name.lower())
    def search(self, query):
        q = query.lower()
        r = [(info.get("name", k), self.prices.get(k)) for k, info in self.item_data.items() if q in k]
        r.sort(key=lambda x: x[1] if x[1] is not None else -1, reverse=True); return r[:10]
    @property
    def item_count(self): return len(self.prices)


class ItemsDB:
    def __init__(self):
        self.items = {}
        if ITEMS_DB_FILE.exists():
            try:
                with open(ITEMS_DB_FILE, "r") as f: self.items = json.load(f)
            except: pass
    def save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(ITEMS_DB_FILE, "w") as f: json.dump(self.items, f, indent=2)
    def get_price(self, name): return self.items.get(name.lower())
    def set_price(self, name, price): self.items[name.lower()] = price; self.save()


class PriceLookup:
    def __init__(self, fetcher, local_db): self.fetcher = fetcher; self.local_db = local_db
    def get_price(self, name): return self.local_db.get_price(name) or self.fetcher.get_price(name)
    def search(self, query):
        results = {}
        for name, price in self.fetcher.search(query):
            k = name.lower(); lp = self.local_db.get_price(name)
            results[k] = (name, lp if lp is not None else price)
        q = query.lower()
        for k, p in self.local_db.items.items():
            if q in k and k not in results: results[k] = (k.title(), p)
        items = list(results.values())
        items.sort(key=lambda x: x[1] if x[1] is not None else -1, reverse=True); return items[:10]
    def set_manual_price(self, name, price): self.local_db.set_price(name, price)


class LoadoutManager:
    def __init__(self):
        self.loadouts = {}
        if LOADOUTS_FILE.exists():
            try:
                with open(LOADOUTS_FILE, "r") as f: self.loadouts = json.load(f)
            except: pass
    def save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOADOUTS_FILE, "w") as f: json.dump(self.loadouts, f, indent=2)
    def add(self, name, items): self.loadouts[name] = items; self.save()
    def remove(self, name): self.loadouts.pop(name, None); self.save()
    def get(self, name): return self.loadouts.get(name)
    def names(self): return list(self.loadouts.keys())
    def total_value(self, name): return sum(i.get("value", 0) for i in self.loadouts.get(name, []))


class AppConfig:
    def __init__(self):
        self.data = {"skip_welcome": False, "version": VERSION}
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r") as f: self.data = json.load(f)
            except: pass
        self.data["version"] = VERSION

    @property
    def show_welcome(self): return not self.data.get("skip_welcome", False)
    def set_skip_welcome(self, skip): self.data["skip_welcome"] = skip; self.save()
    def save(self):
        with open(CONFIG_FILE, "w") as f: json.dump(self.data, f, indent=2)


class SessionData:
    def __init__(self): self.reset()
    def reset(self):
        self.start_time = time.time(); self.kills = 0; self.deaths = 0
        self.loot_gained = []; self.loot_lost = []; self.raids = []
        self.current_raid = None; self.raid_count = 0; self.current_loadout_value = 0
    @property
    def total_gained(self): return sum(e["value"] for e in self.loot_gained)
    @property
    def total_lost(self): return sum(e["value"] for e in self.loot_lost)
    @property
    def net_profit(self): return self.total_gained - self.total_lost
    @property
    def kd_ratio(self):
        if self.deaths == 0: return f"{self.kills}.00" if self.kills > 0 else "0.00"
        return f"{self.kills / self.deaths:.2f}"
    @property
    def elapsed(self): return str(timedelta(seconds=int(time.time() - self.start_time)))
    @property
    def profit_per_hour(self):
        h = (time.time() - self.start_time) / 3600
        return int(self.net_profit / h) if h >= 0.01 else 0
    def start_raid(self, loadout_value=0):
        if self.current_raid is not None: self.end_raid(extracted=True)
        self.raid_count += 1; self.current_loadout_value = loadout_value
        self.current_raid = {"number": self.raid_count, "start": time.time(), "end": None,
            "kills": 0, "deaths": 0, "gained": 0, "lost": 0, "loadout_value": loadout_value}
    def end_raid(self, extracted=True):
        if self.current_raid is not None:
            self.current_raid["end"] = time.time(); self.current_raid["extracted"] = extracted
            self.raids.append(self.current_raid); self.current_raid = None; self.current_loadout_value = 0
    def add_kill(self):
        self.kills += 1
        if self.current_raid: self.current_raid["kills"] += 1
    def add_death(self):
        self.deaths += 1
        if self.current_raid: self.current_raid["deaths"] += 1
    def add_loot(self, item, value):
        self.loot_gained.append({"item": item, "value": value, "time": time.time()})
        if self.current_raid: self.current_raid["gained"] += value
    def add_loss(self, item, value):
        self.loot_lost.append({"item": item, "value": value, "time": time.time()})
        if self.current_raid: self.current_raid["lost"] += value
    def to_dict(self):
        return {"start_time": datetime.fromtimestamp(self.start_time).isoformat(),
            "duration": self.elapsed, "kills": self.kills, "deaths": self.deaths,
            "kd_ratio": self.kd_ratio, "total_gained": self.total_gained,
            "total_lost": self.total_lost, "net_profit": self.net_profit,
            "profit_per_hour": self.profit_per_hour, "raid_count": self.raid_count,
            "loot_gained": self.loot_gained, "loot_lost": self.loot_lost, "raids": self.raids}
    def save_to_file(self):
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = SESSIONS_DIR / f"session_{ts}.json"
        with open(path, "w") as f: json.dump(self.to_dict(), f, indent=2, default=str)
        return path


# ── Welcome Screen ─────────────────────────────────────────────────────────

class WelcomeScreen(tk.Toplevel):
    def __init__(self, parent, config, icons):
        super().__init__(parent)
        self.config = config; self.icons = icons; self.page = 0
        self.skip_var = tk.BooleanVar(value=not config.show_welcome)
        self.title("Welcome to Arc Tracker"); self.configure(bg=BG)
        self.geometry("520x580"); self.resizable(False, False); self.attributes("-topmost", True)
        self.update_idletasks()
        self.geometry(f"+{(self.winfo_screenwidth()//2)-260}+{(self.winfo_screenheight()//2)-290}")

        self.pages = [self._p1, self._p2, self._p3, self._p4, self._p5]
        self.content = tk.Frame(self, bg=BG); self.content.pack(fill="both", expand=True)
        self.nav = tk.Frame(self, bg=BG_PANEL, height=50); self.nav.pack(fill="x", side="bottom"); self.nav.pack_propagate(False)
        self.dots = tk.Frame(self.nav, bg=BG_PANEL); self.dots.pack(side="left", padx=20, expand=True)
        self.bb = tk.Button(self.nav, text="Back", bg=BG_CARD, fg=GREY, font=(FM, 10), relief="flat", bd=0, cursor="hand2", command=self._prev, padx=16)
        self.nb = tk.Button(self.nav, text="Next", bg=ACCENT, fg=BG, font=(FM, 10, "bold"), relief="flat", bd=0, cursor="hand2", command=self._next, padx=16)
        self.nb.pack(side="right", padx=16, pady=10)
        for k in ("<Return>", "<Right>"): self.bind(k, lambda e: self._next())
        self.bind("<Left>", lambda e: self._prev()); self.bind("<Escape>", lambda e: self._fin())
        self._render()

    def _render(self):
        for w in self.content.winfo_children(): w.destroy()
        self.pages[self.page](self.content)
        for w in self.dots.winfo_children(): w.destroy()
        for i in range(len(self.pages)):
            tk.Label(self.dots, text="●", bg=BG_PANEL, fg=ACCENT if i == self.page else GREY, font=(FM, 10)).pack(side="left", padx=3)
        if self.page == 0: self.bb.pack_forget()
        else: self.bb.pack(side="left", padx=16, pady=10)
        self.nb.config(text=f"{ICO_ROCKET} Let's Go!" if self.page == len(self.pages)-1 else "Next")

    def _next(self):
        if self.page < len(self.pages)-1: self.page += 1; self._render()
        else: self._fin()
    def _prev(self):
        if self.page > 0: self.page -= 1; self._render()
    def _fin(self): self.config.set_skip_welcome(self.skip_var.get()); self.destroy()

    def _il(self, p, ik, t, size=32, **kw):
        img = self.icons.get_for(ik, size)
        if img: l = tk.Label(p, image=img, text=f"  {t}", compound="left", **kw); l._ico = img
        else: l = tk.Label(p, text=t, **kw)
        return l

    def _body(self, p, t):
        tk.Label(p, text=t, bg=BG, fg=WHITE, font=(FM, 10), justify="left", anchor="w", wraplength=440).pack(anchor="w", padx=30)

    def _p1(self, f):
        tk.Frame(f, bg=BG, height=30).pack()
        hero = self.icons.get("coins", 64)
        if hero: hl = tk.Label(f, image=hero, bg=BG); hl._ico = hero; hl.pack(pady=(20, 10))
        else: tk.Label(f, text=ICO_TARGET, bg=BG, fg=ACCENT, font=(FE, 48)).pack(pady=(20, 10))
        tk.Label(f, text="Welcome to Arc Tracker", bg=BG, fg=WHITE, font=(FE, 20, "bold")).pack(pady=(0, 6))
        tk.Label(f, text=f"v{VERSION}", bg=BG, fg=GREY, font=(FM, 10)).pack(pady=(0, 20))
        tk.Frame(f, bg=BORDER, height=1, width=200).pack(pady=10)
        self._body(f, "Track your session profits, kills, deaths,\nand loot across your Arc Raiders raids.\n\nSee exactly how much you're making (or losing)\nper hour, per raid, and per session.")
        tk.Frame(f, bg=BG, height=20).pack()
        tk.Label(f, text="Let's get you set up — takes a minute.", bg=BG, fg=ACCENT, font=(FM, 9)).pack()

    def _p2(self, f):
        tk.Frame(f, bg=BG, height=20).pack()
        self._il(f, "profit", "How It Works", size=24, bg=BG, fg=YELLOW, font=(FE, 18, "bold")).pack(anchor="w", padx=30, pady=(20, 16))
        for ik, col, t, d in [
            ("raids", YELLOW, "Start a Raid", "Press Ctrl+R when heading topside.\nPick your loadout so we know what's at risk."),
            ("loot", ACCENT, "Log Your Loot", "Press Ctrl+L when you pick up something.\nPrice auto-fills from the database."),
            ("kills", RED, "Deaths Are Tracked", "Press Ctrl+D if you die. Loadout cost\nis automatically counted as a loss."),
            ("profit", ACCENT, "Extract Safely", "Press Ctrl+E when you make it out.\nProfit for that raid gets locked in."),
        ]:
            r = tk.Frame(f, bg=BG); r.pack(fill="x", padx=30, pady=6)
            img = self.icons.get_for(ik, 24)
            if img: il = tk.Label(r, image=img, bg=BG); il._ico = img; il.pack(side="left", padx=(0, 12))
            else: tk.Label(r, text="●", bg=BG, fg=col, font=(FE, 14)).pack(side="left", padx=(0, 12))
            tf = tk.Frame(r, bg=BG); tf.pack(side="left", fill="x", expand=True)
            tk.Label(tf, text=t, bg=BG, fg=WHITE, font=(FM, 11, "bold"), anchor="w").pack(anchor="w")
            tk.Label(tf, text=d, bg=BG, fg=GREY_LIGHT, font=(FM, 9), anchor="w", justify="left").pack(anchor="w")

    def _p3(self, f):
        tk.Frame(f, bg=BG, height=20).pack()
        self._il(f, "kills", "Your Hotkeys", size=24, bg=BG, fg=ACCENT, font=(FE, 18, "bold")).pack(anchor="w", padx=30, pady=(20, 12))
        tk.Label(f, text="Work globally — even when Arc Raiders is focused.", bg=BG, fg=GREY_LIGHT, font=(FM, 9)).pack(anchor="w", padx=30, pady=(0, 12))
        for key, desc, col in [
            ("Ctrl + R", f"{ICO_RAID} Start raid", YELLOW), ("Ctrl + E", f"{ICO_CHECK} End raid", ACCENT),
            ("Ctrl + L", f"{ICO_LOOT} Add loot", ACCENT), ("Ctrl + K", f"{ICO_SWORD} Log kill", WHITE),
            ("Ctrl + D", f"{ICO_SKULL} Death (auto-loses loadout)", RED),
            ("Ctrl + H", f"{ICO_SHIELD} Hide/show overlay", BLUE), ("Ctrl + Q", f"{ICO_CROSS} Quit", GREY_LIGHT),
        ]:
            r = tk.Frame(f, bg=BG); r.pack(fill="x", padx=30, pady=3)
            tk.Label(r, text=key, bg=BG_CARD, fg=ACCENT, font=(FM, 9, "bold"), width=14, anchor="w", padx=8, pady=4).pack(side="left")
            tk.Label(r, text=desc, bg=BG, fg=col, font=(FE, 9), anchor="w", padx=10).pack(side="left")
        tk.Frame(f, bg=BG, height=12).pack()
        tk.Label(f, text="The app also sits in your system tray for quick access.", bg=BG, fg=GREY, font=(FM, 8)).pack(padx=30)

    def _p4(self, f):
        tk.Frame(f, bg=BG, height=20).pack()
        self._il(f, "loadout", "Loadouts", size=24, bg=BG, fg=BLUE, font=(FE, 18, "bold")).pack(anchor="w", padx=30, pady=(20, 12))
        self._body(f, "Loadouts save your usual gear with values.\nWhen you die, the cost is auto-deducted.\nNo more guessing how much that death cost you.")
        tk.Frame(f, bg=BG, height=16).pack()
        ex = tk.Frame(f, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER); ex.pack(fill="x", padx=40, pady=8)
        self._il(ex, "loadout", "Standard Kit", size=16, bg=BG_CARD, fg=WHITE, font=(FE, 10, "bold")).pack(anchor="w", padx=12, pady=(8, 4))
        for n, v in [("Ferro II", "2,400"), ("Meds x3", "600"), ("Ammo Pack", "350")]:
            ir = tk.Frame(ex, bg=BG_CARD); ir.pack(fill="x", padx=16, pady=1)
            tk.Label(ir, text=n, bg=BG_CARD, fg=GREY_LIGHT, font=(FM, 9)).pack(side="left")
            self._il(ir, "profit", v, size=12, bg=BG_CARD, fg=ACCENT, font=(FM, 9)).pack(side="right")
        tk.Frame(ex, bg=BORDER, height=1).pack(fill="x", padx=12, pady=4)
        self._il(ex, "profit", "Total: 3,350", size=14, bg=BG_CARD, fg=WHITE, font=(FE, 10, "bold")).pack(anchor="e", padx=12, pady=(0, 8))

    def _p5(self, f):
        tk.Frame(f, bg=BG, height=30).pack()
        tk.Label(f, text=ICO_ROCKET, bg=BG, fg=YELLOW, font=(FE, 48)).pack(pady=(30, 10))
        tk.Label(f, text="You're All Set!", bg=BG, fg=WHITE, font=(FE, 22, "bold")).pack(pady=(0, 6))
        tk.Frame(f, bg=BORDER, height=1, width=200).pack(pady=14)
        self._body(f, "The overlay appears top-left. Drag to move it.\nItem prices are fetched automatically.\nLook for the icon in your system tray!")
        tk.Frame(f, bg=BG, height=20).pack()
        tips = tk.Frame(f, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER); tips.pack(fill="x", padx=40, pady=8)
        tk.Label(tips, text=f"{ICO_STAR} Quick Tips", bg=BG_CARD, fg=YELLOW, font=(FE, 10, "bold")).pack(anchor="w", padx=12, pady=(8, 4))
        for t in ["Run as Administrator for hotkeys", "Ctrl+H hides overlay during fights", "Right-click tray icon for options"]:
            tk.Label(tips, text=f"  {ICO_CHECK}  {t}", bg=BG_CARD, fg=GREY_LIGHT, font=(FE, 9), anchor="w").pack(anchor="w", padx=12, pady=1)
        tk.Frame(tips, bg=BG_CARD, height=6).pack()

        # Don't show again toggle
        tk.Frame(f, bg=BG, height=12).pack()
        tk.Checkbutton(
            f, text="  Don't show this again on startup",
            variable=self.skip_var, bg=BG, fg=GREY_LIGHT,
            selectcolor=BG_ENTRY, activebackground=BG,
            activeforeground=WHITE, font=(FM, 9),
            highlightthickness=0, bd=0, cursor="hand2",
        ).pack(padx=40, anchor="w")


# ── Help / Dialogs (same as before, condensed) ────────────────────────────

class HelpWindow(tk.Toplevel):
    def __init__(self, parent, icons):
        super().__init__(parent); self.icons = icons; self.title("Arc Tracker - Help")
        self.configure(bg=BG); self.geometry("500x580"); self.resizable(False, False); self.attributes("-topmost", True)
        self.update_idletasks(); self.geometry(f"+{(self.winfo_screenwidth()//2)-250}+{(self.winfo_screenheight()//2)-290}")
        canvas = tk.Canvas(self, bg=BG, highlightthickness=0); sb = tk.Scrollbar(self, orient="vertical", command=canvas.yview)
        sf = tk.Frame(canvas, bg=BG); sf.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=sf, anchor="nw", width=480); canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True, padx=10, pady=10); sb.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
        self.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>"))
        f = sf
        tk.Label(f, text=f"{ICO_TARGET} ARC TRACKER v{VERSION}", bg=BG, fg=ACCENT, font=(FE, 14, "bold")).pack(anchor="w", pady=(10, 10))
        tk.Frame(f, bg=BORDER, height=1).pack(fill="x", pady=4)
        tk.Label(f, text="HOTKEYS", bg=BG, fg=ACCENT, font=(FM, 11, "bold")).pack(anchor="w", pady=(8, 4))
        for key, desc in [("Ctrl+K", "Kill"), ("Ctrl+D", "Death (auto-loses loadout)"), ("Ctrl+L", "Add loot"), ("Ctrl+Shift+L", "Manual loss"), ("Ctrl+R", "Start raid"), ("Ctrl+E", "End raid"), ("Ctrl+H", "Toggle overlay"), ("Ctrl+Shift+S", "Save session"), ("Ctrl+P", "Refresh prices"), ("Ctrl+Q", "Quit")]:
            r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=2)
            tk.Label(r, text=key, bg=BG_CARD, fg=ACCENT, font=(FM, 9, "bold"), width=18, anchor="w", padx=6, pady=3).pack(side="left")
            tk.Label(r, text=desc, bg=BG, fg=WHITE, font=(FM, 9), padx=8).pack(side="left")
        for t, c, txt in [("LOADOUTS", BLUE, f"Save gear via {ICO_PLUS}. Pick on Ctrl+R. Deaths auto-deduct."), ("PRICES", ACCENT, "Auto-fetched from ardb.app. Cached 6hrs. Ctrl+P refresh."), ("TRAY ICON", YELLOW, "Right-click the tray icon to show/hide, open help, or quit."), ("DATA", GREY_LIGHT, f"Saved in: {DATA_DIR}")]:
            tk.Frame(f, bg=BORDER, height=1).pack(fill="x", pady=6)
            tk.Label(f, text=t, bg=BG, fg=c, font=(FM, 11, "bold")).pack(anchor="w", pady=(8, 4))
            tk.Label(f, text=txt, bg=BG, fg=WHITE, font=(FM, 9), justify="left", wraplength=460).pack(anchor="w", padx=4)
        tk.Button(f, text="Got it", bg=ACCENT, fg=BG, font=(FM, 11, "bold"), relief="flat", bd=0, command=self.destroy, cursor="hand2", padx=20, pady=6).pack(pady=(16, 20))


class LoadoutEditorDialog(tk.Toplevel):
    def __init__(self, parent, lookup, lm, icons):
        super().__init__(parent); self.lookup, self.lm, self.icons = lookup, lm, icons; self.items = []
        self.title("Manage Loadouts"); self.configure(bg=BG); self.geometry("420x500"); self.resizable(False, False)
        self.attributes("-topmost", True); self.grab_set(); self.update_idletasks()
        self.geometry(f"+{(self.winfo_screenwidth()//2)-210}+{(self.winfo_screenheight()//2)-250}")
        icon_label(self, icons, "loadout", " YOUR LOADOUTS", size=18, bg=BG, fg=ACCENT, font=(FE, 10, "bold")).pack(anchor="w", padx=16, pady=(12, 4))
        self.lf = tk.Frame(self, bg=BG); self.lf.pack(fill="x", padx=16); self._rl()
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=16, pady=8)
        tk.Label(self, text=f"{ICO_PLUS} CREATE NEW", bg=BG, fg=YELLOW, font=(FE, 10, "bold")).pack(anchor="w", padx=16, pady=(4, 4))
        nr = tk.Frame(self, bg=BG); nr.pack(fill="x", padx=16, pady=2)
        tk.Label(nr, text="Name:", bg=BG, fg=GREY, font=(FM, 9), width=8, anchor="w").pack(side="left")
        self.nv = tk.StringVar()
        tk.Entry(nr, textvariable=self.nv, bg=BG_ENTRY, fg=WHITE, insertbackground=WHITE, font=(FM, 10), relief="flat", highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER).pack(side="left", fill="x", expand=True)
        er = tk.Frame(self, bg=BG); er.pack(fill="x", padx=16, pady=4)
        tk.Label(er, text="Item:", bg=BG, fg=GREY, font=(FM, 9), width=8, anchor="w").pack(side="left")
        self.iv = tk.StringVar()
        self.ie = tk.Entry(er, textvariable=self.iv, bg=BG_ENTRY, fg=WHITE, insertbackground=WHITE, font=(FM, 10), relief="flat", highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER, width=18); self.ie.pack(side="left")
        tk.Label(er, text=" Val:", bg=BG, fg=GREY, font=(FM, 9)).pack(side="left")
        self.vv = tk.StringVar()
        tk.Entry(er, textvariable=self.vv, bg=BG_ENTRY, fg=WHITE, insertbackground=WHITE, font=(FM, 10), relief="flat", highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER, width=8).pack(side="left", padx=(2, 0))
        self.iv.trace_add("write", lambda *_: self._oic())
        tk.Button(self, text=f"{ICO_PLUS} Add Item", bg=BG_CARD, fg=ACCENT, font=(FE, 9), relief="flat", bd=0, cursor="hand2", command=self._ai).pack(fill="x", padx=16, pady=4)
        self.nf = tk.Frame(self, bg=BG); self.nf.pack(fill="both", expand=True, padx=16)
        self.tl = tk.Label(self, text="Total: 0", bg=BG, fg=WHITE, font=(FM, 10, "bold")); self.tl.pack(anchor="w", padx=16)
        bf = tk.Frame(self, bg=BG); bf.pack(fill="x", padx=16, pady=(8, 12))
        tk.Button(bf, text="Close", bg=BG_PANEL, fg=GREY, font=(FM, 10), relief="flat", bd=0, command=self.destroy, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(bf, text=f"{ICO_CHECK} Save", bg=ACCENT, fg=BG, font=(FE, 10, "bold"), relief="flat", bd=0, command=self._sv, cursor="hand2").pack(side="right", expand=True, fill="x", padx=(4, 0))
        self.bind("<Escape>", lambda e: self.destroy())
    def _oic(self):
        q = self.iv.get().strip()
        if len(q) >= 2:
            p = self.lookup.get_price(q)
            if p and not self.vv.get(): self.vv.set(str(p))
    def _ai(self):
        n, v = self.iv.get().strip(), self.vv.get().strip()
        if not n or not v: return
        try: val = int(v)
        except: return
        self.items.append({"item": n, "value": val}); self.iv.set(""); self.vv.set(""); self.ie.focus_set(); self._rn()
    def _rn(self):
        for w in self.nf.winfo_children(): w.destroy()
        t = 0
        for i, it in enumerate(self.items):
            r = tk.Frame(self.nf, bg=BG); r.pack(fill="x", pady=1)
            tk.Label(r, text=f"  {it['item']}", bg=BG, fg=WHITE, font=(FM, 9)).pack(side="left")
            tk.Label(r, text=f"{it['value']:,}", bg=BG, fg=ACCENT, font=(FM, 9)).pack(side="right")
            idx = i; tk.Button(r, text=ICO_CROSS, bg=BG, fg=RED, font=(FE, 8), relief="flat", bd=0, cursor="hand2", command=lambda ix=idx: self._rm(ix)).pack(side="right", padx=4)
            t += it["value"]
        self.tl.config(text=f"Total: {t:,}")
    def _rm(self, i):
        if 0 <= i < len(self.items): self.items.pop(i); self._rn()
    def _rl(self):
        for w in self.lf.winfo_children(): w.destroy()
        if not self.lm.names(): tk.Label(self.lf, text="No loadouts yet", bg=BG, fg=GREY, font=(FM, 9)).pack(anchor="w"); return
        for name in self.lm.names():
            total = self.lm.total_value(name)
            r = tk.Frame(self.lf, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER); r.pack(fill="x", pady=2)
            icon_label(r, self.icons, "loadout", f" {name}", size=14, bg=BG_CARD, fg=WHITE, font=(FM, 10, "bold")).pack(side="left", padx=4, pady=4)
            icon_label(r, self.icons, "profit", f" {total:,}", size=14, bg=BG_CARD, fg=ACCENT, font=(FM, 10)).pack(side="right", padx=4)
            tk.Button(r, text=ICO_CROSS, bg=BG_CARD, fg=RED, font=(FE, 8), relief="flat", bd=0, cursor="hand2", command=lambda n=name: self._dl(n)).pack(side="right", padx=2)
    def _dl(self, n): self.lm.remove(n); self._rl()
    def _sv(self):
        n = self.nv.get().strip()
        if not n or not self.items: return
        self.lm.add(n, list(self.items)); self.items.clear(); self.nv.set(""); self._rn(); self._rl()


class RaidStartDialog(tk.Toplevel):
    def __init__(self, parent, lm, icons):
        super().__init__(parent); self.selected_value = 0; self.selected_name = None
        self.title("Start Raid"); self.configure(bg=BG); self.resizable(False, False)
        self.attributes("-topmost", True); self.grab_set()
        names = lm.names(); h = min(180+len(names)*42, 420) if names else 180
        self.geometry(f"360x{h}"); self.update_idletasks()
        self.geometry(f"+{(self.winfo_screenwidth()//2)-180}+{(self.winfo_screenheight()//2)-(h//2)}")
        tk.Label(self, text=f"{ICO_RAID} STARTING RAID", bg=BG, fg=YELLOW, font=(FE, 12, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(self, text="Pick your loadout:", bg=BG, fg=GREY, font=(FM, 9)).pack(anchor="w", padx=16, pady=(0, 8))
        if names:
            for name in names:
                total = lm.total_value(name)
                img = icons.get("shield", 16)
                btn = tk.Button(self, text=f" {name}  ({total:,})", image=img if img else "", compound="left" if img else "none", bg=BG_CARD, fg=WHITE, font=(FM, 10), relief="flat", bd=0, cursor="hand2", activebackground=ACCENT, activeforeground=BG, command=lambda n=name, v=total: self._p(n, v), anchor="w", padx=12, pady=6)
                if img: btn._ico = img
                btn.pack(fill="x", padx=16, pady=2)
        else: tk.Label(self, text=f"No loadouts. Use {ICO_PLUS} to create one.", bg=BG, fg=GREY, font=(FE, 9)).pack(anchor="w", padx=16, pady=8)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=16, pady=8)
        tk.Button(self, text="Skip (no loadout)", bg=BG_PANEL, fg=GREY, font=(FM, 10), relief="flat", bd=0, cursor="hand2", command=lambda: self._p(None, 0)).pack(fill="x", padx=16, pady=(0, 12))
        self.bind("<Escape>", lambda e: self._p(None, 0))
    def _p(self, n, v): self.selected_name = n; self.selected_value = v; self.destroy()


class ItemEntryDialog(tk.Toplevel):
    def __init__(self, parent, lookup, icons, title="Add Loot"):
        super().__init__(parent); self.lookup, self.icons = lookup, icons; self.result = None
        self.title(title); self.configure(bg=BG); self.geometry("380x320"); self.resizable(False, False)
        self.attributes("-topmost", True); self.grab_set(); self.update_idletasks()
        self.geometry(f"+{(self.winfo_screenwidth()//2)-190}+{(self.winfo_screenheight()//2)-160}")
        icon_label(self, icons, "loot", " Item Name", size=16, bg=BG, fg=GREY, font=(FM, 9)).pack(anchor="w", padx=16, pady=(16, 2))
        self.nv = tk.StringVar()
        self.ne = tk.Entry(self, textvariable=self.nv, bg=BG_ENTRY, fg=WHITE, insertbackground=WHITE, font=(FM, 11), relief="flat", bd=0, highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER)
        self.ne.pack(fill="x", padx=16, pady=(0, 2)); self.ne.focus_set(); self.nv.trace_add("write", self._onc)
        self.sf = tk.Frame(self, bg=BG_ENTRY, highlightthickness=1, highlightbackground=BORDER)
        self.sl = tk.Listbox(self.sf, bg=BG_ENTRY, fg=WHITE, font=(FM, 9), relief="flat", bd=0, selectbackground=ACCENT, selectforeground=BG, height=4, activestyle="none")
        self.sl.pack(fill="both", expand=True); self.sl.bind("<<ListboxSelect>>", self._ons); self._sv2 = False; self._sd = []
        icon_label(self, icons, "profit", " Value", size=14, bg=BG, fg=GREY, font=(FM, 9)).pack(anchor="w", padx=16, pady=(8, 2))
        self.vv = tk.StringVar()
        self.ve = tk.Entry(self, textvariable=self.vv, bg=BG_ENTRY, fg=WHITE, insertbackground=WHITE, font=(FM, 11), relief="flat", bd=0, highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER)
        self.ve.pack(fill="x", padx=16)
        tk.Label(self, text="Quantity", bg=BG, fg=GREY, font=(FM, 9)).pack(anchor="w", padx=16, pady=(8, 2))
        self.qv = tk.StringVar(value="1")
        tk.Entry(self, textvariable=self.qv, bg=BG_ENTRY, fg=WHITE, insertbackground=WHITE, font=(FM, 11), relief="flat", bd=0, highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER).pack(fill="x", padx=16)
        bf = tk.Frame(self, bg=BG); bf.pack(fill="x", padx=16, pady=(16, 12))
        tk.Button(bf, text="Cancel", bg=BG_PANEL, fg=GREY, font=(FM, 10), relief="flat", bd=0, command=self.destroy, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(bf, text=f"{ICO_CHECK} Add", bg=ACCENT, fg=BG, font=(FE, 10, "bold"), relief="flat", bd=0, command=self._sub, cursor="hand2").pack(side="right", expand=True, fill="x", padx=(4, 0))
        self.bind("<Return>", lambda e: self._sub()); self.bind("<Escape>", lambda e: self.destroy())
    def _onc(self, *_):
        q = self.nv.get().strip()
        if len(q) >= 2:
            m = self.lookup.search(q)
            if m:
                self._sd = m; self.sl.delete(0, tk.END)
                for n, p in m: self.sl.insert(tk.END, f"{n}  ({p:,})" if p else n)
                if not self._sv2: self.sf.pack(fill="x", padx=16, after=self.ne); self._sv2 = True
                p = self.lookup.get_price(q)
                if p: self.vv.set(str(p))
            else: self._hs()
        else: self._hs()
    def _hs(self):
        if self._sv2: self.sf.pack_forget(); self._sv2 = False
    def _ons(self, e):
        sel = self.sl.curselection()
        if sel and sel[0] < len(self._sd):
            n, p = self._sd[sel[0]]; self.nv.set(n)
            if p: self.vv.set(str(p))
            self._hs(); self.ve.focus_set()
    def _sub(self):
        n = self.nv.get().strip(); v = self.vv.get().strip()
        if not n: return
        try: val = int(v)
        except: self.ve.focus_set(); return
        try: qty = int(self.qv.get().strip()) if self.qv.get().strip() else 1
        except: qty = 1
        self.lookup.set_manual_price(n, val); self.result = (n, val*qty); self.destroy()


# ── Overlay ─────────────────────────────────────────────────────────────────

class OverlayApp:
    def __init__(self):
        self.session = SessionData()
        self.fetcher = PriceFetcher()
        self.local_db = ItemsDB()
        self.lookup = PriceLookup(self.fetcher, self.local_db)
        self.loadout_mgr = LoadoutManager()
        self.config = AppConfig()
        self.icons = IconManager()
        self.visible = True
        self.feed_lines = []
        self.tray_icon = None

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

        self.root = tk.Tk()
        self.root.title("Arc Tracker")
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", OVERLAY_OPACITY)
        self.root.configure(bg=BG)
        self.root.geometry(f"{OVERLAY_WIDTH}x{OVERLAY_HEIGHT}+{DEFAULT_X}+{DEFAULT_Y}")
        self.root.resizable(False, False)
        self._drag_data = {"x": 0, "y": 0}

        # Remove title bar but keep taskbar presence
        # We do this after the window is mapped so Windows has a HWND
        self.root.after(10, self._strip_title_bar)

        # Set window icon (use cached coins icon or fallback)
        self.root.after(100, self._set_window_icon)

        self.icons.load_all()
        self.icons.fetch_all(callback=self._on_icons_fetched)

        self._build_ui()
        self._register_hotkeys()
        self._update_loop()

        if self.fetcher.needs_refresh():
            self._add_feed(f"{ICO_CHART} Fetching prices...", YELLOW)
            self.fetcher.fetch(callback=self._on_prices_fetched)
        else:
            self._add_feed(f"{ICO_CHECK} {self.fetcher.item_count} prices loaded", ACCENT)

        if self.config.show_welcome:
            self.root.after(500, lambda: WelcomeScreen(self.root, self.config, self.icons))

        # Start tray icon
        self._start_tray()

    def _start_tray(self):
        if not HAS_TRAY or not HAS_PIL:
            return

        def _show(icon, item):
            self.root.after(0, self._show_overlay)

        def _hide(icon, item):
            self.root.after(0, self._hide_overlay)

        def _help(icon, item):
            self.root.after(0, lambda: HelpWindow(self.root, self.icons))

        def _welcome(icon, item):
            self.root.after(0, lambda: WelcomeScreen(self.root, self.config, self.icons))

        def _quit(icon, item):
            self.root.after(0, self._quit)

        tray_image = create_tray_image()
        if tray_image is None:
            return

        menu = pystray.Menu(
            TrayItem("Show Overlay", _show, default=True),
            TrayItem("Hide Overlay", _hide),
            pystray.Menu.SEPARATOR,
            TrayItem("Help", _help),
            TrayItem("Show Welcome", _welcome),
            pystray.Menu.SEPARATOR,
            TrayItem("Quit", _quit),
        )

        self.tray_icon = pystray.Icon("ArcTracker", tray_image, "Arc Tracker", menu)

        # Run tray in a non-daemon thread so it survives --noconsole exe mode.
        # Use setup callback so pystray signals when it's ready.
        def _run_tray():
            self.tray_icon.run(setup=lambda icon: None)

        self._tray_thread = threading.Thread(target=_run_tray, daemon=False)
        self._tray_thread.start()

    def _show_overlay(self):
        self.root.deiconify()
        self.visible = True

    def _hide_overlay(self):
        self.root.withdraw()
        self.visible = False

    def _strip_title_bar(self):
        """Remove the Windows title bar and borders but keep taskbar presence."""
        try:
            GWL_STYLE = -16
            # Standard window styles
            WS_CAPTION = 0x00C00000      # Title bar
            WS_THICKFRAME = 0x00040000   # Resize border
            WS_MINIMIZEBOX = 0x00020000
            WS_MAXIMIZEBOX = 0x00010000
            WS_SYSMENU = 0x00080000
            WS_POPUP = 0x80000000
            WS_VISIBLE = 0x10000000

            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            if hwnd == 0:
                hwnd = self.root.winfo_id()

            # Get current style, strip title bar and borders, keep as popup
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
            style = style & ~WS_CAPTION
            style = style & ~WS_THICKFRAME
            style = style & ~WS_MAXIMIZEBOX
            style = style | WS_POPUP | WS_VISIBLE | WS_MINIMIZEBOX | WS_SYSMENU

            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style)

            # Also set APPWINDOW extended style to ensure taskbar presence
            GWL_EXSTYLE = -20
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080

            exstyle = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            exstyle = exstyle & ~WS_EX_TOOLWINDOW
            exstyle = exstyle | WS_EX_APPWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, exstyle)

            # SWP_FRAMECHANGED forces Windows to re-read the style
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_FRAMECHANGED = 0x0020
            ctypes.windll.user32.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
            )
        except Exception:
            # Fallback: use overrideredirect if Windows API fails (e.g. not on Windows)
            self.root.overrideredirect(True)

    def _set_window_icon(self):
        """Set the taskbar/window icon using a cached game icon."""
        try:
            # Try the coins icon first
            coins_path = ICONS_DIR / "coins.png"
            if coins_path.exists() and HAS_PIL:
                img = Image.open(coins_path).convert("RGBA")
                # tkinter needs PhotoImage for iconphoto
                sizes = [img.resize((s, s), Image.Resampling.LANCZOS) for s in [64, 32, 16]]
                tk_icons = [ImageTk.PhotoImage(s) for s in sizes]
                self.root.iconphoto(True, *tk_icons)
                self._window_icons = tk_icons  # prevent GC
                return
        except Exception:
            pass

        # Try the .ico file next
        try:
            ico_path = Path(sys.argv[0]).parent / "arc_tracker.ico"
            if ico_path.exists():
                self.root.iconbitmap(str(ico_path))
        except Exception:
            pass

    def _on_icons_fetched(self, count, total):
        self.root.after(0, self._reload_icons, count, total)

    def _reload_icons(self, count, total):
        self.icons.load_all()
        if count > 0:
            self._add_feed(f"{ICO_CHECK} {count}/{total} game icons loaded", ACCENT)
        for w in self.root.winfo_children(): w.destroy()
        self._build_ui()
        # Update tray icon with game icon if now available
        if self.tray_icon and HAS_PIL:
            new_img = create_tray_image()
            if new_img:
                self.tray_icon.icon = new_img

    def _on_prices_fetched(self, s, m):
        self.root.after(0, self._add_feed, f"{ICO_CHECK if s else ICO_CROSS} {m}", ACCENT if s else RED)

    def _build_ui(self):
        root = self.root; im = self.icons
        tb = tk.Frame(root, bg=BG_PANEL, height=34, cursor="fleur"); tb.pack(fill="x"); tb.pack_propagate(False)
        icon_label(tb, im, "kills", " ARC TRACKER", size=16, bg=BG_PANEL, fg=ACCENT, font=(FM, 10, "bold")).pack(side="left", padx=8)
        hb = tk.Label(tb, text=ICO_HELP, bg=BG_PANEL, fg=YELLOW, font=(FE, 12), cursor="hand2"); hb.pack(side="right", padx=6)
        hb.bind("<Button-1>", lambda e: HelpWindow(self.root, self.icons))
        lb = tk.Label(tb, text=ICO_PLUS, bg=BG_PANEL, fg=BLUE, font=(FE, 12), cursor="hand2"); lb.pack(side="right", padx=2)
        lb.bind("<Button-1>", lambda e: LoadoutEditorDialog(self.root, self.lookup, self.loadout_mgr, self.icons))
        self.raid_label = tk.Label(tb, text="", bg=BG_PANEL, fg=YELLOW, font=(FE, 8)); self.raid_label.pack(side="right", padx=4)
        tb.bind("<Button-1>", self._sd2); tb.bind("<B1-Motion>", self._dd2)
        tk.Frame(root, bg=BORDER, height=1).pack(fill="x")
        c = tk.Frame(root, bg=BG); c.pack(fill="both", expand=True, padx=12, pady=8)

        tr = tk.Frame(c, bg=BG); tr.pack(fill="x", pady=(0, 4))
        icon_label(tr, im, "session", " SESSION", size=14, bg=BG, fg=GREY, font=(FM, 8)).pack(side="left")
        self.time_label = tk.Label(tr, text="00:00:00", bg=BG, fg=WHITE, font=(FM, 12)); self.time_label.pack(side="right")
        tk.Frame(c, bg=BORDER, height=1).pack(fill="x", pady=4)

        pr = tk.Frame(c, bg=BG); pr.pack(fill="x", pady=2)
        ci = im.get("coins", 28)
        if ci: cl = tk.Label(pr, image=ci, bg=BG); cl._ico = ci; cl.pack(side="left")
        pf = tk.Frame(pr, bg=BG); pf.pack(side="left", padx=8)
        tk.Label(pf, text="NET PROFIT", bg=BG, fg=GREY, font=(FM, 8)).pack(anchor="w")
        self.profit_label = tk.Label(pf, text="0", bg=BG, fg=ACCENT, font=(FM, 20, "bold")); self.profit_label.pack(anchor="w")
        pphr = tk.Frame(c, bg=BG); pphr.pack(fill="x")
        icon_label(pphr, im, "pph", "  PROFIT/HR", size=12, bg=BG, fg=GREY, font=(FM, 8)).pack(side="left")
        self.pph_label = tk.Label(pphr, text="0", bg=BG, fg=WHITE, font=(FM, 10)); self.pph_label.pack(side="right")
        tk.Frame(c, bg=BORDER, height=1).pack(fill="x", pady=6)

        glr = tk.Frame(c, bg=BG); glr.pack(fill="x", pady=2)
        gl = tk.Frame(glr, bg=BG); gl.pack(side="left", expand=True, fill="x")
        icon_label(gl, im, "gained", f" {ICO_UP} GAINED", size=12, bg=BG, fg=GREY, font=(FM, 8)).pack(anchor="w")
        self.gained_label = tk.Label(gl, text="0", bg=BG, fg=ACCENT, font=(FM, 14, "bold")); self.gained_label.pack(anchor="w")
        gr = tk.Frame(glr, bg=BG); gr.pack(side="right", expand=True, fill="x")
        tk.Label(gr, text=f"LOST {ICO_DOWN}", bg=BG, fg=GREY, font=(FM, 8)).pack(anchor="e")
        self.lost_label = tk.Label(gr, text="0", bg=BG, fg=RED, font=(FM, 14, "bold")); self.lost_label.pack(anchor="e")
        tk.Frame(c, bg=BORDER, height=1).pack(fill="x", pady=6)

        kdr = tk.Frame(c, bg=BG); kdr.pack(fill="x", pady=2)
        for ik, lbl, attr, fb in [("kills", "KILLS", "kills_val", ICO_SWORD), (None, "DEATHS", "deaths_val", ICO_SKULL), ("kd", "K/D", "kd_val", ICO_TARGET)]:
            col = tk.Frame(kdr, bg=BG); col.pack(side="left", expand=True, fill="x")
            if ik: icon_label(col, im, ik, f" {lbl}", size=14, bg=BG, fg=GREY, font=(FM, 8)).pack()
            else: tk.Label(col, text=f"{fb} {lbl}", bg=BG, fg=GREY, font=(FE, 8)).pack()
            l = tk.Label(col, text="0", bg=BG, fg=WHITE, font=(FM, 13, "bold")); l.pack(); setattr(self, attr, l)
        tk.Frame(c, bg=BORDER, height=1).pack(fill="x", pady=6)

        rr = tk.Frame(c, bg=BG); rr.pack(fill="x", pady=2)
        for ik, lbl, attr in [("raids", "RAIDS", "raids_val"), ("avg_raid", "AVG/RAID", "avg_raid_val")]:
            col = tk.Frame(rr, bg=BG); col.pack(side="left", expand=True, fill="x")
            icon_label(col, im, ik, f" {lbl}", size=14, bg=BG, fg=GREY, font=(FM, 8)).pack()
            l = tk.Label(col, text="0", bg=BG, fg=WHITE, font=(FM, 12, "bold")); l.pack(); setattr(self, attr, l)
        tk.Frame(c, bg=BORDER, height=1).pack(fill="x", pady=6)

        self.loadout_label = tk.Label(c, text="", bg=BG, fg=BLUE, font=(FE, 8)); self.loadout_label.pack(anchor="w")
        tk.Label(c, text="RECENT", bg=BG, fg=GREY, font=(FM, 8)).pack(anchor="w")
        self.feed_frame = tk.Frame(c, bg=BG); self.feed_frame.pack(fill="both", expand=True)
        bot = tk.Frame(root, bg=BG_PANEL, height=24); bot.pack(fill="x", side="bottom"); bot.pack_propagate(False)
        tk.Label(bot, text=f"{ICO_HELP} help  {ICO_PLUS} loadouts  drag to move", bg=BG_PANEL, fg=GREY, font=(FE, 7)).pack(side="left", padx=8)

    def _sd2(self, e): self._drag_data["x"] = e.x; self._drag_data["y"] = e.y
    def _dd2(self, e): self.root.geometry(f"+{self.root.winfo_x()+e.x-self._drag_data['x']}+{self.root.winfo_y()+e.y-self._drag_data['y']}")

    def _register_hotkeys(self):
        keyboard.add_hotkey("ctrl+k", self._ok); keyboard.add_hotkey("ctrl+d", self._od)
        keyboard.add_hotkey("ctrl+l", self._ol); keyboard.add_hotkey("ctrl+shift+l", self._ols)
        keyboard.add_hotkey("ctrl+r", self._ors); keyboard.add_hotkey("ctrl+e", self._ore)
        keyboard.add_hotkey("ctrl+h", self._tv); keyboard.add_hotkey("ctrl+shift+s", self._ss)
        keyboard.add_hotkey("ctrl+p", self._rp); keyboard.add_hotkey("ctrl+q", lambda: self.root.after(0, self._quit))

    def _ok(self): self.session.add_kill(); self._add_feed(f"{ICO_SWORD} Kill logged", ACCENT)
    def _od(self):
        self.session.add_death(); lv = self.session.current_loadout_value
        if lv > 0:
            self.session.add_loss("Loadout (death)", lv)
            self._add_feed(f"{ICO_SKULL} Death + loadout lost ({lv:,})", RED)
            self.session.end_raid(extracted=False)
        else: self._add_feed(f"{ICO_SKULL} Death logged", RED)

    def _ol(self): self.root.after(0, self._ld, "Add Loot Gained", False)
    def _ols(self): self.root.after(0, self._ld, "Add Loot Lost", True)
    def _ld(self, title, is_loss):
        d = ItemEntryDialog(self.root, self.lookup, self.icons, title)
        self.root.wait_window(d)
        if d.result:
            n, v = d.result
            if is_loss: self.session.add_loss(n, v); self._add_feed(f"{ICO_DOWN} - {n} ({v:,})", RED)
            else: self.session.add_loot(n, v); self._add_feed(f"{ICO_UP} + {n} ({v:,})", ACCENT)

    def _ors(self): self.root.after(0, self._rsd)
    def _rsd(self):
        d = RaidStartDialog(self.root, self.loadout_mgr, self.icons); self.root.wait_window(d)
        self.session.start_raid(loadout_value=d.selected_value)
        self._add_feed(f"{ICO_RAID} Raid #{self.session.raid_count} ({d.selected_name or 'no loadout'})", YELLOW)

    def _ore(self):
        if self.session.current_raid:
            n = self.session.current_raid["number"]; self.session.end_raid(extracted=True)
            self._add_feed(f"{ICO_CHECK} Raid #{n} extracted!", ACCENT)

    def _tv(self):
        if self.visible: self._hide_overlay()
        else: self._show_overlay()

    def _ss(self): p = self.session.save_to_file(); self._add_feed(f"{ICO_MONEY} Saved: {p.name}", GREY_LIGHT)
    def _rp(self): self._add_feed(f"{ICO_CHART} Refreshing...", YELLOW); self.fetcher.fetch(callback=self._on_prices_fetched)

    def _quit(self):
        self.session.save_to_file()
        keyboard.unhook_all()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass
        # Force exit in case non-daemon tray thread is stuck
        os._exit(0)

    def _add_feed(self, text, colour):
        ts = datetime.now().strftime("%H:%M:%S")
        self.feed_lines.append((ts, text, colour))
        if len(self.feed_lines) > 5: self.feed_lines = self.feed_lines[-5:]

    def _render_feed(self):
        for w in self.feed_frame.winfo_children(): w.destroy()
        for ts, text, colour in reversed(self.feed_lines):
            r = tk.Frame(self.feed_frame, bg=BG); r.pack(fill="x", pady=1)
            tk.Label(r, text=ts, bg=BG, fg=GREY, font=(FM, 7)).pack(side="left")
            tk.Label(r, text=text, bg=BG, fg=colour, font=(FE, 8)).pack(side="left", padx=6)

    def _fmt(self, v):
        if v >= 1_000_000: return f"{v/1_000_000:.1f}M"
        elif v >= 1_000: return f"{v/1_000:.1f}K"
        return f"{v:,}"

    def _update_loop(self):
        s = self.session
        self.time_label.config(text=s.elapsed)
        net = s.net_profit
        self.profit_label.config(text=self._fmt(net) if net >= 0 else f"-{self._fmt(abs(net))}", fg=ACCENT if net >= 0 else RED)
        pph = s.profit_per_hour
        self.pph_label.config(text=f"{'+' if pph>=0 else ''}{self._fmt(pph)}", fg=ACCENT if pph>=0 else RED)
        self.gained_label.config(text=self._fmt(s.total_gained)); self.lost_label.config(text=self._fmt(s.total_lost))
        self.kills_val.config(text=str(s.kills)); self.deaths_val.config(text=str(s.deaths)); self.kd_val.config(text=s.kd_ratio)
        self.raids_val.config(text=str(s.raid_count))
        if s.raid_count > 0 and s.raids:
            avg = sum(r["gained"]-r["lost"] for r in s.raids)/len(s.raids)
            self.avg_raid_val.config(text=self._fmt(int(avg)), fg=ACCENT if avg>=0 else RED)
        if s.current_raid:
            self.raid_label.config(text=f"{ICO_RAID} RAID #{s.current_raid['number']} ●")
            self.loadout_label.config(text=f"{ICO_SHIELD} At risk: {s.current_loadout_value:,}" if s.current_loadout_value>0 else "No loadout set")
        else: self.raid_label.config(text=""); self.loadout_label.config(text="")
        self._render_feed()
        self.root.after(UPDATE_INTERVAL_MS, self._update_loop)

    def run(self):
        self._add_feed(f"{ICO_FIRE} Tracker started — press {ICO_HELP} for help", ACCENT)
        self.root.mainloop()


if __name__ == "__main__":
    # Set app ID early so Windows taskbar uses our icon from the exe
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ArcTracker.ArcTracker.1")
    except Exception:
        pass
    app = OverlayApp()
    app.run()