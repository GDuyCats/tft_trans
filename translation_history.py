import json
import os
import time
import uuid

from crop_cache import is_valid_box

# Every translation shown on screen is saved here, so it can be read again later
# in the History tab, without translating again. A small picture of the original
# (the card or tooltip, cut out of the screenshot) is saved with it.

HISTORY_PATH = "cache/history.json"
MAX_ENTRIES = 300  # the oldest entries (and their pictures) are forgotten first
PICTURE_MARGIN = 15  # extra space around the cut-out, on the 0-1000 scale (AI boxes can be a bit off)
PICTURE_MAX_WIDTH = 480
PICTURE_QUALITY = 80  # JPEG quality


# The box around the whole card or tooltip (with its icon) when the AI gave it, and around the
# name and the description in any case, a bit bigger, as [ymin, xmin, ymax, xmax]
def picture_box(translation):
    boxes = [translation.get(key) for key in ("panel_box_2d", "box_2d", "description_box_2d")]
    boxes = [box for box in boxes if is_valid_box(box)]
    if not boxes:
        return None
    return [
        max(0, min(box[0] for box in boxes) - PICTURE_MARGIN),
        max(0, min(box[1] for box in boxes) - PICTURE_MARGIN),
        min(1000, max(box[2] for box in boxes) + PICTURE_MARGIN),
        min(1000, max(box[3] for box in boxes) + PICTURE_MARGIN),
    ]


class TranslationHistory:
    def __init__(self, path=HISTORY_PATH):
        self.path = path
        self.picture_folder = os.path.join(os.path.dirname(path), "history_images")
        self.entries = self.load()  # newest first

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as file:
                return json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def save(self):
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as file:
            json.dump(self.entries, file, ensure_ascii=False, indent=1)

    # Add the entries of a new translation. image: the screenshot (a PIL image), used to cut
    # out a picture of each entry. Something translated again (same name and same description)
    # is moved to the top instead of being saved twice.
    def add(self, translations, image=None):
        now = time.time()
        for translation in translations:
            entry = {
                "time": now,
                "type": translation.get("type", ""),
                "original": translation.get("original", ""),
                "english_name": translation.get("english_name", ""),
                "translated_name": translation.get("translated_name", ""),
                "description": translation.get("description", ""),
                "picture": self.save_picture(image, translation),
            }
            for old in [old for old in self.entries if self.is_same(old, entry)]:
                self.forget(old)
            self.entries.insert(0, entry)
        for old in self.entries[MAX_ENTRIES:]:
            self.forget(old)
        self.save()

    # Cut the card/tooltip out of the screenshot and save it; returns the file name or None
    def save_picture(self, image, translation):
        box = picture_box(translation)
        if image is None or box is None:
            return None
        width, height = image.size
        region = (round(box[1] / 1000 * width), round(box[0] / 1000 * height),
                  round(box[3] / 1000 * width), round(box[2] / 1000 * height))
        picture = image.crop(region).convert("RGB")
        if picture.width > PICTURE_MAX_WIDTH:
            new_height = round(picture.height * PICTURE_MAX_WIDTH / picture.width)
            picture = picture.resize((PICTURE_MAX_WIDTH, new_height))
        os.makedirs(self.picture_folder, exist_ok=True)
        name = f"{uuid.uuid4().hex}.jpg"
        picture.save(os.path.join(self.picture_folder, name), format="JPEG", quality=PICTURE_QUALITY)
        return name

    def picture_path(self, entry):
        if not entry.get("picture"):
            return None
        return os.path.join(self.picture_folder, entry["picture"])

    # Remove an entry and delete its picture file
    def forget(self, entry):
        if entry in self.entries:
            self.entries.remove(entry)
        path = self.picture_path(entry)
        if path and os.path.exists(path):
            os.remove(path)

    @staticmethod
    def is_same(first, second):
        return (first["translated_name"] == second["translated_name"]
                and first["description"] == second["description"])

    # Entries whose name or description contains the search text (case is ignored)
    def search(self, text):
        text = text.strip().lower()
        if not text:
            return list(self.entries)
        return [entry for entry in self.entries
                if text in f"{entry['translated_name']} {entry['english_name']} "
                           f"{entry['original']} {entry['description']}".lower()]

    def clear(self):
        for entry in list(self.entries):
            self.forget(entry)
        self.save()
