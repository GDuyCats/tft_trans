import ctypes
import queue
import threading
import time
import tkinter as tk
import webbrowser

import keyboard
import mouse
import mss
from PIL import Image

import translator
from control_panel import ControlPanel
from crop_cache import CropCache
from game_window import is_game_in_front
from settings import KEY_ACTIONS, MOUSE_ACTIONS, MOUSE_BUTTONS, load_settings, save_settings
from translation_history import TranslationHistory
from translator import TranslationCancelled, translate_image
from tray_icon import TrayIcon

# User settings (keys, language, ...) live in settings.json and can be changed
# in the settings window, so they are not written here
settings = load_settings()

# Developer settings (AI models and timeouts are in translator.py)
MAX_WAIT_SECONDS = 40  # give up on the whole translation after this long
PANEL_WIDTH = 380
GUIDE_URL = "https://github.com/GDuyCats/tft_trans/blob/HEAD/HUONG_DAN_SU_DUNG.md"

# Colors of the overlay
TRANSPARENT_COLOR = "#ff00ff"  # this exact color becomes invisible on screen
LABEL_BACKGROUND = "#1e1e1e"
LABEL_TEXT = "#ffffff"
TITLE_TEXT = "#ffd54f"

# Make Windows use real pixel sizes, so the labels line up with the screenshot
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except (AttributeError, OSError):
    pass

crop_cache = CropCache()  # augments, items and traits translated before
history = TranslationHistory()  # everything translated, for the History tab

# Messages from the keyboard, the mouse and the worker thread to the window (the main thread)
events = queue.Queue()
is_busy = False
is_visible = False
overlay_id = 0  # changes every time the overlay is shown or hidden, used by the auto-hide timer
request_id = 0  # changes for every translation; late answers from old requests are ignored
# (translations, monitor) shown from the crop cache while waiting for the AI, or None.
# Kept on screen if the AI then fails (e.g. Google is busy).
remembered_result = None
last_result = None  # (translations, monitor) of the last translation, for the "show last" key


# ---------- Screenshot and AI ----------

# Take a screenshot of the main monitor; return the PNG bytes and the monitor area
# Returns the screenshot as a PIL image. It is not saved as PNG first:
# encoding a full-screen PNG took about 0.5s and the image was then decoded again.
def capture_screen():
    with mss.MSS() as screen:
        monitor = screen.monitors[1]
        shot = screen.grab(monitor)
        return Image.frombytes("RGB", shot.size, shot.rgb), monitor


def get_monitor():
    with mss.MSS() as screen:
        return screen.monitors[1]


# Print the translations in the terminal too (useful for checking)
def print_translations(translations):
    print("=" * 50)
    if len(translations) == 0:
        print("No game text found on the screen.")
        return
    for entry in translations:
        print(f"[{entry['type']}] {entry['translated_name']} ({entry['english_name']})")
        print(f"   Original: {entry['original']}")
        print(f"   Name box: {entry.get('box_2d')} | Description box: {entry.get('description_box_2d')}")
        if entry["description"]:
            print(f"   {entry['description']}")


# Runs in a separate thread, so the window does not freeze while waiting for the AI
def translation_worker(mode, my_request_id):
    try:
        started = time.perf_counter()
        image, monitor = capture_screen()
        language = settings["language"]
        screenshot_seconds = time.perf_counter() - started

        # 1. Show the names we already know right away...
        # (only when "Remember translated cards" is on: it can match the wrong card)
        use_memory = settings["use_card_memory"]
        cache_started = time.perf_counter()
        remembered = crop_cache.lookup(image, language) if use_memory else []
        cache_seconds = time.perf_counter() - cache_started
        if remembered:
            print(f"Remembered {len(remembered)} name(s), asking the AI for anything new...")
            events.put(("early_result", my_request_id, remembered, monitor))
        else:
            events.put(("status", my_request_id, "Translating..."))

        # Tell the user when Google is busy and we wait to try again
        # (not when remembered names are on screen: they stay visible meanwhile)
        waits = []  # seconds waited because Google was busy

        def on_retry(seconds):
            waits.append(seconds)
            if not remembered:
                events.put(("status", my_request_id, f"Google is busy, trying again in {seconds}s..."))

        # 2. ...but still ask the AI: there may be new names, and it corrects a wrong match
        timings = {}
        # Stop asking Google as soon as this translation is cancelled or given up
        def should_stop():
            return request_id != my_request_id

        translations, model = translate_image(image, mode, language, on_retry, timings, should_stop)
        total = time.perf_counter() - started
        # Where the time went, to find what makes a translation slow
        waited = f" incl. {sum(waits)}s waiting (Google busy)" if waits else ""
        print(f"Timing: screenshot {screenshot_seconds:.1f}s · cache {cache_seconds:.2f}s · "
              f"prepare {timings['prepare']:.1f}s · AI {timings['ai']:.1f}s{waited} ({model}) · "
              f"checks {timings['checks']:.1f}s · total {total:.1f}s")
        if use_memory:
            crop_cache.remember(image, translations, language)
        events.put(("result", my_request_id, translations, monitor, image))
    except TranslationCancelled:
        print("Translation cancelled, no more requests sent.")
    except Exception as error:
        events.put(("error", my_request_id, str(error)))


# ---------- Overlay window ----------

root = tk.Tk()
root.overrideredirect(True)  # no title bar or borders
root.attributes("-topmost", True)  # always on top of the game
root.config(bg=TRANSPARENT_COLOR)
root.attributes("-transparentcolor", TRANSPARENT_COLOR)
root.withdraw()  # hidden until the first translation


# Let mouse clicks pass through the overlay to the game underneath
def make_click_through():
    root.update_idletasks()
    hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
    GWL_EXSTYLE = -20
    WS_EX_LAYERED = 0x00080000
    WS_EX_TRANSPARENT = 0x00000020
    WS_EX_TOOLWINDOW = 0x00000080  # also hides the overlay from the taskbar
    style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    new_style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)


# Remove the translation labels. The control panel is also a child of root, but it is
# a separate window (Toplevel), so it must be kept.
def clear_overlay():
    for widget in root.winfo_children():
        if not isinstance(widget, tk.Toplevel):
            widget.destroy()


def show_overlay(monitor):
    global is_visible, overlay_id
    root.geometry(f"{monitor['width']}x{monitor['height']}+{monitor['left']}+{monitor['top']}")
    root.deiconify()
    root.lift()
    make_click_through()
    is_visible = True
    overlay_id += 1


def hide_overlay():
    global is_visible, overlay_id
    root.withdraw()
    clear_overlay()
    is_visible = False
    overlay_id += 1  # cancels any auto-hide timer that is still waiting


# Hide the overlay after the auto-hide time, unless something newer was shown in the meantime
def schedule_auto_hide():
    expected_id = overlay_id

    def auto_hide():
        if overlay_id == expected_id and is_visible and not is_busy:
            hide_overlay()

    root.after(settings["auto_hide_seconds"] * 1000, auto_hide)


# Show a small message at the top of the screen (e.g. "Translating...")
def show_status(text, monitor):
    clear_overlay()
    label = tk.Label(root, text=text, bg=LABEL_BACKGROUND, fg=TITLE_TEXT,
                     font=("Segoe UI", -18, "bold"), padx=10, pady=4)
    label.place(relx=0.5, y=10, anchor="n")
    show_overlay(monitor)


# Draw each translated name on top of its original text
def draw_name_labels(translations, monitor):
    for entry in translations:
        if not has_valid_box(entry, "box_2d"):
            continue
        x, y, box_width, box_height = box_to_pixels(entry["box_2d"], monitor)
        font_size = max(12, min(28, int(box_height * 0.7)))

        label = tk.Label(root, text=entry["translated_name"], bg=LABEL_BACKGROUND, fg=LABEL_TEXT,
                         font=("Segoe UI", -font_size), padx=2, pady=0, anchor="w",
                         wraplength=max(box_width * 2, 120), justify="left")

        # Make the label at least as big as the original text (plus a small margin),
        # so no original characters peek out from behind it
        label.update_idletasks()
        width = max(box_width + 16, label.winfo_reqwidth())
        height = max(box_height + 6, label.winfo_reqheight())
        label.place(x=x - 8, y=y - 3, width=width, height=height)


# Turn a [ymin, xmin, ymax, xmax] box (0-1000) into pixels: x, y, width, height
def box_to_pixels(box, monitor):
    ymin, xmin, ymax, xmax = parse_box(box)
    x = int(xmin / 1000 * monitor["width"])
    y = int(ymin / 1000 * monitor["height"])
    width = int((xmax - xmin) / 1000 * monitor["width"])
    height = int((ymax - ymin) / 1000 * monitor["height"])
    return x, y, width, height


# Read a box from the AI's answer as [ymin, xmin, ymax, xmax], or None if it is unusable.
# Accepts a list of 4 numbers (also inside another list) or a dict with ymin/xmin/ymax/xmax.
def parse_box(value):
    if isinstance(value, dict):
        value = [value.get("ymin"), value.get("xmin"), value.get("ymax"), value.get("xmax")]
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], list):
        value = value[0]
    if not isinstance(value, list) or len(value) != 4:
        return None
    try:
        box = [float(number) for number in value]
    except (TypeError, ValueError):
        return None
    if box[2] <= box[0] or box[3] <= box[1]:
        return None  # empty or upside-down box
    return box


def has_valid_box(entry, key):
    return parse_box(entry.get(key)) is not None


# Draw every description right under its name, so it always appears in the same place.
# If the AI knows where the original description is, the text lines up with that column;
# otherwise its width is based on the name's width.
def draw_descriptions_under_names(translations, monitor):
    for entry in translations:
        if not entry["description"] or not has_valid_box(entry, "box_2d"):
            continue  # no name position: this description goes to the side panel instead
        x, y, width, height = box_to_pixels(entry["box_2d"], monitor)
        top = y + height + 4
        bottom = top  # how far down the label must reach to hide the original text
        if has_valid_box(entry, "description_box_2d"):
            x, desc_y, width, desc_height = box_to_pixels(entry["description_box_2d"], monitor)
            bottom = desc_y + desc_height + 4
        else:
            width = width * 2
        width = min(max(width, 220), monitor["width"] - x - 10)

        label = tk.Label(root, text=entry["description"], bg=LABEL_BACKGROUND, fg=LABEL_TEXT,
                         font=("Segoe UI", -14), anchor="nw", justify="left",
                         padx=4, pady=2, wraplength=width)
        label.update_idletasks()
        label_height = max(label.winfo_reqheight(), bottom - top)
        label.place(x=x - 6, y=top, width=width + 12, height=label_height)


# Draw long descriptions in a panel at the side of the screen
# (all of them, or only the ones without a name position)
def draw_description_panel(translations, monitor):
    entries = []
    for entry in translations:
        if not entry["description"]:
            continue
        if settings["description_in_place"] and has_valid_box(entry, "box_2d"):
            continue  # already drawn under its name
        entries.append(entry)
    if len(entries) == 0:
        return

    panel = tk.Frame(root, bg=LABEL_BACKGROUND, padx=10, pady=8)
    for entry in entries:
        title = tk.Label(panel, text=entry["translated_name"], bg=LABEL_BACKGROUND, fg=TITLE_TEXT,
                         font=("Segoe UI", -16, "bold"), anchor="w", justify="left",
                         wraplength=PANEL_WIDTH - 20)
        title.pack(fill="x")
        description = tk.Label(panel, text=entry["description"], bg=LABEL_BACKGROUND, fg=LABEL_TEXT,
                               font=("Segoe UI", -14), anchor="w", justify="left",
                               wraplength=PANEL_WIDTH - 20)
        description.pack(fill="x", pady=(0, 8))

    if settings["panel_side"] == "left":
        x = 10
    else:
        x = monitor["width"] - PANEL_WIDTH - 10
    panel.place(x=x, y=60, width=PANEL_WIDTH)


# note: a short message shown at the top, e.g. "Checking for new text..."
def show_results(translations, monitor, note=None):
    clear_overlay()
    if len(translations) == 0:
        show_status("No game text found", monitor)
        root.after(2000, hide_overlay)
        return
    draw_name_labels(translations, monitor)
    if settings["description_in_place"]:
        draw_descriptions_under_names(translations, monitor)
    draw_description_panel(translations, monitor)
    if note:
        label = tk.Label(root, text=note, bg=LABEL_BACKGROUND, fg=TITLE_TEXT,
                         font=("Segoe UI", -14), padx=8, pady=2)
        label.place(relx=0.5, y=10, anchor="n")
    show_overlay(monitor)
    schedule_auto_hide()


# Hide the old overlay first (so it is not in the screenshot), then start translating
def start_translation(mode):
    global is_busy, request_id, remembered_result
    hide_overlay()
    is_busy = True
    remembered_result = None
    request_id += 1
    my_request_id = request_id
    root.update()  # make sure the overlay is really gone before the screenshot
    worker = threading.Thread(target=translation_worker, args=(mode, my_request_id), daemon=True)
    root.after(100, worker.start)

    # Safety net: if the answer never comes, stop waiting so the app does not get stuck
    def give_up_if_still_waiting():
        if is_busy and request_id == my_request_id:
            remembered = remembered_result
            cancel_translation()
            print(f"Gave up after {MAX_WAIT_SECONDS}s, please try again.")
            if remembered:
                show_results(*remembered, note="Took too long: only remembered translations are shown")
                return
            key = settings["translate_key"].upper()
            show_status(f"Took too long, press {key} to try again", get_monitor())
            schedule_auto_hide()

    root.after(MAX_WAIT_SECONDS * 1000, give_up_if_still_waiting)


# Stop waiting for the current translation; its answer will be ignored if it arrives later
def cancel_translation():
    global is_busy, request_id
    is_busy = False
    request_id += 1
    hide_overlay()


# ---------- Keys, mouse and event loop ----------

# These run in the keyboard/mouse library's thread, so they only send a message
# One key for everything: the AI decides between the open tooltip and the whole screen
def on_translate_key():
    # Outside the game the key does nothing here (and still types normally in the other program)
    if is_game_in_front(settings["game_process"]):
        events.put(("translate", "auto"))


def on_show_last_key():
    if is_game_in_front(settings["game_process"]):
        events.put(("show_last",))


def on_mouse_click():
    events.put(("hide",))


def on_quit_key():
    events.put(("quit",))


def on_panel_key():
    events.put(("show_panel",))


# The hotkeys we added, so we can remove exactly these later.
# (keyboard.unhook_all_hotkeys() has a bug in the keyboard library, so we do not use it.)
registered_hotkeys = []
registered_mouse_buttons = []  # the same, for mouse buttons


def unregister_hotkeys():
    for hotkey in registered_hotkeys:
        try:
            keyboard.remove_hotkey(hotkey)
        except (KeyError, ValueError):
            pass  # already removed
    registered_hotkeys.clear()
    for hook in registered_mouse_buttons:
        try:
            mouse.unhook(hook)
        except ValueError:
            pass  # already removed
    registered_mouse_buttons.clear()


# (Re)connect every key from the settings to its action
def register_hotkeys():
    unregister_hotkeys()
    actions = {
        "translate_key": on_translate_key,
        "show_last_key": on_show_last_key,
        "settings_key": on_panel_key,
        "quit_key": on_quit_key,
    }
    for setting_name, action in actions.items():
        try:
            registered_hotkeys.append(keyboard.add_hotkey(settings[setting_name], action))
        except ValueError:
            print(f"Unknown key '{settings[setting_name]}' for {setting_name}, check settings.json")

    # Mouse buttons (optional): they react when the button is pressed down
    mouse_actions = {"translate_mouse": on_translate_key, "show_last_mouse": on_show_last_key}
    for setting_name, action in mouse_actions.items():
        button = settings[setting_name]
        if button in MOUSE_BUTTONS and button:
            registered_mouse_buttons.append(mouse.on_button(action, buttons=(button,), types=("down",)))


def print_key_help():
    print("-" * 50)
    for setting_name, label in KEY_ACTIONS.items():
        print(f"{settings[setting_name].upper():>10}: {label}")
    for setting_name, label in MOUSE_ACTIONS.items():
        if settings[setting_name]:
            print(f"{'Mouse':>10}: {label} ({MOUSE_BUTTONS[settings[setting_name]]})")
    if settings["game_process"]:
        print(f"Translation keys only work while {settings['game_process']} is in front")
    print(f"Click anywhere or wait {settings['auto_hide_seconds']}s to hide the translation")
    print("-" * 50)


# ---------- Control panel (settings and tools) ----------

def on_settings_saved(new_settings):
    global settings
    settings = new_settings
    save_settings(settings)
    register_hotkeys()
    panel.update_hint(settings)
    print("Settings saved.")
    print_key_help()


# Called by the Tools tab when a tool has finished
def on_tool_finished(tool, success):
    if tool == "build_data" and success:
        translator.reload_game_names()  # use the new official names without restarting
        print("Game data updated.")


def quit_app():
    events.put(("quit",))


def open_guide():
    events.put(("open_guide",))


def open_history():
    events.put(("show_history",))


tray_hint_shown = False  # the "still running" bubble is shown only the first time


# The X button of the control panel: hide it, the app keeps running in the tray
def hide_panel():
    global tray_hint_shown
    panel.hide()
    if not tray_hint_shown:
        tray.notify("Still running. Click the TFT icon next to the clock to open it again.")
        tray_hint_shown = True


# Runs on the main thread every 100 ms and reacts to the messages
def handle_events():
    global is_busy, remembered_result, last_result
    while not events.empty():
        event = events.get()
        kind = event[0]

        if kind == "translate":
            # The evaluation also calls Gemini; translating at the same time could hit the rate limit
            if panel.running_tool() == "eval":
                show_status("Evaluation is running, please wait", get_monitor())
                schedule_auto_hide()
                continue
            # A new key press always wins: cancel any translation that is still running
            if is_busy:
                cancel_translation()
            start_translation(event[1])

        elif kind == "hide":
            if is_busy:
                cancel_translation()  # clicking while "Translating..." cancels it
                print("Translation cancelled.")
            elif is_visible:
                hide_overlay()

        elif kind == "show_last":
            # Draw the last translation again, instantly, without asking the AI
            if is_busy:
                cancel_translation()
            if last_result:
                show_results(*last_result, note="Last translation (not translated again)")
            else:
                show_status("Nothing translated yet", get_monitor())
                schedule_auto_hide()

        elif kind == "show_panel":
            panel.show()

        elif kind == "show_history":
            panel.show("history")

        elif kind == "open_guide":
            webbrowser.open(GUIDE_URL)

        elif kind == "quit":
            panel.stop_tools()
            tray.stop()
            root.destroy()
            return

        # Messages from an old (cancelled) request are ignored
        elif event[1] != request_id:
            continue

        elif kind == "status":
            show_status(event[2], get_monitor())

        elif kind == "early_result":
            remembered_result = (event[2], event[3])
            show_results(event[2], event[3], note="Checking for new text...")

        elif kind == "result":
            is_busy = False
            remembered_result = None
            print_translations(event[2])
            if event[2]:
                last_result = (event[2], event[3])
                history.add(event[2], event[4])  # event[4]: the screenshot, for the pictures
                panel.history_tab.refresh()
            show_results(event[2], event[3])

        elif kind == "error":
            is_busy = False
            print(f"Something went wrong: {event[2]}")
            if remembered_result:
                # Better than nothing: keep the translations we already know on screen
                show_results(*remembered_result, note="Google is busy: only remembered translations are shown")
                remembered_result = None
            else:
                show_status("Error, see the terminal", get_monitor())
                schedule_auto_hide()

    root.after(100, handle_events)


panel = ControlPanel(root, settings, history, on_settings_saved, unregister_hotkeys, register_hotkeys,
                     on_tool_finished, hide_panel)
tray = TrayIcon(on_open=on_panel_key, on_history=open_history, on_guide=open_guide, on_quit=quit_app)
tray.start()

register_hotkeys()
mouse.on_click(on_mouse_click)
mouse.on_right_click(on_mouse_click)

print("TFT Translator is running. Use the TFT icon next to the clock to open it or quit.")
print_key_help()

root.after(100, handle_events)
root.mainloop()
print("Bye!")
