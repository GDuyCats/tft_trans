import json
import sys
import urllib.request

# Official TFT game data, extracted from the game files by the CommunityDragon project.
# Every augment, item, champion and trait has the same "apiName" in every language,
# so we can match the Japanese name to the official English and Vietnamese names.
DATA_URL = "https://raw.communitydragon.org/latest/cdragon/tft/{locale}.json"
LOCALES = {"ja": "ja_jp", "en": "en_us", "vi": "vi_vn"}
OUTPUT_PATH = "game_names.json"

# Names from our test screenshots, looked up right after building to check the result
CHECK_NAMES = ["エクスペディション", "巧みなクラフト", "ボーナスギフト", "スモールスクワッド", "ギャンブラー"]


def download(locale):
    url = DATA_URL.format(locale=locale)
    print(f"Downloading {url} ...")
    request = urllib.request.Request(url, headers={"User-Agent": "tft-translator"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


# Walk through the whole JSON and collect every object that has both "apiName" and "name".
# This works for augments, items, champions and traits, wherever they are in the file.
def collect_names(data, names=None):
    if names is None:
        names = {}
    if isinstance(data, dict):
        api_name, name = data.get("apiName"), data.get("name")
        if isinstance(api_name, str) and isinstance(name, str) and name.strip():
            names[api_name] = name.strip()
        for value in data.values():
            collect_names(value, names)
    elif isinstance(data, list):
        for value in data:
            collect_names(value, names)
    return names


# Build {"<Japanese name>": {"en": [...], "vi": [...]}}.
# A list is used because old sets sometimes reuse a name for a different thing.
def build_table(names_by_language):
    table = {}
    for api_name, japanese in names_by_language["ja"].items():
        entry = table.setdefault(japanese, {"en": [], "vi": []})
        for language in ("en", "vi"):
            translated = names_by_language[language].get(api_name)
            if translated and translated not in entry[language]:
                entry[language].append(translated)
    return table


def build():
    names_by_language = {}
    for language, locale in LOCALES.items():
        names_by_language[language] = collect_names(download(locale))
        print(f"   {len(names_by_language[language])} names found in {locale}")

    table = build_table(names_by_language)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(table, file, ensure_ascii=False, indent=1)
    print(f"Saved {len(table)} Japanese names to {OUTPUT_PATH}")
    print()
    print("Checking the names from our test screenshots:")
    lookup(CHECK_NAMES)


def lookup(japanese_names):
    with open(OUTPUT_PATH, "r", encoding="utf-8") as file:
        table = json.load(file)
    for japanese in japanese_names:
        entry = table.get(japanese)
        if entry:
            print(f"{japanese} -> EN: {', '.join(entry['en'])} | VI: {', '.join(entry['vi'])}")
        else:
            print(f"{japanese} -> not found")


# Usage:
#   python build_game_data.py               download the data and build game_names.json
#   python build_game_data.py 巧みなクラフト   look up names in game_names.json
if __name__ == "__main__":
    if len(sys.argv) > 1:
        lookup(sys.argv[1:])
    else:
        build()
