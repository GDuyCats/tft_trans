import os

from PIL import Image

from translation_history import MAX_ENTRIES, TranslationHistory


def translation(name, description="", original="", english_name=""):
    return {"type": "augment", "original": original or name, "english_name": english_name or name,
            "translated_name": name, "description": description}


def test_new_translations_come_first(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    history.add([translation("Expedition")])
    history.add([translation("Bite Marks")])

    assert [entry["translated_name"] for entry in history.entries] == ["Bite Marks", "Expedition"]


def test_the_same_translation_is_moved_to_the_top_not_saved_twice(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    history.add([translation("Expedition")])
    history.add([translation("Bite Marks")])
    history.add([translation("Expedition")])

    assert [entry["translated_name"] for entry in history.entries] == ["Expedition", "Bite Marks"]


def test_search_looks_in_names_original_text_and_description(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    history.add([translation("Frontman", "Allies gain 100 Health", original="フロントマン"),
                 translation("Expedition", "Gain gold")])

    assert [e["translated_name"] for e in history.search("health")] == ["Frontman"]
    assert [e["translated_name"] for e in history.search("フロント")] == ["Frontman"]
    assert len(history.search("")) == 2


def test_the_history_is_kept_after_a_restart(tmp_path):
    path = tmp_path / "history.json"
    TranslationHistory(path).add([translation("Expedition")])

    assert TranslationHistory(path).entries[0]["translated_name"] == "Expedition"


def screenshot():
    return Image.new("RGB", (1920, 1080), (40, 30, 60))


def test_a_picture_of_the_card_is_saved(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    card = dict(translation("Expedition"), box_2d=[400, 300, 450, 500], description_box_2d=[460, 300, 700, 500])

    history.add([card], screenshot())

    path = history.picture_path(history.entries[0])
    assert os.path.exists(path)
    width, height = Image.open(path).size
    assert width < 1920 and height < 1080  # only the card, not the whole screen


def test_no_picture_without_a_position(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    history.add([translation("Expedition")], screenshot())

    assert history.entries[0]["picture"] is None


def test_forgotten_entries_delete_their_picture(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    first = dict(translation("Expedition"), box_2d=[400, 300, 450, 500])
    history.add([first], screenshot())
    old_picture = history.picture_path(history.entries[0])

    history.add([first], screenshot())  # translated again: the old entry and picture are replaced

    assert not os.path.exists(old_picture)
    assert os.path.exists(history.picture_path(history.entries[0]))
    assert len(history.entries) == 1


def test_clear_deletes_every_picture(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    history.add([dict(translation("Expedition"), box_2d=[400, 300, 450, 500])], screenshot())
    picture = history.picture_path(history.entries[0])

    history.clear()

    assert history.entries == [] and not os.path.exists(picture)


def test_old_entries_are_forgotten_after_the_limit(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    history.add([translation(f"Name {number}") for number in range(MAX_ENTRIES + 5)])

    assert len(history.entries) == MAX_ENTRIES


def test_the_picture_includes_the_whole_card_when_its_box_is_known(tmp_path):
    history = TranslationHistory(tmp_path / "history.json")
    name_only = dict(translation("Expedition"), box_2d=[400, 300, 450, 500])
    whole_card = dict(translation("Bite Marks"), box_2d=[400, 300, 450, 500],
                      panel_box_2d=[100, 280, 800, 520])  # the icon is above the name

    history.add([name_only, whole_card], screenshot())

    card_height = Image.open(history.picture_path(history.entries[0])).height
    name_height = Image.open(history.picture_path(history.entries[1])).height
    assert card_height > name_height * 3
