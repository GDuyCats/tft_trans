import json

SETTINGS_PATH = "settings.json"

# Used when settings.json does not exist yet, or when a setting is missing from it
DEFAULT_SETTINGS = {
    "language": "vi",  # "vi" for Vietnamese, "en" for English
    "translate_key": "f7",  # translate the open tooltip / choice cards, or else the whole screen
    "settings_key": "f9",  # bring the control panel to the front
    "quit_key": "f10",
    "auto_hide_seconds": 20,  # the overlay also hides when you click the mouse
    "description_in_place": True,  # False: descriptions always go to the side panel
    "panel_side": "right",  # where the description panel appears: "left" or "right"
}

# Actions that use a key, with the label shown in the settings window
KEY_ACTIONS = {
    "translate_key": "Translate",
    "settings_key": "Show control panel",
    "quit_key": "Quit app",
}

# Keys that TFT already uses: pressing them would also trigger something in the game
GAME_KEYS = {"d": "reroll", "f": "buy XP", "e": "sell champion", "w": "move champion", "space": "camera"}

# Tkinter key names that differ from the keyboard library's names
SPECIAL_KEY_NAMES = {
    "prior": "page up",
    "next": "page down",
    "scroll_lock": "scroll lock",
    "insert": "insert",
    "delete": "delete",
    "home": "home",
    "end": "end",
    "pause": "pause",
}


# Combine the saved settings with the defaults:
# missing settings get their default value, and settings that no longer exist are dropped.
# Older versions had two translate keys (tooltip_key and screen_key); the tooltip key is kept.
def merge_saved_settings(saved):
    saved = dict(saved)
    if "translate_key" not in saved and "tooltip_key" in saved:
        saved["translate_key"] = saved["tooltip_key"]
    settings = dict(DEFAULT_SETTINGS)
    for name in DEFAULT_SETTINGS:
        if name in saved:
            settings[name] = saved[name]
    return settings


# Read settings.json, filling in any missing setting with its default value
def load_settings():
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as file:
            return merge_saved_settings(json.load(file))
    except FileNotFoundError:
        settings = dict(DEFAULT_SETTINGS)
        save_settings(settings)  # first run: create the file with the defaults
        return settings
    except json.JSONDecodeError:
        print("settings.json is broken, using the default settings.")
        return dict(DEFAULT_SETTINGS)


def save_settings(settings):
    with open(SETTINGS_PATH, "w", encoding="utf-8") as file:
        json.dump(settings, file, indent=2)


# Turn a key pressed in the settings window (a tkinter "keysym") into a key name
# the keyboard library understands. Returns None for keys we do not support.
def keysym_to_key(keysym):
    name = keysym.lower()
    if len(name) == 1 and name.isalnum():  # letters a-z and digits 0-9
        return name
    if name.startswith("f") and name[1:].isdigit() and 1 <= int(name[1:]) <= 12:  # F1-F12
        return name
    return SPECIAL_KEY_NAMES.get(name)
