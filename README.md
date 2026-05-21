# GD Garnet

**GD Garnet** is a tool that automatically generates Geometry Dash levels from any song. It analyzes audio to detect beats and structure, uses a trained reinforcement learning model to place jumps, and injects the finished level directly into your local game data.

*Made by 4nub & ohiyant — 2026 v1.0*

---

## How It Works

1. **Audio analysis** — `final_v3.py` processes the song to detect onsets (beats/hits), estimate BPM, and segment the track into low/medium/high energy parts.
2. **Level planning** — Gamemode and speed portals are assigned to each segment automatically (or manually overridden by the user).
3. **Jump placement** — A trained `MaskablePPO` reinforcement learning model (`gen/models/model`) steps through the song's onset timeline and decides which jump action to take at each beat.
4. **Hazard placement** — Spikes are placed before and after each jump input to reward well-timed clicks, with geometry validation to avoid placing hazards on the wrong side of the player's path.
5. **Level injection** — The finished level is encoded and written directly into `CCLocalLevels.dat`, Geometry Dash's local save file, so it appears in-game immediately.

---

## Features

- Automatic beat detection and song segmentation via `librosa`
- AI-driven jump placement using Maskable PPO (via `sb3_contrib`)
- Automatic gamemode and speed selection based on song energy
- Spike placement with path-aware validation (no unfair geometry)
- Support for cube, ball, spider, and wave gamemodes
- Optional manual override for gamemode/speed changes
- PyQt6 GUI (`gui_win.py`) for Windows with DPI scaling
- PyInstaller spec (`GDGarnet.spec`) for building a standalone `.exe`

---

## Requirements

- Python 3.10+
- Geometry Dash (Windows or macOS) installed locally
- A Newgrounds song ID for the song you want to use in-game

Install dependencies:

```bash
pip install -r requirements.txt
```

Key dependencies:

| Package | Purpose |
|---|---|
| `librosa` | Audio analysis (onset detection, BPM, segmentation) |
| `sb3_contrib` | MaskablePPO reinforcement learning model |
| `gymnasium` | RL environment base |
| `torch` | Neural network backend |
| `pycryptodome` | Decrypting/encrypting the GD save file (macOS AES) |
| `pygame` | Optional level visualizer |
| `sounddevice` | Audio playback utilities |

---

## Usage

### GUI (Windows)

Run the GUI application:

```bash
python gui_win.py
```

1. Browse for a local music file (MP3, WAV, etc.)
2. Enter the Newgrounds song ID
3. Set the start and end time (to trim the song)
4. Optionally add gamemode/speed change rows at specific timestamps
5. Make sure Geometry Dash is **closed**, then click **Run**

The level will be generated and injected. Open Geometry Dash and find it in your local levels.

### Command Line

```bash
python generate.py
```

Edit the `__main__` block in `generate.py` to set the file path, song ID, duration, and optional manual gamemode/speed changes.

You can also call `generate_level()` directly from your own script:

```python
from generate import generate_level, inject_env

env = generate_level(
    filepath="my_song.mp3",
    song_id=12345,          # Newgrounds ID
    duration=60.0,          # seconds to process (None = full song)
    song_offset=0.0,        # seconds to skip at the start
    gamemode_changes=None,  # auto-detect, or pass [(time, "cube"), ...]
    speed_changes=None,     # auto-detect, or pass [(time, "2x"), ...]
    show_actions=False,     # print model decisions to console
)

inject_env(env, r"C:\Users\<you>\AppData\Local\GeometryDash\CCLocalLevels.dat")
```

### Training the Model

To retrain the RL model from scratch:

```bash
python -m gen.train
```

This runs 50,000 timesteps and saves the result to `gen/models/model`.

---

## Project Structure

```
GD Garnet/
├── gui_win.py            # PyQt6 GUI (Windows)
├── generate.py           # Main generation pipeline
├── train.py              # RL model training script
├── GDGarnet.spec         # PyInstaller build spec
├── requirements.txt
└── gen/
    ├── genenv.py         # Gymnasium environment for level generation
    ├── gdplayer_est.py   # Player physics simulation
    ├── gdlevel.py        # Level data model and encoder
    ├── gdLLEditor.py     # CCLocalLevels.dat reader/writer
    ├── final_v3.py       # Audio processing (onsets, BPM, segmentation)
    ├── random_audio_data.py  # Test data utilities
    ├── vals.py           # GD physics constants and object ID mappings
    ├── vals_csvs/        # CSV tables for gravity, velocity, etc.
    └── models/
        └── model         # Trained MaskablePPO weights
```

---

## Platform Support

| Platform | Level Generation | GUI | Save File Injection |
|---|---|---|---|
| Windows | ✅ | ✅ | ✅ (XOR + gzip) |
| macOS | ✅ | ❌ | ✅ (AES-ECB) |

---

## Notes

- **Close Geometry Dash before generating** — the tool overwrites your `CCLocalLevels.dat` directly, and having the game open can cause data loss.
- The generated level is placed at the top of your local levels list and named `ppw <N>` (auto-incrementing).
- The `TIMING` constant in `generate.py` (default `0.2` seconds) controls how far before/after a jump spikes are placed. Lowering it makes the level harder.
- Wave gamemode sections use slopes instead of spikes.