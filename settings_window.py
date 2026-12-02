import tkinter as tk
from tkinter import ttk

from settings import DEFAULT_SETTINGS, GAME_KEYS, KEY_ACTIONS, keysym_to_key

LANGUAGE_OPTIONS = {"Vietnamese": "vi", "English": "en"}
PANEL_OPTIONS = {"Right": "right", "Left": "left"}
HEADER_FONT = ("Segoe UI", 11, "bold")
ERROR_COLOR = "#c62828"
INFO_COLOR = "#1565c0"
WARNING_COLOR = "#e65100"


# Find the display name of a value, e.g. "vi" -> "Vietnamese"
def name_for(options, value):
    for name, option_value in options.items():
        if option_value == value:
            return name
    return list(options)[0]


# A small window where the user changes keys and other settings.
# Nothing is saved until the user clicks Save.
class SettingsWindow:
    def __init__(self, root, current_settings, on_save, on_close):
        self.on_save = on_save  # called with the new settings when the user clicks Save
        self.on_close = on_close  # called when the window is closed without saving
        self.settings = dict(current_settings)  # an edited copy
        self.waiting_for_key = None  # the action that is waiting for a key press

        self.window = tk.Toplevel(root)
        self.window.title("TFT Translator - Settings")
        self.window.attributes("-topmost", True)  # stay above the game
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)  # the X button
        self.window.bind("<KeyPress>", self.on_key_press)

        frame = tk.Frame(self.window, padx=16, pady=12)
        frame.pack()
        row = 0

        # --- Keys ---
        tk.Label(frame, text="Keys", font=HEADER_FONT).grid(row=row, column=0, sticky="w", pady=(0, 6))
        row += 1
        self.key_buttons = {}
        for action, label in KEY_ACTIONS.items():
            tk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=2)
            button = tk.Button(frame, width=14, command=lambda a=action: self.start_key_capture(a))
            button.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
            self.key_buttons[action] = button
            row += 1

        # --- Translation ---
        tk.Label(frame, text="Translation", font=HEADER_FONT).grid(row=row, column=0, sticky="w", pady=(12, 6))
        row += 1

        tk.Label(frame, text="Language").grid(row=row, column=0, sticky="w", pady=2)
        self.language_var = tk.StringVar()
        ttk.Combobox(frame, textvariable=self.language_var, values=list(LANGUAGE_OPTIONS),
                     state="readonly", width=14).grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
        row += 1

        tk.Label(frame, text="Auto-hide after (seconds)").grid(row=row, column=0, sticky="w", pady=2)
        self.auto_hide_var = tk.StringVar()
        tk.Spinbox(frame, from_=5, to=120, textvariable=self.auto_hide_var,
                   width=6).grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
        row += 1

        self.in_place_var = tk.BooleanVar()
        tk.Checkbutton(frame, text="Show descriptions under the name (not in the side panel)",
                       variable=self.in_place_var).grid(row=row, column=0, columnspan=2, sticky="w", pady=2)
        row += 1

        tk.Label(frame, text="Side panel position").grid(row=row, column=0, sticky="w", pady=2)
        self.panel_var = tk.StringVar()
        ttk.Combobox(frame, textvariable=self.panel_var, values=list(PANEL_OPTIONS),
                     state="readonly", width=14).grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
        row += 1

        # --- Message line (errors, warnings, hints) ---
        self.message = tk.Label(frame, text="", wraplength=340, justify="left")
        self.message.grid(row=row, column=0, columnspan=2, sticky="w", pady=(10, 0))
        row += 1

        # --- Buttons ---
        buttons = tk.Frame(frame)
        buttons.grid(row=row, column=0, columnspan=2, sticky="e", pady=(12, 0))
        tk.Button(buttons, text="Reset to defaults", command=self.reset_to_defaults).pack(side="left", padx=4)
        tk.Button(buttons, text="Cancel", width=8, command=self.cancel).pack(side="left", padx=4)
        tk.Button(buttons, text="Save", width=8, command=self.save).pack(side="left", padx=4)

        self.fill_fields()
        self.window.focus_force()

    # Put the values from self.settings into the fields
    def fill_fields(self):
        self.language_var.set(name_for(LANGUAGE_OPTIONS, self.settings["language"]))
        self.auto_hide_var.set(str(self.settings["auto_hide_seconds"]))
        self.in_place_var.set(self.settings["description_in_place"])
        self.panel_var.set(name_for(PANEL_OPTIONS, self.settings["panel_side"]))
        self.refresh_key_buttons()

    def refresh_key_buttons(self):
        for action, button in self.key_buttons.items():
            if action == self.waiting_for_key:
                button.config(text="Press a key...")
            else:
                button.config(text=self.settings[action].upper())

    def show_message(self, text, color=ERROR_COLOR):
        self.message.config(text=text, fg=color)

    def start_key_capture(self, action):
        self.waiting_for_key = action
        self.refresh_key_buttons()
        self.show_message("Press the new key now (Esc to cancel).", INFO_COLOR)
        self.window.focus_force()

    # Runs for every key pressed while the settings window is focused
    def on_key_press(self, event):
        if self.waiting_for_key is None:
            return None

        if event.keysym == "Escape":
            self.waiting_for_key = None
            self.refresh_key_buttons()
            self.show_message("")
            return "break"

        key = keysym_to_key(event.keysym)
        if key is None:
            self.show_message(f"'{event.keysym}' is not supported. Use F1-F12, a letter, a digit, "
                              "Page Up/Down, Home, End, Insert or Delete.")
            return "break"

        self.settings[self.waiting_for_key] = key
        self.waiting_for_key = None
        self.refresh_key_buttons()
        if key in GAME_KEYS:
            self.show_message(f"Warning: '{key.upper()}' is also the TFT key for {GAME_KEYS[key]}. "
                              "Pressing it will do both.", WARNING_COLOR)
        else:
            self.show_message("")
        return "break"  # stop the key from doing anything else (e.g. pressing a button)

    def reset_to_defaults(self):
        self.settings = dict(DEFAULT_SETTINGS)
        self.waiting_for_key = None
        self.fill_fields()
        self.show_message("Default settings restored. Click Save to keep them.", INFO_COLOR)

    # Check the fields; return an error message, or None if everything is fine
    def validate(self):
        keys = [self.settings[action] for action in KEY_ACTIONS]
        if len(set(keys)) != len(keys):
            return "Two actions use the same key. Please choose different keys."
        try:
            seconds = int(self.auto_hide_var.get())
        except ValueError:
            return "Auto-hide must be a whole number of seconds."
        if not 5 <= seconds <= 120:
            return "Auto-hide must be between 5 and 120 seconds."
        return None

    def save(self):
        error = self.validate()
        if error:
            self.show_message(error)
            return
        self.settings["language"] = LANGUAGE_OPTIONS[self.language_var.get()]
        self.settings["auto_hide_seconds"] = int(self.auto_hide_var.get())
        self.settings["description_in_place"] = self.in_place_var.get()
        self.settings["panel_side"] = PANEL_OPTIONS[self.panel_var.get()]
        self.window.destroy()
        self.on_save(self.settings)

    def cancel(self):
        self.window.destroy()
        self.on_close()

    def lift(self):
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()
