import json
import os
import threading
import time

# Remembers the name of every augment, item and trait the AI has translated, as a tiny picture
# (a "fingerprint") of the place where the name was on the screen.
# Next time, the same places are checked on the new screenshot: if the picture there is
# the same, the translation is known right away, without asking the AI.

CACHE_PATH = "cache/crop_cache.json"
MAX_ENTRIES = 300  # the least recently used entries are forgotten first
FINGERPRINT_SIZE = (48, 12)  # names are wide and short, so the fingerprint is too
# How different two fingerprints may be and still count as "the same name"
# (average difference per pixel, 0 = identical, 255 = black vs white).
# Kept strict on purpose: a wrong translation is worse than a slow one.
# Measured in a real game: two DIFFERENT augments in the same slot scored 6.5 to 11.7,
# so the first value (6) was too close; the same name scores about 0-3.
MATCH_THRESHOLD = 4
# Only these types are remembered, because their text never changes (a trait panel always
# lists every breakpoint; only the highlighted line changes). Champion tooltips do change
# (star level, unlock progress such as 0/1 -> 1/1), so champions always go to the AI.
CACHED_TYPES = {"augment", "item", "trait"}


# Take the part of the screenshot inside a box ([ymin, xmin, ymax, xmax], 0-1000),
# make it small and grey, and return its pixels as a list of numbers (0-255)
def fingerprint(image, box):
    width, height = image.size
    ymin, xmin, ymax, xmax = box
    region = (round(xmin / 1000 * width), round(ymin / 1000 * height),
              round(xmax / 1000 * width), round(ymax / 1000 * height))
    small = image.crop(region).convert("L").resize(FINGERPRINT_SIZE)
    return list(small.tobytes())  # one byte (0-255) per pixel


# Average difference per pixel between two fingerprints
def difference(first, second):
    return sum(abs(a - b) for a, b in zip(first, second)) / len(first)


def is_valid_box(box):
    return (isinstance(box, list) and len(box) == 4
            and all(isinstance(number, (int, float)) for number in box)
            and box[2] > box[0] and box[3] > box[1])


class CropCache:
    def __init__(self, path=CACHE_PATH):
        self.path = path
        self.entries = self.load()
        self.lock = threading.Lock()  # two translations can run at the same time (one cancelled)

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
            json.dump(self.entries, file, ensure_ascii=False)

    # Find the remembered names that are on this screenshot.
    # Returns the list of their translations (in the same format the AI returns).
    def lookup(self, image, language):
        found = []
        with self.lock:
            for entry in self.entries:
                if entry["language"] != language:
                    continue
                score = difference(fingerprint(image, entry["box"]), entry["fingerprint"])
                if score <= MATCH_THRESHOLD * 2:
                    # Printed so the threshold can be tuned with real games
                    print(f"   Cache: '{entry['translation']['english_name']}' difference {score:.1f}")
                if score <= MATCH_THRESHOLD:
                    entry["last_used"] = time.time()
                    translation = dict(entry["translation"], name_source="cache")
                    found.append(translation)
        return found

    # Remember the augments, items and traits from a new AI answer
    def remember(self, image, translations, language):
        with self.lock:
            for translation in translations:
                if translation.get("type") not in CACHED_TYPES or not is_valid_box(translation.get("box_2d")):
                    continue
                box = translation["box_2d"]
                new_fingerprint = fingerprint(image, box)
                old = self.find_same(box, new_fingerprint, language)
                if old is not None:
                    self.entries.remove(old)  # replaced by the newer translation
                self.entries.append({
                    "language": language,
                    "box": box,
                    "fingerprint": new_fingerprint,
                    "translation": translation,
                    "last_used": time.time(),
                })
            # Forget the oldest entries when there are too many
            self.entries.sort(key=lambda entry: entry["last_used"], reverse=True)
            del self.entries[MAX_ENTRIES:]
            self.save()

    # An entry for the same name in (almost) the same place, or None
    def find_same(self, box, new_fingerprint, language):
        for entry in self.entries:
            same_place = all(abs(a - b) <= 10 for a, b in zip(entry["box"], box))
            if (entry["language"] == language and same_place
                    and difference(entry["fingerprint"], new_fingerprint) <= MATCH_THRESHOLD):
                return entry
        return None
