import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from history_tab import HistoryTab
from settings_tab import SettingsTab
from tools_tab import ToolsTab
from tray_icon import create_icon_image

HINT_COLOR = "#1565c0"


# The main window of the app, with "Settings", "History" and "Tools" tabs.
# The overlay itself is a separate, invisible window; this one is a normal window.
# Closing it only hides it: the app keeps running and can be opened again
# from the tray icon or with the panel key.
class ControlPanel:
    def __init__(self, root, settings, history, on_save, pause_hotkeys, resume_hotkeys, on_tool_finished, on_close):
        self.window = tk.Toplevel(root)
        self.window.title("TFT Translator")
        self.window.protocol("WM_DELETE_WINDOW", on_close)  # the X button
        self.icon = ImageTk.PhotoImage(create_icon_image())  # kept in self, or tkinter forgets it
        self.window.iconphoto(False, self.icon)

        # A reminder of the keys, so nobody has to remember them
        self.hint = tk.Label(self.window, fg=HINT_COLOR, anchor="w", justify="left", padx=12, pady=8)
        self.hint.pack(fill="x")
        self.update_hint(settings)

        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True)
        self.notebook = notebook
        self.settings_tab = SettingsTab(notebook, settings, on_save, pause_hotkeys, resume_hotkeys)
        self.history_tab = HistoryTab(notebook, history)
        self.tools_tab = ToolsTab(notebook, on_tool_finished)
        notebook.add(self.settings_tab.frame, text="Settings")
        notebook.add(self.history_tab.frame, text="History")
        notebook.add(self.tools_tab.frame, text="Tools")
        # Switching tabs while waiting for a key press cancels it, so the hotkeys come back
        notebook.bind("<<NotebookTabChanged>>", lambda event: self.settings_tab.stop_key_capture())

    def update_hint(self, settings):
        self.hint.config(text=(
            f"Press {settings['translate_key'].upper()} to translate   •   "
            f"{settings['show_last_key'].upper()} shows the last translation again   •   "
            f"{settings['settings_key'].upper()} shows this window   •   "
            f"{settings['quit_key'].upper()} quits\n"
            "Closing this window keeps the app running: find it again with the TFT icon next to the clock."
        ))

    def hide(self):
        self.window.withdraw()

    # Bring the window to the front, above the game (optionally on the History tab)
    def show(self, tab=None):
        if tab == "history":
            self.notebook.select(self.history_tab.frame)
        self.window.deiconify()
        self.window.attributes("-topmost", True)
        self.window.lift()
        self.window.focus_force()
        # Only on top for a moment, so it does not keep covering the game afterwards
        self.window.after(300, lambda: self.window.attributes("-topmost", False))

    def running_tool(self):
        return self.tools_tab.running_tool

    def stop_tools(self):
        self.tools_tab.stop()
