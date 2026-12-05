import io

import pytest
from PIL import Image

import translator
from game_window import game_allows
from tray_icon import create_icon_image
from evaluate import acceptable_names, normalize, summarize
from settings import DEFAULT_SETTINGS, has_duplicate_mouse_buttons, keysym_to_key, merge_saved_settings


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


def test_new_settings_get_defaults_in_an_old_settings_file():
    settings = merge_saved_settings({"translate_key": "q"})
    assert settings["show_last_key"] == "f8"
    assert settings["translate_mouse"] == ""  # no mouse button unless the user picks one


def test_the_same_mouse_button_cannot_do_two_things():
    settings = dict(DEFAULT_SETTINGS, translate_mouse="x2", show_last_mouse="x2")
    assert has_duplicate_mouse_buttons(settings)
    assert not has_duplicate_mouse_buttons(dict(settings, show_last_mouse="x"))
    assert not has_duplicate_mouse_buttons(DEFAULT_SETTINGS)  # "None" twice is fine


# ---------- game_window.game_allows: translate only when the game is in front ----------

def test_keys_work_everywhere_when_no_game_is_chosen():
    assert game_allows("", "chrome.exe")


def test_keys_only_work_when_the_game_is_in_front():
    assert game_allows("TFT.exe", "tft.exe")  # case is ignored
    assert not game_allows("TFT.exe", "chrome.exe")


def test_keys_still_work_when_the_front_program_cannot_be_read():
    assert game_allows("TFT.exe", None)


# ---------- evaluate: comparing names with the expected answers ----------

def test_normalize_ignores_case_spaces_and_punctuation():
    assert normalize("  K'ayn ") == normalize("kayn")


def test_acceptable_names_accepts_a_list_of_alternatives():
    assert acceptable_names(["Crafty", "Crafted Crafting"]) == ["crafty", "crafted crafting"]


def test_server_errors_are_not_counted_as_wrong_answers():
    answered = {"error": None, "expected": 2, "matched": ["A", "B"], "unexpected": [],
                "untranslated": [], "model": "m", "seconds": 1.0, "mode": "auto"}
    failed = {"error": "503 UNAVAILABLE", "expected": 3, "matched": [], "unexpected": [],
              "untranslated": [], "model": "-", "seconds": None, "mode": "auto"}

    summary = summarize([answered, failed])

    assert summary["accuracy"] == 100
    assert summary["errors"] == 1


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
    assert "EVERY open tooltip" in task
    assert "EVERY card" in task
    assert "Otherwise" in task


def test_copied_japanese_is_detected_as_untranslated():
    assert translator.has_untranslated_text("味方チームの体力が100増加する")
    assert translator.has_untranslated_text("羁绊")  # Chinese too
    assert not translator.has_untranslated_text("Allies gain 100 Health. (2) 15% to 25%")
    assert not translator.has_untranslated_text("")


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


def test_glossary_names_are_used_when_the_game_data_does_not_have_them(monkeypatch):
    fake_game_names(monkeypatch)
    glossary = {"フロントマン": {"en": "Frontman"}}
    ai_answer = [{"original": "フロントマン", "english_name": "Big Shot", "translated_name": "Big Shot"}]

    result = translator.apply_official_names(ai_answer, "en", glossary)

    assert result[0]["english_name"] == "Frontman"
    assert result[0]["translated_name"] == "Frontman"
    assert result[0]["name_source"] == "glossary"


# ---------- translator.repair_untranslated_descriptions: the code check after the AI ----------

def test_copied_descriptions_are_translated_again(monkeypatch):
    sent = []

    def fake_generate(contents, schema):
        sent.append(contents)
        return ["Allies gain 100 Health."], "fake-model"

    monkeypatch.setattr(translator, "generate", fake_generate)
    translations = [
        {"description": "味方チームの体力が100増加する。"},  # copied, must be fixed
        {"description": "Already in English."},  # fine, must not be sent
    ]

    result = translator.repair_untranslated_descriptions(translations, "en", {})

    assert result[0]["description"] == "Allies gain 100 Health."
    assert result[0]["description_repaired"] is True
    assert result[1]["description"] == "Already in English."
    assert len(sent) == 1 and "Already in English." not in sent[0][0]


def test_nothing_is_sent_when_every_description_is_translated(monkeypatch):
    def fail_if_called(contents, schema):
        raise AssertionError("the AI should not be called")

    monkeypatch.setattr(translator, "generate", fail_if_called)
    translator.repair_untranslated_descriptions([{"description": "Fine."}], "en", {})


def test_models_can_be_chosen_in_the_env_file():
    assert translator.parse_models("gemini-4-neon, gemini-3.5-flash-lite") == ["gemini-4-neon", "gemini-3.5-flash-lite"]
    assert translator.parse_models("") == translator.DEFAULT_MODELS
    assert translator.parse_models(None) == translator.DEFAULT_MODELS


# ---------- translator.generate: trying again when Google is busy ----------

class ServerError(Exception):  # same name as the error the Gemini library raises for 503
    pass


def test_busy_servers_are_tried_again_after_a_wait(monkeypatch):
    answers = [ServerError("503 UNAVAILABLE"), ServerError("503 UNAVAILABLE"), ("ok", "fake-model")]
    waits, retries = [], []

    def fake_try_every_model(contents, schema, should_stop=None):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(translator, "try_every_model", fake_try_every_model)
    monkeypatch.setattr(translator.time, "sleep", waits.append)  # do not really wait

    result = translator.generate(["prompt"], str, on_retry=retries.append)

    assert result == ("ok", "fake-model")
    assert waits == translator.RETRY_WAITS
    assert retries == translator.RETRY_WAITS


def test_other_errors_are_not_tried_again(monkeypatch):
    def wrong_key(contents, schema, should_stop=None):
        raise ValueError("API key not valid")

    monkeypatch.setattr(translator, "try_every_model", wrong_key)
    monkeypatch.setattr(translator.time, "sleep", lambda seconds: pytest.fail("should not wait"))

    with pytest.raises(ValueError):
        translator.generate(["prompt"], str)


def test_slower_models_are_asked_to_think_less():
    assert translator.THINKING_LEVELS.get("gemini-3.6-flash") == "low"
    assert "gemini-3.5-flash-lite" not in translator.THINKING_LEVELS  # already the fastest by default


def test_no_more_requests_after_the_translation_is_cancelled(monkeypatch):
    calls = []

    def busy(contents, schema, should_stop=None):
        calls.append(1)
        raise ServerError("503 UNAVAILABLE")

    cancelled = []
    monkeypatch.setattr(translator, "try_every_model", busy)
    monkeypatch.setattr(translator.time, "sleep", lambda seconds: cancelled.append(True))  # user cancels while waiting

    with pytest.raises(translator.TranslationCancelled):
        translator.generate(["prompt"], str, should_stop=lambda: bool(cancelled))
    assert len(calls) == 1  # only the first round was sent


def test_card_memory_is_off_by_default():
    assert DEFAULT_SETTINGS["use_card_memory"] is False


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


def test_a_screenshot_can_be_given_as_an_image_not_only_as_file_bytes():
    screenshot = Image.new("RGB", (2560, 1440), "white")
    small_bytes, mime_type = translator.shrink_image(screenshot)
    assert mime_type == "image/jpeg"
    assert Image.open(io.BytesIO(small_bytes)).size == (1280, 720)


def test_small_screenshots_are_not_enlarged():
    small_bytes, _ = translator.shrink_image(make_png(800, 600))
    assert Image.open(io.BytesIO(small_bytes)).size == (800, 600)


# ---------- tray_icon.create_icon_image: the app icon ----------

def test_icon_is_square_with_transparent_corners():
    image = create_icon_image(64)
    assert image.size == (64, 64)
    assert image.getpixel((0, 0))[3] == 0  # corner is transparent
    assert image.getpixel((32, 5))[3] == 255  # inside is solid
