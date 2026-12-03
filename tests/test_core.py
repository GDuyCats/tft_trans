import io

from PIL import Image

import translator
from tray_icon import create_icon_image
from evaluate import acceptable_names, normalize
from settings import DEFAULT_SETTINGS, keysym_to_key, merge_saved_settings


# ---------- settings.keysym_to_key: keys pressed in the settings window ----------

def test_function_keys_are_kept():
    assert keysym_to_key("F7") == "f7"


def test_letters_become_lower_case():
    assert keysym_to_key("A") == "a"


def test_special_key_names_are_converted():
    assert keysym_to_key("Prior") == "page up"


def test_unsupported_keys_are_rejected():
    assert keysym_to_key("Shift_L") is None
    assert keysym_to_key("F13") is None


# ---------- settings.merge_saved_settings: reading settings.json ----------

def test_old_tooltip_key_becomes_the_translate_key():
    old_file = {"tooltip_key": "f6", "screen_key": "f8", "language": "en"}
    settings = merge_saved_settings(old_file)
    assert settings["translate_key"] == "f6"
    assert settings["language"] == "en"
    assert "screen_key" not in settings  # settings that no longer exist are dropped


def test_missing_settings_get_their_default_value():
    settings = merge_saved_settings({"language": "en"})
    assert settings["translate_key"] == DEFAULT_SETTINGS["translate_key"]


# ---------- evaluate: comparing names with the expected answers ----------

def test_normalize_ignores_case_spaces_and_punctuation():
    assert normalize("  K'ayn ") == normalize("kayn")


def test_acceptable_names_accepts_a_list_of_alternatives():
    assert acceptable_names(["Crafty", "Crafted Crafting"]) == ["crafty", "crafted crafting"]


# ---------- translator: glossary and official names ----------

def test_normalize_original_ignores_brackets_and_character_width():
    assert translator.normalize_original("「ギャンブラー」") == translator.normalize_original("ギャンブラー")
    assert translator.normalize_original("ＴＦＴ ２") == translator.normalize_original("TFT2")


def test_glossary_skips_terms_without_the_chosen_language():
    glossary = {"羁绊": {"vi": "Tộc/Hệ", "en": "Trait"}, "装备": {"en": "Item"}}
    text = translator.glossary_to_text(glossary, "vi")
    assert "羁绊 -> Tộc/Hệ" in text
    assert "装备" not in text


def test_auto_mode_asks_for_the_tooltip_first_then_the_whole_screen():
    task = translator.build_task("auto")
    assert "ONLY that tooltip" in task
    assert "EVERY card" in task
    assert "Otherwise" in task


def fake_game_names(monkeypatch):
    names = {"巧みなクラフト": {"en": ["Crafted Crafting"], "vi": ["Khéo Tay Hay Làm"]}}
    table = {translator.normalize_original(japanese): value for japanese, value in names.items()}
    monkeypatch.setattr(translator, "_game_names", table)


def test_official_names_replace_the_ai_guess(monkeypatch):
    fake_game_names(monkeypatch)
    ai_answer = [{"original": "巧みなクラフト", "english_name": "Crafty", "translated_name": "Khéo léo"}]

    result = translator.apply_official_names(ai_answer, "vi")

    assert result[0]["english_name"] == "Crafted Crafting"
    assert result[0]["translated_name"] == "Khéo Tay Hay Làm"
    assert result[0]["name_source"] == "game_data"


def test_unknown_names_keep_the_ai_translation(monkeypatch):
    fake_game_names(monkeypatch)
    ai_answer = [{"original": "スモールスクワッド", "english_name": "Small Squad", "translated_name": "Small Squad"}]

    result = translator.apply_official_names(ai_answer, "en")

    assert result[0]["english_name"] == "Small Squad"
    assert result[0]["name_source"] == "ai"


def test_reload_game_names_reads_the_file_again(monkeypatch):
    fake_game_names(monkeypatch)
    translator.reload_game_names()
    assert translator._game_names is None


# ---------- translator.shrink_image: smaller screenshots ----------

def make_png(width, height):
    output = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(output, format="PNG")
    return output.getvalue()


def test_big_screenshots_are_shrunk_and_keep_their_shape():
    small_bytes, mime_type = translator.shrink_image(make_png(1920, 1080))
    small = Image.open(io.BytesIO(small_bytes))
    assert mime_type == "image/jpeg"
    assert small.size == (translator.MAX_IMAGE_WIDTH, 720)


def test_small_screenshots_are_not_enlarged():
    small_bytes, _ = translator.shrink_image(make_png(800, 600))
    assert Image.open(io.BytesIO(small_bytes)).size == (800, 600)


# ---------- tray_icon.create_icon_image: the app icon ----------

def test_icon_is_square_with_transparent_corners():
    image = create_icon_image(64)
    assert image.size == (64, 64)
    assert image.getpixel((0, 0))[3] == 0  # corner is transparent
    assert image.getpixel((32, 5))[3] == 255  # inside is solid
