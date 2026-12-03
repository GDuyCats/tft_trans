from PIL import Image, ImageDraw, ImageFont

from crop_cache import CropCache

# Where the name is drawn on the fake screenshots below, as [ymin, xmin, ymax, xmax] (0-1000)
NAME_BOX = [455, 410, 505, 600]


# A fake screenshot with a name in the middle and a "timer" in the corner
def fake_screen(name, timer="0:30"):
    image = Image.new("RGB", (1920, 1080), (40, 30, 60))
    draw = ImageDraw.Draw(image)
    draw.text((10, 10), timer, fill=(255, 255, 0), font=ImageFont.load_default(size=36))
    draw.text((800, 500), name, fill=(255, 255, 255), font=ImageFont.load_default(size=36))
    return image


def augment(english_name, kind="augment"):
    return {"type": kind, "original": english_name, "english_name": english_name,
            "translated_name": english_name, "description": "", "box_2d": NAME_BOX}


def test_a_remembered_name_is_found_again(tmp_path):
    cache = CropCache(tmp_path / "cache.json")
    cache.remember(fake_screen("Expedition"), [augment("Expedition")], "en")

    # Same name, but the timer in the corner has changed
    found = cache.lookup(fake_screen("Expedition", timer="0:12"), "en")

    assert [entry["english_name"] for entry in found] == ["Expedition"]
    assert found[0]["name_source"] == "cache"


def test_a_different_name_in_the_same_place_is_not_matched(tmp_path):
    cache = CropCache(tmp_path / "cache.json")
    cache.remember(fake_screen("Expedition"), [augment("Expedition")], "en")

    assert cache.lookup(fake_screen("Bite Marks"), "en") == []


def test_another_language_is_not_matched(tmp_path):
    cache = CropCache(tmp_path / "cache.json")
    cache.remember(fake_screen("Expedition"), [augment("Expedition")], "en")

    assert cache.lookup(fake_screen("Expedition"), "vi") == []


def test_champions_are_not_remembered(tmp_path):
    # Champion descriptions change with the star level, so they must always go to the AI
    cache = CropCache(tmp_path / "cache.json")
    cache.remember(fake_screen("Ahri"), [augment("Ahri", kind="champion")], "en")

    assert cache.lookup(fake_screen("Ahri"), "en") == []


def test_traits_are_remembered(tmp_path):
    # A trait panel always shows every breakpoint, so its text does not change
    cache = CropCache(tmp_path / "cache.json")
    cache.remember(fake_screen("Frontman"), [augment("Frontman", kind="trait")], "en")

    assert len(cache.lookup(fake_screen("Frontman"), "en")) == 1


def test_the_cache_is_kept_after_a_restart(tmp_path):
    path = tmp_path / "cache.json"
    CropCache(path).remember(fake_screen("Expedition"), [augment("Expedition")], "en")

    restarted = CropCache(path)  # a new object reads the saved file

    assert len(restarted.lookup(fake_screen("Expedition"), "en")) == 1
