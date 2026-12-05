import io
import json
import os
import time
import unicodedata
from typing import Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

# Everything about talking to the AI lives here, so both the overlay app
# and the evaluation script can use it.

# Models to try in order: if one is overloaded (error 503) or times out, the next one is used.
# Can be changed without touching the code, with a line like this in .env:
#   GEMINI_MODELS=gemini-4-neon,gemini-3.5-flash-lite
DEFAULT_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"]
REQUEST_TIMEOUT_SECONDS = 15  # give up on one model after this long
# How much each model "thinks" before answering. More thinking = slower. Flash-Lite already
# defaults to the fastest level; bigger models default to "medium", too slow for an overlay.
# Models not listed keep their default.
THINKING_LEVELS = {"gemini-3.6-flash": "low", "gemini-4-neon": "low"}

# When every model is busy at the same time, wait this many seconds and try them all again.
# Overloads usually last only a few seconds.
RETRY_WAITS = [2, 4]
GLOSSARY_PATH = "glossary.json"
GAME_NAMES_PATH = "game_names.json"  # official names, built by build_game_data.py
# Screenshots are shrunk to this width before sending: smaller images upload and process
# faster. Set to None to send the original screenshot.
MAX_IMAGE_WIDTH = 1280
JPEG_QUALITY = 85

LANGUAGE_NAMES = {"vi": "Vietnamese", "en": "English"}


# The exact shape every translation must have. Gemini is forced to follow it
# (structured output), so keys are never missing and boxes are always lists of numbers.
class Translation(BaseModel):
    type: str
    original: str
    english_name: str
    translated_name: str
    description: str
    box_2d: list[int]
    description_box_2d: Optional[list[int]] = None
    panel_box_2d: Optional[list[int]] = None  # the whole card or tooltip (used for the history picture)

load_dotenv()


# Read a comma-separated list of model names; an empty text means "use the default list"
def parse_models(text):
    models = [name.strip() for name in (text or "").split(",") if name.strip()]
    return models or DEFAULT_MODELS


MODELS = parse_models(os.getenv("GEMINI_MODELS"))


# Create the Gemini client with a time limit, and without the library's own long retries
# (we already switch to another model ourselves when one is busy)
def create_client():
    timeout_ms = REQUEST_TIMEOUT_SECONDS * 1000
    try:
        options = types.HttpOptions(timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1))
    except (AttributeError, TypeError, ValueError):
        options = types.HttpOptions(timeout=timeout_ms)  # older library versions
    return genai.Client(http_options=options)


client = create_client()


# ---------- Glossary and prompt ----------

# Load the game glossary from glossary.json
def load_glossary():
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# Turn the glossary into lines like "- 羁绊 -> Tộc/Hệ" for the chosen language
def glossary_to_text(glossary, language):
    lines = []
    for original, translations in glossary.items():
        if language in translations:  # skip terms that have no translation for this language
            lines.append(f"- {original} -> {translations[language]}")
    return "\n".join(lines)


# What the AI should translate:
# - "auto" (the F7 key): the open tooltip / choice cards if there are any, otherwise everything
# - "tooltip": only the open tooltip / choice cards
# - "screen": everything on the screen
def build_task(mode):
    if mode == "auto":
        return """
First decide what the player is looking at:
- If one or more tooltips or info panels are open (they usually appear near the mouse cursor),
  translate EVERY open tooltip and ignore the rest of the screen. Several tooltips can be
  open at once and overlap, for example a trait panel with a champion tooltip on top of it:
  then create one entry for each of them.
- If a selection screen with several choice cards is visible (for example 3 augments to
  choose from), translate EVERY card, one element per card, and ignore the rest of the screen.
- Otherwise, find every piece of Chinese or Japanese text on the screen and translate it:
  game content (items, champions, traits) and interface text
  (menus, buttons, tabs, missions, rewards, notifications).
"""
    if mode == "tooltip":
        return """
Translate ONLY what the player is currently reading:
- every open tooltip or info panel (they usually appear near the mouse cursor; several can
  be open at once and overlap, e.g. a trait panel with a champion tooltip on top), or
- a selection screen with several choice cards (for example 3 augments to choose from):
  in that case translate EVERY card, one element per card.
Ignore everything else on the screen (shop, board, menus, buttons).
Return an empty list if there is no tooltip and no selection screen.
"""
    return """
Find every piece of Chinese or Japanese text on the screen and translate it:
game content (augments, items, champions, traits) and interface text
(menus, buttons, tabs, missions, rewards, notifications).
"""


# Build the instructions for the AI, based on the mode, the language and the glossary
def build_prompt(mode, language, glossary):
    target = LANGUAGE_NAMES[language]
    return f"""
This is a screenshot from a Chinese or Japanese version of Teamfight Tactics (TFT).
{build_task(mode)}
Return a JSON list. Each element must have exactly these keys:
- "type": one of "augment", "item", "champion", "trait", "interface", "other"
- "original": the name exactly as written in the image (Chinese or Japanese)
- "english_name": the official name used in the global (English) version of TFT
- "translated_name": the name in {target}
- "description": the full description translated into {target}, or "" if there is none
- "box_2d": the position of the original name in the image as [ymin, xmin, ymax, xmax],
  with values normalized from 0 to 1000
- "description_box_2d": the position of the original description text in the same format,
  or null if there is no description
- "panel_box_2d": the position of the whole card, tooltip or panel this entry belongs to,
  including its frame, icon and all of its text, in the same format, or null for loose
  interface text

Game glossary (these terms have a special meaning in the game).
Whenever one of these terms appears, you MUST translate it exactly as listed:
{glossary_to_text(glossary, language)}

Rules:
- Use the official global TFT names whenever they exist, do not invent new names.
- Keep numbers and stats exactly as shown in the image.
- For interface text, translate the meaning naturally (e.g. a button that starts a match).
- Ignore player names, chat messages and pure numbers or timers.
- Keep "translated_name" short, it is drawn on top of the original text.
- "description" must ONLY translate description text that is actually visible in this
  screenshot. Never write a description from your own knowledge of the game.
  If no description text is visible for an entry, use "".
- When a tooltip, info panel or choice card is visible, create ONE entry for its title
  (with the box_2d of the title) and put the translation of its whole body in "description".
  Do not create separate entries for words inside the body.
- Make each box_2d cover the whole original text, so the translation can hide it completely.
- "description" must be written entirely in {target}. Never copy Chinese or Japanese text
  into it.
- A champion tooltip can show the champion's traits, its role, and for a locked champion an
  unlock condition with a progress counter (for example "1/1"). Translate all of it into
  "description", one part per line, e.g. "Traits: ...", "Role: ...", "Unlock (in combat): ... (1/1)".
- Only use names that are actually written in the image. Never guess a name that is not there.
"""


# ---------- Official game names ----------

# Make two spellings of the same Japanese name comparable:
# same character widths (NFKC), no spaces, no brackets around the name
def normalize_original(text):
    text = unicodedata.normalize("NFKC", text or "")
    return "".join(char for char in text if not char.isspace() and char not in "「」『』[]()")


_game_names = None  # loaded once, the first time it is needed


def load_game_names():
    global _game_names
    if _game_names is None:
        _game_names = {}
        if os.path.exists(GAME_NAMES_PATH):
            with open(GAME_NAMES_PATH, "r", encoding="utf-8") as file:
                for japanese, names in json.load(file).items():
                    _game_names[normalize_original(japanese)] = names
        else:
            print(f"{GAME_NAMES_PATH} not found, run build_game_data.py to use official names.")
    return _game_names


# Forget the loaded names, so the next translation reads the new game_names.json
def reload_game_names():
    global _game_names
    _game_names = None


# The AI reads the original text well, but often invents the English name.
# So when the original text is in the official game data, use the official names instead.
# Names that are not in the game data yet (e.g. a brand new set) can be added to the glossary.
def apply_official_names(translations, language, glossary=None):
    game_names = load_game_names()
    glossary_names = {normalize_original(original): terms for original, terms in (glossary or {}).items()}
    for entry in translations:
        key = normalize_original(entry.get("original"))
        names = game_names.get(key)
        if names and names["en"]:
            entry["english_name"] = names["en"][0]
            official = names.get(language) or names["en"]
            entry["translated_name"] = official[0] if official else entry["english_name"]
            entry["name_source"] = "game_data"
        elif key in glossary_names:
            terms = glossary_names[key]
            if "en" in terms:
                entry["english_name"] = terms["en"]
            if language in terms:
                entry["translated_name"] = terms[language]
            entry["name_source"] = "glossary"
        else:
            entry["name_source"] = "ai"
    return translations


# True if the text still contains Japanese or Chinese characters (kana or kanji),
# which means the AI copied the original instead of translating it
def has_untranslated_text(text):
    return any("\u3040" <= char <= "\u30ff" or "\u4e00" <= char <= "\u9fff" for char in text or "")


# PNG files start with these bytes, JPEG files with \xff\xd8
def guess_mime_type(image_bytes):
    if image_bytes.startswith(b"\xff\xd8"):
        return "image/jpeg"
    return "image/png"


# Make the screenshot smaller (width MAX_IMAGE_WIDTH, JPEG) so it is faster to send and read.
# Positions (box_2d) are relative (0-1000), so they still match the full-size screen.
# Returns (image bytes, mime type).
# Accepts the image as file bytes (PNG/JPEG, e.g. from the evaluation) or as a PIL image
# (a screenshot from the app); returns (JPEG bytes, mime type)
def shrink_image(image):
    if isinstance(image, (bytes, bytearray)):
        if MAX_IMAGE_WIDTH is None:
            return image, guess_mime_type(image)
        image = Image.open(io.BytesIO(image))
    image = image.convert("RGB")
    if MAX_IMAGE_WIDTH is not None and image.width > MAX_IMAGE_WIDTH:
        new_height = round(image.height * MAX_IMAGE_WIDTH / image.width)
        image = image.resize((MAX_IMAGE_WIDTH, new_height), Image.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=JPEG_QUALITY)
    return output.getvalue(), "image/jpeg"


# Errors that may go away by themselves: the server is busy (503) or too slow.
# Other errors (wrong API key, bad request...) will not get better by waiting.
def is_temporary_error(error):
    text = f"{type(error).__name__} {error}"
    return any(word in text for word in ("ServerError", "Timeout", "503", "UNAVAILABLE"))


# Raised when the app no longer wants the answer (the user cancelled or the app gave up),
# so no more requests are sent to Google for it
class TranslationCancelled(Exception):
    pass


def stop_if_cancelled(should_stop):
    if should_stop and should_stop():
        raise TranslationCancelled()


# Ask Gemini, trying the next model when one fails. When every model is busy, wait and try
# them all again (see RETRY_WAITS). on_retry(seconds) is called before each wait, so the
# app can tell the user. should_stop() is checked before every request: when it returns
# True, TranslationCancelled is raised. The answer is forced into the given shape (schema).
# Returns (parsed answer, model name).
def generate(contents, schema, on_retry=None, should_stop=None):
    for wait in RETRY_WAITS + [None]:  # None: last round, no more waiting
        stop_if_cancelled(should_stop)
        try:
            return try_every_model(contents, schema, should_stop)
        except TranslationCancelled:
            raise
        except Exception as error:
            if wait is None or not is_temporary_error(error):
                raise
            stop_if_cancelled(should_stop)
            print(f"Every model is busy, trying again in {wait}s...")
            if on_retry:
                on_retry(wait)
            time.sleep(wait)


# The request settings for one model (JSON in the given shape, and its thinking level)
def build_config(model, schema):
    config = {"response_mime_type": "application/json", "response_schema": schema, "temperature": 0}
    level = THINKING_LEVELS.get(model)
    if level:
        try:
            config["thinking_config"] = types.ThinkingConfig(thinking_level=level)
        except Exception:  # an older library without thinking levels: keep the model's default
            pass
    return types.GenerateContentConfig(**config)


# One round: each model in turn, until one answers
def try_every_model(contents, schema, should_stop=None):
    last_error = None
    for model in MODELS:
        stop_if_cancelled(should_stop)
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=build_config(model, schema),
            )
            return json.loads(response.text), model
        except Exception as error:  # busy (503), timeout, network problem...
            print(f"{model} failed ({type(error).__name__}), trying the next model...")
            last_error = error

    # Every model failed, so report the last error
    raise last_error


# ---------- Checking the AI's answer ----------

def build_repair_prompt(texts, language, glossary):
    target = LANGUAGE_NAMES[language]
    return f"""
These texts come from tooltips in a Chinese or Japanese version of Teamfight Tactics (TFT).
Translate each of them into {target}.
Keep numbers, percentages and line breaks exactly as they are, and use the official global
TFT names. Whenever one of these glossary terms appears, translate it exactly as listed:
{glossary_to_text(glossary, language)}

Return a JSON list of exactly {len(texts)} strings: the translations, in the same order.

Texts:
{json.dumps(texts, ensure_ascii=False, indent=1)}
"""


# Even when the prompt forbids it, the AI sometimes copies the Japanese description instead of
# translating it. Code checks every description, and the copied ones are sent again, as text only
# (much faster than another image), to be translated.
def repair_untranslated_descriptions(translations, language, glossary):
    broken = [entry for entry in translations if has_untranslated_text(entry.get("description"))]
    if not broken:
        return translations
    texts = [entry["description"] for entry in broken]
    try:
        fixed, _ = generate([build_repair_prompt(texts, language, glossary)], list[str])
    except Exception as error:
        print(f"Could not re-translate the descriptions ({type(error).__name__}), showing them as they are.")
        return translations
    if len(fixed) != len(broken):
        print("The re-translation has the wrong number of texts, showing the descriptions as they are.")
        return translations
    for entry, text in zip(broken, fixed):
        entry["description"] = text
        entry["description_repaired"] = True
    print(f"Re-translated {len(broken)} description(s) that the AI had copied without translating.")
    return translations


# Send a screenshot (file bytes or a PIL image) to Gemini and return
# (list of translations, name of the model that answered).
# timings: an optional dict that receives how long each step took, in seconds
# ("prepare": shrink the image, "ai": the answer incl. waits, "checks": names + description check)
def translate_image(image, mode, language, on_retry=None, timings=None, should_stop=None):
    timings = timings if timings is not None else {}
    start = time.perf_counter()
    glossary = load_glossary()  # reloaded every time, so glossary edits apply right away
    small_bytes, mime_type = shrink_image(image)
    image_part = types.Part.from_bytes(data=small_bytes, mime_type=mime_type)
    prompt = build_prompt(mode, language, glossary)
    timings["prepare"] = time.perf_counter() - start

    start = time.perf_counter()
    translations, model = generate([image_part, prompt], list[Translation], on_retry, should_stop)
    timings["ai"] = time.perf_counter() - start

    start = time.perf_counter()
    translations = apply_official_names(translations, language, glossary)
    translations = repair_untranslated_descriptions(translations, language, glossary)
    timings["checks"] = time.perf_counter() - start
    return translations, model
