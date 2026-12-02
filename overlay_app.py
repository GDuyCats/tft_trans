import ctypes
import queue
import threading
import tkinter as tk

import keyboard
import mouse
import mss
import mss.tools

from settings import KEY_ACTIONS, load_settings, save_settings
from settings_window import SettingsWindow
from translator import translate_image

# User settings (keys, language, ...) live in settings.json and can be changed
# in the settings window, so they are not written here
settings = load_settings()

# Developer settings (AI models and timeouts are in translator.py)
MAX_WAIT_SECONDS = 40  # give up on the whole translation after this long
PANEL_WIDTH = 380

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

# Messages from the keyboard, the mouse and the worker thread to the window (the main thread)
events = queue.Queue()
is_busy = False
is_visible = False
overlay_id = 0  # changes every time the overlay is shown or hidden, used by the auto-hide timer
request_id = 0  # changes for every translation; late answers from old requests are ignored


# ---------- Screenshot and AI ----------

# Take a screenshot of the main monitor; return the PNG bytes and the monitor area
def capture_screen():
    with mss.MSS() as screen:
        monitor = screen.monitors[1]
        shot = screen.grab(monitor)
        return mss.tools.to_png(shot.rgb, shot.size), monitor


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
        image_bytes, monitor = capture_screen()
        status = "Translating tooltip..." if mode == "tooltip" else "Translating screen..."
        events.put(("status", my_request_id, status))
        translations, model = translate_image(image_bytes, mode, settings["language"])
        print(f"Translated with {model}")
        events.put(("result", my_request_id, translations, monitor))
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


def clear_overlay():
    for widget in root.winfo_children():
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


def show_results(translations, monitor):
    clear_overlay()
    if len(translations) == 0:
        show_status("No game text found", monitor)
        root.after(2000, hide_overlay)
        return
    draw_name_labels(translations, monitor)
    if settings["description_in_place"]:
        draw_descriptions_under_names(translations, monitor)
    draw_description_panel(translations, monitor)
    show_overlay(monitor)
    schedule_auto_hide()


# Hide the old overlay first (so it is not in the screenshot), then start translating
def start_translation(mode):
    global is_busy, request_id
    hide_overlay()
    is_busy = True
    request_id += 1
    my_request_id = request_id
    root.update()  # make sure the overlay is really gone before the screenshot
    worker = threading.Thread(target=translation_worker, args=(mode, my_request_id), daemon=True)
    root.after(100, worker.start)

    # Safety net: if the answer never comes, stop waiting so the app does not get stuck
    def give_up_if_still_waiting():
        if is_busy and request_id == my_request_id:
            cancel_translation()
            print(f"Gave up after {MAX_WAIT_SECONDS}s, please try again.")
            show_status("Took too long, press F7/F8 to try again", get_monitor())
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
def on_tooltip_key():
    events.put(("translate", "tooltip"))


def on_screen_key():
    events.put(("translate", "screen"))


def on_mouse_click():
    events.put(("hide",))


def on_quit_key():
    events.put(("quit",))


def on_settings_key():
    events.put(("open_settings",))


# The hotkeys we added, so we can remove exactly these later.
# (keyboard.unhook_all_hotkeys() has a bug in the keyboard library, so we do not use it.)
registered_hotkeys = []


def unregister_hotkeys():
    for hotkey in registered_hotkeys:
        try:
            keyboard.remove_hotkey(hotkey)
        except (KeyError, ValueError):
            pass  # already removed
    registered_hotkeys.clear()


# (Re)connect every key from the settings to its action
def register_hotkeys():
    unregister_hotkeys()
    actions = {
        "tooltip_key": on_tooltip_key,
        "screen_key": on_screen_key,
        "settings_key": on_settings_key,
        "quit_key": on_quit_key,
    }
    for setting_name, action in actions.items():
        try:
            registered_hotkeys.append(keyboard.add_hotkey(settings[setting_name], action))
        except ValueError:
            print(f"Unknown key '{settings[setting_name]}' for {setting_name}, check settings.json")


def print_key_help():
    print("-" * 50)
    for setting_name, label in KEY_ACTIONS.items():
        print(f"{settings[setting_name].upper():>10}: {label}")
    print(f"Click anywhere or wait {settings['auto_hide_seconds']}s to hide the translation")
    print("-" * 50)


# ---------- Settings window ----------

settings_window = None  # the open settings window, or None


def open_settings():
    global settings_window
    if settings_window is not None:
        settings_window.lift()
        return
    if is_busy:
        cancel_translation()
    hide_overlay()
    unregister_hotkeys()  # so pressing a key to bind it does not start a translation
    settings_window = SettingsWindow(root, settings, on_settings_saved, on_settings_closed)


def on_settings_saved(new_settings):
    global settings, settings_window
    settings = new_settings
    save_settings(settings)
    settings_window = None
    register_hotkeys()
    print("Settings saved.")
    print_key_help()


def on_settings_closed():
    global settings_window
    settings_window = None
    register_hotkeys()


# Runs on the main thread every 100 ms and reacts to the messages
def handle_events():
    global is_busy
    while not events.empty():
        event = events.get()
        kind = event[0]

        if kind == "translate":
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

        elif kind == "open_settings":
            open_settings()

        elif kind == "quit":
            root.destroy()
            return

        # Messages from an old (cancelled) request are ignored
        elif event[1] != request_id:
            continue

        elif kind == "status":
            show_status(event[2], get_monitor())

        elif kind == "result":
            is_busy = False
            print_translations(event[2])
            show_results(event[2], event[3])

        elif kind == "error":
            is_busy = False
            print(f"Something went wrong: {event[2]}")
            show_status("Error, see the terminal", get_monitor())
            schedule_auto_hide()

    root.after(100, handle_events)


register_hotkeys()
mouse.on_click(on_mouse_click)
mouse.on_right_click(on_mouse_click)

print("TFT Translator (overlay) is running.")
print_key_help()

root.after(100, handle_events)
root.mainloop()
print("Bye!")
