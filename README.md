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
- **Auto-hide** – the overlay disappears when you click, or after a few seconds, so old translations never stay on screen.

## How it works

1. A global hotkey (`keyboard`) triggers a screenshot of the main monitor (`mss`).
2. The screenshot and a prompt (rules + glossary) are sent to **Gemini**, which returns structured JSON: the translation **and the position** of each text (`box_2d`, normalized 0–1000).
3. A transparent, always-on-top, click-through window (`tkinter` + Win32 API) draws each translation at its position, shrinking the font to fit.
4. The AI call runs in a background thread; the UI thread communicates with it through a queue.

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
| Mouse click | Hide the overlay (or cancel a running translation) |
| `F10` | Quit |

Settings (language, models, timeouts, panel position…) are at the top of `overlay_app.py`.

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
- `app.py` – earlier version that prints translations in the terminal
- `translate_image.py` – first prototype that translates a saved screenshot
