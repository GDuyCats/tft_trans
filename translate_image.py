import json

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Settings: choose the output language ("vi" for Vietnamese, "en" for English)
LANGUAGE = "vi"
IMAGE_PATH = "screenshot.png"
MODEL = "gemini-3.5-flash-lite"

LANGUAGE_NAMES = {"vi": "Vietnamese", "en": "English"}

load_dotenv()
client = genai.Client()


# Build the instructions for the AI, based on the chosen language
def build_prompt(language):
    target = LANGUAGE_NAMES[language]
    return f"""
This is a screenshot from a Chinese or Japanese version of Teamfight Tactics (TFT).
Find every piece of Chinese or Japanese text about augments, items, champions and traits,
and translate it.

Return a JSON list. Each element must have exactly these keys:
- "type": one of "augment", "item", "champion", "trait", "other"
- "original": the name exactly as written in the image (Chinese or Japanese)
- "english_name": the official name used in the global (English) version of TFT
- "translated_name": the name in {target}
- "description": the full description translated into {target}, or "" if there is none

Rules:
- Use the official global TFT names whenever they exist, do not invent new names.
- Keep numbers and stats exactly as shown in the image.
- Ignore buttons, menus, timers and player names.
"""


# Send the screenshot to Gemini and return the list of translations
def translate_image(image_path, language):
    with open(image_path, "rb") as file:
        image_bytes = file.read()

    image_part = types.Part.from_bytes(data=image_bytes, mime_type="image/png")

    response = client.models.generate_content(
        model=MODEL,
        contents=[image_part, build_prompt(language)],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0,
        ),
    )
    return json.loads(response.text)


# Print the translations in a readable format
def print_translations(translations):
    if len(translations) == 0:
        print("No game text found in this screenshot.")
        return

    for entry in translations:
        print(f"[{entry['type']}] {entry['translated_name']} ({entry['english_name']})")
        print(f"   Original: {entry['original']}")
        if entry["description"]:
            print(f"   {entry['description']}")
        print()


translations = translate_image(IMAGE_PATH, LANGUAGE)
print_translations(translations)
