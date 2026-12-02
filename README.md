# TFT Translator

A Windows overlay that translates the Chinese / Japanese versions of **Teamfight Tactics (TFT)** in real time, using Google Gemini's vision model.

Press a key while playing, and the translation is drawn **directly on top of the game**, right where the original text is.

![Augment selection translated](docs/image.png)

![Shop and traits translated](docs/image1.png)

📖 **Hướng dẫn sử dụng chi tiết bằng tiếng Việt:** [HUONG_DAN_SU_DUNG.md](HUONG_DAN_SU_DUNG.md)

## Features

- **Two translation modes**
  - `F7` – translate only the open tooltip or the choice cards (e.g. 3 augments). Fast.
  - `F8` – translate the whole screen (shop, traits, menus, buttons).
- **In-place overlay** – translated names and descriptions are drawn over the original text, the overlay is click-through so the game stays playable.
- **Game glossary** – terms that only make sense inside the game are defined in `glossary.json` and the AI is forced to use them. Edits apply instantly, no restart needed.
- **Vietnamese or English** output, using the official names from the global version of TFT.
- **Automatic model fallback** – if a Gemini model is overloaded (HTTP 503) or times out, the next model in the list is used.
- **Never gets stuck** – per-request timeouts, a global time limit, and cancel by clicking or pressing a key again. Late answers from cancelled requests are ignored.
- **Official names from game data** – the AI reads the original text, then the name is looked up in the official TFT data (all languages) instead of letting the AI invent it. See [Evaluation](#evaluation).
- **Auto-hide** – the overlay disappears when you click, or after a few seconds, so old translations never stay on screen.
- **Settings window with key rebinding** – press a key to bind it; duplicate keys are rejected and keys used by TFT trigger a warning.

## How it works

1. A global hotkey (`keyboard`) triggers a screenshot of the main monitor (`mss`).
2. The screenshot and a prompt (rules + glossary) are sent to **Gemini**, which returns structured JSON (enforced with a response schema): the original text, the translation **and the position** of each text (`box_2d`, normalized 0–1000).
3. The original text is looked up in `game_names.json`, a Japanese → English / Vietnamese table built from the official game data ([CommunityDragon](https://communitydragon.org)). When found, the official names replace the AI's guess.
4. A transparent, always-on-top, click-through window (`tkinter` + Win32 API) draws each translation at its position, shrinking the font to fit.
5. The AI call runs in a background thread; the UI thread communicates with it through a queue.

## Requirements

- Windows 10/11
- Python 3.12
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)
- The game must run in **Borderless** or **Windowed** mode (exclusive fullscreen blocks overlays)

## Setup

1. Double-click `setup.bat` (creates a virtual environment and installs the libraries).
2. Create a file named `.env` in the project folder:
   ```
   GEMINI_API_KEY=your_api_key_here
   ```
3. Double-click `run.bat`.

## Usage

| Key / action | What it does |
|---|---|
| `F7` | Translate the open tooltip or choice cards |
| `F8` | Translate the whole screen |
| `F9` | Open the settings window |
| Mouse click | Hide the overlay (or cancel a running translation) |
| `F10` | Quit |

Press `F9` to open the **settings window**: rebind every key (with a warning when a key is already used by TFT), change the language, auto-hide time and where descriptions are shown. Settings are saved to `settings.json` and applied immediately, no restart needed.

Developer settings (models, timeouts) are at the top of `overlay_app.py`.

## Evaluation

`evaluate.py` measures how well the app translates augment names, using screenshots with known answers (`eval/cases.json`) and the official names as ground truth.

| Version | Test set | Name accuracy |
|---|---|---|
| AI writes the English names itself | 2 screenshots, 5 names | 60% (3/5) |
| AI reads the text, names come from official game data | 2 screenshots, 5 names | **100% (5/5)** |
| Same, with a new screenshot added | 3 screenshots, 7 names | **100% (7/7)** |

Average latency per screenshot is about 3–8 seconds, depending mostly on how busy the Gemini API is.

The evaluation showed that the AI read the Japanese text correctly but **invented plausible but wrong English names** (e.g. "Crafty" instead of the official "Crafted Crafting", "Gambler" instead of "High Roller"). Grounding the names in official game data fixed this.

Notes:
- The test set is still small and is being extended with screenshots from real games.
- Names that are not in the official game data (special game modes) are left out of the expected answers instead of being guessed.

To run it:
```
python build_game_data.py   # download official names, creates game_names.json
python evaluate.py          # writes eval/results.md
```

## Glossary

Add game-specific terms to `glossary.json`:

```json
{
  "羁绊": {"vi": "Tộc/Hệ", "en": "Trait"}
}
```

## Limitations

- The overlay is a snapshot: if the screen changes, press the key again.
- Text positions come from the AI, so labels can be a few pixels off.
- Free Gemini API keys have rate limits.

## Project files

- `overlay_app.py` – the main app (overlay version)
- `settings.py` – default settings, loading/saving `settings.json`, key name conversion
- `settings_window.py` – the settings window (key rebinding and options)
- `translator.py` – prompt, Gemini call with model fallback, official name lookup
- `build_game_data.py` – builds `game_names.json` from the official game data
- `evaluate.py` – evaluation script (accuracy and latency)
- `app.py` – earlier version that prints translations in the terminal
- `translate_image.py` – first prototype that translates a saved screenshot
