import json

import keyboard
import mss
import mss.tools
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Settings
LANGUAGE = "vi"  # "vi" for Vietnamese, "en" for English
MODEL = "gemini-3.6-flash"
TRANSLATE_KEY = "f8"
QUIT_KEY = "f10"
GLOSSARY_PATH = "glossary.json"

LANGUAGE_NAMES = {"vi": "Vietnamese", "en": "English"}

load_dotenv()
client = genai.Client()

# True while a translation is running, so pressing F8 twice does not start two at once
is_busy = False


# Load the game glossary from glossary.json
def load_glossary():
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# Turn the glossary into lines like "- 羁绊 -> Tộc/Hệ" for the chosen language
def glossary_to_text(glossary, language):
    lines = []
    for original, translations in glossary.items():
        lines.append(f"- {original} -> {translations[language]}")
    return "\n".join(lines)


# Build the instructions for the AI, based on the chosen language and the glossary
def build_prompt(language, glossary):
    target = LANGUAGE_NAMES[language]
    return f"""
This is a screenshot from a Chinese or Japanese version of Teamfight Tactics (TFT).
Find every piece of Chinese or Japanese text on the screen and translate it:
game content (augments, items, champions, traits) and interface text
(menus, buttons, tabs, missions, rewards, notifications).

Return a JSON list. Each element must have exactly these keys:
- "type": one of "augment", "item", "champion", "trait", "interface", "other"
- "original": the name exactly as written in the image (Chinese or Japanese)
- "english_name": the official name used in the global (English) version of TFT
- "translated_name": the name in {target}
- "description": the full description translated into {target}, or "" if there is none

Game glossary (these terms have a special meaning in the game).
Whenever one of these terms appears, you MUST translate it exactly as listed:
{glossary_to_text(glossary, language)}

Rules:
- Use the official global TFT names whenever they exist, do not invent new names.
- Keep numbers and stats exactly as shown in the image.
- For interface text, translate the meaning naturally (e.g. a button that starts a match).
- Ignore player names, chat messages and pure numbers or timers.
"""


# Take a screenshot of the main monitor and return it as PNG bytes
def capture_screen():
    with mss.mss() as screen:
        shot = screen.grab(screen.monitors[1])
        return mss.tools.to_png(shot.rgb, shot.size)


# Send the screenshot to Gemini and return the list of translations
def translate_image(image_bytes, language):
    glossary = load_glossary()  # reloaded every time, so glossary edits apply right away
    image_part = types.Part.from_bytes(data=image_bytes, mime_type="image/png")

    response = client.models.generate_content(
        model=MODEL,
        contents=[image_part, build_prompt(language, glossary)],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0,
        ),
    )
    return json.loads(response.text)


# Print the translations in a readable format
def print_translations(translations):
    if len(translations) == 0:
        print("No game text found on the screen.")
        return

    for entry in translations:
        print(f"[{entry['type']}] {entry['translated_name']} ({entry['english_name']})")
        print(f"   Original: {entry['original']}")
        if entry["description"]:
            print(f"   {entry['description']}")
        print()


# Runs every time the translate key is pressed
def on_translate_key():
    global is_busy
    if is_busy:
        print("Still translating, please wait...")
        return

    is_busy = True
    try:
        print("=" * 50)
        print("Capturing screen and translating...")
        image_bytes = capture_screen()
        translations = translate_image(image_bytes, LANGUAGE)
        print_translations(translations)
    except Exception as error:
        print(f"Something went wrong: {error}")
    finally:
        is_busy = False


keyboard.add_hotkey(TRANSLATE_KEY, on_translate_key)
print(f"TFT Translator is running. Press {TRANSLATE_KEY.upper()} to translate the screen.")
print(f"Press {QUIT_KEY.upper()} to quit.")
keyboard.wait(QUIT_KEY)
print("Bye!")
