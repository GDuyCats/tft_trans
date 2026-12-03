import threading

import pystray
from PIL import Image, ImageDraw, ImageFont

ICON_BACKGROUND = "#1565c0"
ICON_TEXT = "#ffffff"


# Draw the app icon: a blue rounded square with "TFT" in white.
# Used for the tray icon and for the control panel window.
def create_icon_image(size=64):
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))  # transparent corners
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 5, fill=ICON_BACKGROUND)
    try:
        font = ImageFont.truetype("arialbd.ttf", size * 3 // 8)  # Arial Bold, on every Windows PC
    except OSError:
        font = ImageFont.load_default()
    draw.text((size / 2, size / 2), "TFT", fill=ICON_TEXT, font=font, anchor="mm")
    return image


# The small icon next to the clock (system tray), so the app can always be found again.
# Left click opens the control panel; right click shows a menu.
# pystray runs the icon in its own thread, so every action only sends a message
# to the main thread (through the callbacks), like the hotkeys do.
class TrayIcon:
    def __init__(self, on_open, on_history, on_guide, on_quit):
        menu = pystray.Menu(
            pystray.MenuItem("Open control panel", lambda: on_open(), default=True),  # default = left click
            pystray.MenuItem("Translation history", lambda: on_history()),
            pystray.MenuItem("User guide", lambda: on_guide()),
            pystray.MenuItem("Quit", lambda: on_quit()),
        )
        self.icon = pystray.Icon("tft_translator", create_icon_image(), "TFT Translator", menu)

    def start(self):
        threading.Thread(target=self.icon.run, daemon=True).start()

    # Show a small notification bubble next to the icon
    def notify(self, message):
        try:
            self.icon.notify(message, "TFT Translator")
        except Exception:  # notifications are not supported everywhere
            print(message)

    def stop(self):
        self.icon.stop()
