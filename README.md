# EZDELETE

A Tinder-style media deleter — swipe left to delete, right to keep your images and videos.

Now with a **crystal glass (glassmorphism) theme** and a built-in **step-by-step guide**.

## Features
- Browse images and videos in a folder
- Swipe left (or press `←` / click **Delete**) to send a file to the Recycle Bin
- Swipe right (or press `→` / click **Keep**) to skip it
- Confirm deletions in a batch before they're removed
- Undo anytime with `Ctrl+Z` or the **Undo** button
- Keyboard and mouse support
- Progress tracking
- Frosted translucent window — the desktop faintly shows through, so it feels like real glass
- "How it works" quick guide — four steps, always visible in one window
- **Hold-to-repeat** on Delete / Keep / Undo — press and hold to fly through files without clicking
- Generated theme sounds for hover, delete, keep, undo, confirm, and exit (no audio files needed)
- **Exit** button on both screens (the window is frameless)
- Helpful "nothing to undo" heads-up instead of silently jumping back after a confirm
- HEIC/HEIF support (when `pillow-heif` is installed)

## First time here? No Python, no IDE? Start here.

You don't need any coding experience. An IDE is **not** required.

1. **Install Python** — go to https://www.python.org/downloads/ and download the latest version for Windows.
   - Run the installer. **Check the box "Add Python to PATH"** at the bottom before clicking *Install Now*. This is the step everyone misses.
2. **Get the app** — on this GitHub page click the green **Code** button → **Download ZIP**, then extract it somewhere (e.g. your Desktop). Open the extracted `EZDELETE` folder.
3. **Double-click `EZDELETE.bat`** — that's it. The first launch installs everything it needs automatically (takes a minute), then the app opens.
4. **Click "How it works"** in the app for a 4-step guide, then **Get Started** and pick a folder of photos/videos.

Done. To open it again later, just double-click `EZDELETE.bat` every time.

> **Mac/Linux:** open a terminal in the project folder and run `python run.py` instead.

## Requirements
- Python 3.8+ (only thing you need to install yourself)
- Everything else is installed automatically on first launch

## Manual installation (optional)
```bash
pip install -r requirements.txt
```

## Usage
```bash
python main.py
```

Or open `EZDELETE.bat` / run `python run.py`.

If you have a folder ready, you can also pass it directly:
```bash
python main.py /path/to/media/folder
```

## Controls
| Key | Action |
|-----|--------|
| `←` / swipe left / Delete (holdable) | Delete (stage for confirmation) |
| `→` / swipe right / Keep (holdable) | Skip to next |
| `Ctrl+Z` / Undo (holdable) | Undo last action |
| `Esc` | Quit |

Deleted files are sent to the Recycle Bin (or a `.ezdelete_trash` folder if `send2trash` isn't available) — recoverable until you empty it.
