# TFT Translator

A Windows overlay that translates the Chinese / Japanese versions of **Teamfight Tactics (TFT)** in real time, using Google Gemini's vision model.

Press a key while playing, and the translation is drawn **directly on top of the game**, right where the original text is.

![Augment selection translated](docs/image.png)

![Shop and traits translated](docs/image1.png)

📖 **Hướng dẫn sử dụng chi tiết bằng tiếng Việt:** [HUONG_DAN_SU_DUNG.md](HUONG_DAN_SU_DUNG.md)

## Features

- **One key for everything** – `F7` translates the open tooltip or the choice cards (e.g. 3 augments) when there are any, otherwise the whole screen (shop, traits, menus, buttons). The AI decides which one.
- **In-place overlay** – translated names and descriptions are drawn over the original text, the overlay is click-through so the game stays playable.
- **Game glossary** – terms that only make sense inside the game are defined in `glossary.json` and the AI is forced to use them. Edits apply instantly, no restart needed.
- **Vietnamese or English** output, using the official names from the global version of TFT.
- **Automatic model fallback** – if a Gemini model is overloaded (HTTP 503) or times out, the next model in the list is used. When every model is busy, the app waits a few seconds and tries again (2s, then 4s).
- **Never gets stuck** – per-request timeouts, a global time limit, and cancel by clicking or pressing a key again. Late answers from cancelled requests are ignored.
- **Official names from game data** – the AI reads the original text, then the name is looked up in the official TFT data (all languages) instead of letting the AI invent it. See [Evaluation](#evaluation).
- **Card memory (experimental, off by default)** – after the AI translates one of them, a small fingerprint of its name area is saved (`cache/`). Next time the same name is in the same place, its translation appears instantly, while the AI still checks the screen in the background for anything new (and corrects a wrong match). If the AI then fails (e.g. Google is busy), the remembered translations stay on screen. Champions are never cached, because their tooltips change (star level, unlock progress). Measured in a real game, a different augment in the same slot sometimes scored as similar as the same augment (card positions move between screens), so a wrong translation could show for a few seconds; the feature is therefore off by default until it is rebuilt (template matching or OCR).
- **Auto-hide** – the overlay disappears when you click, or after a few seconds, so old translations never stay on screen.
- **Only in the game** – optional: press *Detect* in Settings and click the game window; the translate keys then work only while that program is in front (read with the Win32 API), so a key like `Q` types normally in other apps.
- **Translation history** – every translation is saved; the **History** tab (or *Translation history* in the tray menu) lists them, newest first, with a picture of the original card or tooltip (cut out of the screenshot with the AI's boxes) and a search box, so nothing has to be translated twice just to read it again.
- **Tray icon** – a TFT icon next to the clock: left click opens the control panel, right click shows *Open control panel / Translation history / User guide / Quit*. Closing the control panel only hides it.
- **Control panel** – one window with a **Settings** tab (rebind keys by pressing them, duplicate keys are rejected and keys used by TFT trigger a warning) and a **Tools** tab that runs the tests, the evaluation and the game data update and shows their output, no extra terminal needed.

## How it works

1. A global hotkey (`keyboard`) triggers a screenshot of the main monitor (`mss`).
2. The screenshot is shrunk to 1280 px wide (JPEG) to upload faster, then the screenshot and a prompt (rules + glossary) are sent to **Gemini**, which returns structured JSON (enforced with a response schema): the original text, the translation **and the position** of each text (`box_2d`, normalized 0–1000).
3. The original text is looked up in `game_names.json`, a Japanese → English / Vietnamese table built from the official game data ([CommunityDragon](https://communitydragon.org)). When found, the official names replace the AI's guess.
4. A transparent, always-on-top, click-through window (`tkinter` + Win32 API) draws each translation at its position, shrinking the font to fit.
5. The AI call runs in a background thread; the UI thread communicates with it through a queue.

## Requirements

- Windows 10/11
- Python 3.12
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)
- The game must run in **Borderless** or **Windowed** mode (exclusive fullscreen blocks overlays)

## Setup

1. Create a file named `.env` in the project folder:
   ```
   GEMINI_API_KEY=your_api_key_here
   ```
   Optional: choose the models to try, in order (default: `gemini-3.5-flash-lite,gemini-3.6-flash,gemini-3.1-flash-lite`):
   ```
   GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.6-flash
   ```
   The evaluation report shows which models were used, so two model lists can be compared.
2. Double-click `run.bat`. The first time, it creates a virtual environment and installs the libraries (it does this again whenever `requirements.txt` changes).

## Usage

| Key / action | What it does |
|---|---|
| `F7` | Translate the open tooltip or choice cards, otherwise the whole screen |
| `F8` | Show the last translation again, instantly, without asking the AI |
| `F9` | Bring the control panel to the front |
| Mouse button (optional) | Translate, or show the last translation again: middle or side buttons, chosen in Settings |
| Mouse click | Hide the overlay (or cancel a running translation) |
| `F10` or *Quit* in the tray icon menu | Quit |
| TFT icon next to the clock | Left click: open the control panel. Right click: menu |

The **control panel** opens with the app and shows a reminder of the keys at the top. Closing it only hides it; the app keeps running in the tray.
- **Settings** tab: rebind every key, change the language, auto-hide time and where descriptions are shown. Saved to `settings.json` and applied immediately.
- **Tools** tab: *Update game data*, *Run tests*, *Run evaluation*. Output appears in the tab. Translation is paused while the evaluation runs (both call Gemini and could hit the rate limit), and new game data is used right away.

Developer settings (models, timeouts, image size) are at the top of `translator.py`.

## Evaluation

`evaluate.py` measures how well the app translates augment names, using screenshots with known answers (`eval/cases.json`) and the official names as ground truth.

| Version | Test set | Name accuracy |
|---|---|---|
| AI writes the English names itself | 2 screenshots, 5 names | 60% (3/5) |
| AI reads the text, names come from official game data | 2 screenshots, 5 names | **100% (5/5)** |
| Same, with a new screenshot added | 3 screenshots, 7 names | **100% (7/7)** |
| New case: two overlapping tooltips (trait panel + locked champion, new set) | new case alone | 0% (0/2): the champion tooltip was skipped and a name was invented |
| Prompt asks for every open tooltip | 4 screenshots, 9 names | 88.9% (8/9): "Frontman" was named "Big Shot" |
| + glossary names applied in code + check for copied descriptions | 4 screenshots, 9 names | **100% (9/9)** |

Average latency per screenshot is about 3–8 seconds (7.7s on the last run), depending mostly on how busy the Gemini API is.

The evaluation showed that the AI read the Japanese text correctly but **invented plausible but wrong English names** (e.g. "Crafty" instead of the official "Crafted Crafting", "Gambler" instead of "High Roller"). Grounding the names in official game data fixed this.

The overlapping-tooltip case showed two more problems: the official data had no names for the brand new set yet (the AI guessed "Big Shot" for "Frontman"), and the light model sometimes copied the Japanese description instead of translating it, even though the prompt forbids it. Both are now handled in code (glossary names, and a check that re-translates copied descriptions) instead of relying on the prompt alone.

Notes:
- The test set is still small and is being extended with screenshots from real games.
- Names that are not in the official game data (special game modes) are left out of the expected answers instead of being guessed.

To run it, open the **Tools** tab of the control panel: *Update game data* (creates `game_names.json`), then *Run evaluation* (writes `eval/results.md`). The report includes accuracy, average and median latency, and how often a backup model had to answer.

## Glossary

Add game-specific terms to `glossary.json`:

```json
{
  "羁绊": {"vi": "Tộc/Hệ", "en": "Trait"}
}
```

Glossary entries are also used as names: when an original text is not in the official game data yet (e.g. the first days of a new set), a glossary entry replaces the name the AI guessed.

## Checking the AI's answer

The prompt forbids copying the original text into the description, but a light model sometimes does it anyway. So the code checks every description: if it still contains Japanese or Chinese characters, only that text is sent again (text only, no image) to be translated. The evaluation reports how many descriptions this check fixed.

## Limitations

- The overlay is a snapshot: if the screen changes, press the key again.
- Text positions come from the AI, so labels can be a few pixels off.
- Free Gemini API keys have rate limits.

## Project files

- `overlay_app.py` – the main app: hotkeys, screenshot, overlay drawing
- `control_panel.py` – the main window with the Settings and Tools tabs
- `settings_tab.py` – the Settings tab (key rebinding and options)
- `tools_tab.py` – the Tools tab (runs tests, evaluation, game data update)
- `crop_cache.py` – remembers translated augments, items and traits by a fingerprint of their name area
- `translation_history.py` / `history_tab.py` – saving the history, and the History tab
- `game_window.py` – which program is in front (to translate only in the game)
- `tray_icon.py` – the tray icon and its menu, and the app icon image
- `settings.py` – default settings, loading/saving `settings.json` (with migration of old settings), key name conversion
- `translator.py` – prompt, Gemini call with model fallback, official name lookup
- `build_game_data.py` – builds `game_names.json` from the official game data
- `evaluate.py` – evaluation script (accuracy and latency)
- `tests/` – unit tests (pytest)
- `app.py` – earlier version that prints translations in the terminal
- `translate_image.py` – first prototype that translates a saved screenshot
