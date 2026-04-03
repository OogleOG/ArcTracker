<p align="center">
  <img src="https://arcraiders.wiki/w/images/7/7b/Icon_Coins.png" alt="Arc Tracker" width="80" />
</p>

<h1 align="center">Arc Tracker</h1>

<p align="center">
  <strong>Session profit tracker for Arc Raiders</strong><br>
  Track your loot, kills, deaths, and profit across raids — all in a lightweight overlay.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.2.0-00e5a0?style=flat-square" alt="Version" />
  <img src="https://img.shields.io/badge/platform-Windows-blue?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/python-3.10%2B-yellow?style=flat-square" alt="Python" />
  <img src="https://img.shields.io/badge/license-MIT-grey?style=flat-square" alt="License" />
</p>

---

<img width="847" height="571" alt="image" src="https://github.com/user-attachments/assets/bb3373a4-1f46-4b08-98fe-cb3ea6143f83" />


## What Is This?

Arc Tracker is a desktop overlay that runs alongside Arc Raiders and tracks your session economics in real time. It answers the question every raider asks: **"Am I actually making money or just bleeding coins?"**

- **Net profit/loss** updated live across your session
- **Profit per hour** so you know if a session is worth continuing
- **Per-raid breakdowns** with average profit per raid
- **Kill/death tracking** with K/D ratio
- **Loadout presets** — save your usual gear, and when you die, the cost is auto-deducted
- **Item prices** pulled automatically from [ardb.app](https://ardb.app) with [MetaForge](https://metaforge.app/arc-raiders) as a fallback
- **System tray icon** with quick access to show/hide, help, and quit
- **First-run welcome guide** that walks new users through everything

This does **not** read game memory, modify files, or interact with the game in any way. It's a standalone overlay with manual hotkey input — no ban risk.

---

## Download

### Option 1: Pre-built exe (recommended)

Download `ArcTracker.exe` from the [Releases](../../releases) page. No Python needed — just run it.

> **Note:** You may need to right-click → **Run as Administrator** for hotkeys to work. Windows Defender might flag it the first time since it's unsigned — click "Run anyway".

### Option 2: Run from source

```bash
git clone https://github.com/YOUR_USERNAME/arc-tracker.git
cd arc-tracker
pip install keyboard requests Pillow pystray
python arc_tracker.py
```

---

## How It Works

| Step | Hotkey | What happens |
|------|--------|-------------|
| **Start a raid** | `Ctrl + R` | Pick your loadout so the tracker knows what's at risk |
| **Log loot** | `Ctrl + L` | Type the item name — price auto-fills from the database |
| **Log a kill** | `Ctrl + K` | Kill counter goes up |
| **You die** | `Ctrl + D` | Death logged, loadout value auto-deducted as a loss |
| **You extract** | `Ctrl + E` | Raid ends, profit locked in |

Your net profit, profit per hour, and all stats update live on the overlay.

---

## All Hotkeys

| Hotkey | Action |
|--------|--------|
| `Ctrl + K` | Log a kill |
| `Ctrl + D` | Log a death (auto-loses your loadout value) |
| `Ctrl + L` | Add loot you picked up |
| `Ctrl + Shift + L` | Manually add a loss |
| `Ctrl + R` | Start a new raid |
| `Ctrl + E` | End raid (you extracted safely) |
| `Ctrl + H` | Show / hide the overlay |
| `Ctrl + Shift + S` | Save session to a JSON file |
| `Ctrl + P` | Force refresh item prices from the API |
| `Ctrl + Q` | Quit (auto-saves your session) |

---

## Loadouts

Loadouts save your usual gear setup with values. When you start a raid (`Ctrl + R`), you pick a loadout. If you die (`Ctrl + D`), that loadout's total value is automatically counted as a loss.

**To create a loadout:**
1. Click the ➕ button on the overlay title bar
2. Give it a name (e.g. "Standard Kit")
3. Add items and their values
4. Save it

Loadouts persist between sessions and are saved to `loadouts.json`.

---

## Item Prices

Prices are fetched automatically from [ardb.app](https://ardb.app) on startup, with [MetaForge](https://metaforge.app/arc-raiders) as a fallback. They're cached locally and refresh every 6 hours.

When you type an item name in the loot popup, it searches the full database and auto-fills the sell value. If a price is wrong or missing, just change it manually — your override is saved permanently for next time.

Press `Ctrl + P` to force a refresh anytime.

---

## Game Icons

The overlay uses official Arc Raiders UI icons fetched from the [Arc Raiders Wiki](https://arcraiders.wiki) at runtime. They're cached locally in your ArcTracker folder after the first download. If the download fails, it falls back to emoji icons seamlessly.

---

## Your Data

Everything is saved locally in your home directory:

```
~/ArcTracker/
├── sessions/           # Saved session JSON files
├── icons/              # Cached game icons from the wiki
├── loadouts.json       # Your loadout presets
├── items_db.json       # Manual price overrides
├── price_cache.json    # Cached API prices
└── config.json         # App preferences
```

---

## Building the exe

If you want to build the exe yourself:

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name "ArcTracker" --icon=arc_tracker.ico arc_tracker.py
```

The exe is output to `dist/ArcTracker.exe`. That single file is all anyone needs.

---

## Requirements (source only)

- Python 3.10+
- `keyboard` — global hotkeys
- `requests` — API price fetching
- `Pillow` — game icon rendering
- `pystray` — system tray icon

```bash
pip install keyboard requests Pillow pystray
```

---

## Complementary Tools

Arc Tracker focuses on **session economics** — how much you're making or losing. It pairs well with:

- [**ARCTracker.io**](https://arctracker.io) — in-game item scanner, quest tracking, interactive maps
- [**MetaForge**](https://metaforge.app/arc-raiders) — item database, loot tier lists, event timers
- [**ardb.app**](https://ardb.app) — item database and quest tracker

These tools tell you *what to pick up*. Arc Tracker tells you *how your session is going*.

---

## Credits

- Item prices from [ardb.app](https://ardb.app) and [MetaForge](https://metaforge.app/arc-raiders)
- Game icons from [Arc Raiders Wiki](https://arcraiders.wiki) (CC-BY-SA)
- All game content and materials are copyright of Embark Studios AB

---

## License

MIT — do whatever you want with it.
