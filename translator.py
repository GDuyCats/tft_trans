import io
import json
import os
import unicodedata
from typing import Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

# Everything about talking to the AI lives here, so both the overlay app
# and the evaluation script can use it.

# Models to try in order: if one is overloaded (error 503) or times out, the next one is used
MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"]
REQUEST_TIMEOUT_SECONDS = 15  # give up on one model after this long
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

load_dotenv()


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
- If an open tooltip or info panel is visible (it usually appears near the mouse cursor),
  translate ONLY that tooltip and ignore the rest of the screen.
- If a selection screen with several choice cards is visible (for example 3 augments to
  choose from), translate EVERY card, one element per card, and ignore the rest of the screen.
- Otherwise, find every piece of Chinese or Japanese text on the screen and translate it:
  game content (items, champions, traits) and interface text
  (menus, buttons, tabs, missions, rewards, notifications).
"""
    if mode == "tooltip":
        return """
Translate ONLY what the player is currently reading:
- an open tooltip or info panel (it usually appears near the mouse cursor), or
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
def apply_official_names(translations, language):
    game_names = load_game_names()
    for entry in translations:
        names = game_names.get(normalize_original(entry.get("original")))
        if not names or not names["en"]:
            entry["name_source"] = "ai"
            continue
        entry["english_name"] = names["en"][0]
        official = names.get(language) or names["en"]
        entry["translated_name"] = official[0] if official else entry["english_name"]
        entry["name_source"] = "game_data"
    return translations


# PNG files start with these bytes, JPEG files with \xff\xd8
def guess_mime_type(image_bytes):
    if image_bytes.startswith(b"\xff\xd8"):
        return "image/jpeg"
    return "image/png"


# Make the screenshot smaller (width MAX_IMAGE_WIDTH, JPEG) so it is faster to send and read.
# Positions (box_2d) are relative (0-1000), so they still match the full-size screen.
# Returns (image bytes, mime type).
def shrink_image(image_bytes):
    if MAX_IMAGE_WIDTH is None:
        return image_bytes, guess_mime_type(image_bytes)
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    if image.width > MAX_IMAGE_WIDTH:
        new_height = round(image.height * MAX_IMAGE_WIDTH / image.width)
        image = image.resize((MAX_IMAGE_WIDTH, new_height), Image.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=JPEG_QUALITY)
    return output.getvalue(), "image/jpeg"


# Send a screenshot to Gemini and return (list of translations, name of the model that answered)
def translate_image(image_bytes, mode, language):
    glossary = load_glossary()  # reloaded every time, so glossary edits apply right away
    small_bytes, mime_type = shrink_image(image_bytes)
    image_part = types.Part.from_bytes(data=small_bytes, mime_type=mime_type)
    prompt = build_prompt(mode, language, glossary)

    last_error = None
    for model in MODELS:
        try:
            response = client.models.generate_content(
                model=model,
                contents=[image_part, prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=list[Translation],
                    temperature=0,
                ),
            )
            translations = json.loads(response.text)
            return apply_official_names(translations, language), model
        except Exception as error:  # busy (503), timeout, network problem...
            print(f"{model} failed ({type(error).__name__}), trying the next model...")
            last_error = error

    # Every model failed, so report the last error
    raise last_error
