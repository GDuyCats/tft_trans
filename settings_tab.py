import os
import sys
import tkinter as tk
from tkinter import ttk

from game_window import foreground_process_name

from settings import (DEFAULT_SETTINGS, GAME_KEYS, KEY_ACTIONS, MOUSE_ACTIONS, MOUSE_BUTTONS,
                      has_duplicate_mouse_buttons, keysym_to_key)

LANGUAGE_OPTIONS = {"Vietnamese": "vi", "English": "en"}
MOUSE_OPTIONS = {label: button for button, label in MOUSE_BUTTONS.items()}  # label -> button name
DETECT_SECONDS = 5  # time to click on the game window after pressing Detect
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


# The "Settings" tab of the control panel: change keys and other settings.
# Nothing is saved until the user clicks Save.
class SettingsTab:
    def __init__(self, parent, current_settings, on_save, pause_hotkeys, resume_hotkeys):
        self.on_save = on_save  # called with the new settings when the user clicks Save
        # While the user presses a key to bind it, the app's hotkeys must be off,
        # otherwise pressing F7 here would also start a translation
        self.pause_hotkeys = pause_hotkeys
        self.resume_hotkeys = resume_hotkeys
        self.saved_settings = dict(current_settings)  # what is in settings.json
        self.settings = dict(current_settings)  # an edited copy
        self.waiting_for_key = None  # the action that is waiting for a key press

        self.frame = tk.Frame(parent, padx=16, pady=12)
        self.frame.winfo_toplevel().bind("<KeyPress>", self.on_key_press, add="+")

        frame = self.frame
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

        # --- Mouse buttons ---
        tk.Label(frame, text="Mouse buttons", font=HEADER_FONT).grid(row=row, column=0, sticky="w", pady=(12, 6))
        row += 1
        self.mouse_vars = {}
        for action, label in MOUSE_ACTIONS.items():
            tk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=2)
            variable = tk.StringVar()
            ttk.Combobox(frame, textvariable=variable, values=list(MOUSE_OPTIONS),
                         state="readonly", width=26).grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
            self.mouse_vars[action] = variable
            row += 1

        # --- Game window ---
        tk.Label(frame, text="Game window", font=HEADER_FONT).grid(row=row, column=0, sticky="w", pady=(12, 6))
        row += 1
        self.game_label = tk.Label(frame, anchor="w")
        self.game_label.grid(row=row, column=0, sticky="w", pady=2)
        game_buttons = tk.Frame(frame)
        game_buttons.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
        self.detect_button = tk.Button(game_buttons, text="Detect", width=8, command=self.start_detect)
        self.detect_button.pack(side="left")
        tk.Button(game_buttons, text="Clear", width=8, command=self.clear_game).pack(side="left", padx=(6, 0))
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

        self.card_memory_var = tk.BooleanVar()
        tk.Checkbutton(frame, text="Remember translated cards (experimental, can show a wrong card for a moment)",
                       variable=self.card_memory_var).grid(row=row, column=0, columnspan=2, sticky="w", pady=2)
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
        tk.Button(buttons, text="Undo changes", command=self.undo_changes).pack(side="left", padx=4)
        tk.Button(buttons, text="Save", width=8, command=self.save).pack(side="left", padx=4)

        self.fill_fields()

    # Put the values from self.settings into the fields
    def fill_fields(self):
        self.language_var.set(name_for(LANGUAGE_OPTIONS, self.settings["language"]))
        self.auto_hide_var.set(str(self.settings["auto_hide_seconds"]))
        self.in_place_var.set(self.settings["description_in_place"])
        self.card_memory_var.set(self.settings["use_card_memory"])
        self.panel_var.set(name_for(PANEL_OPTIONS, self.settings["panel_side"]))
        for action, variable in self.mouse_vars.items():
            variable.set(name_for(MOUSE_OPTIONS, self.settings[action]))
        self.refresh_game_label()
        self.refresh_key_buttons()

    def refresh_game_label(self):
        game = self.settings["game_process"]
        self.game_label.config(text=f"Translate only in: {game}" if game else "Translate in any window")

    # Detect: wait a few seconds so the user can click on the game, then read which program is in front
    def start_detect(self):
        self.detect_button.config(state="disabled")
        self.count_down(DETECT_SECONDS)

    def count_down(self, seconds):
        if seconds > 0:
            self.show_message(f"Click on the game window now... {seconds}", INFO_COLOR)
            self.frame.after(1000, lambda: self.count_down(seconds - 1))
            return
        self.detect_button.config(state="normal")
        name = foreground_process_name()
        own_program = os.path.basename(sys.executable).lower()
        if name is None:
            self.show_message("Could not read the window in front. Try again.")
        elif name.lower() == own_program:
            self.show_message("That was this app, not the game. Press Detect, then click on the game.")
        else:
            self.settings["game_process"] = name
            self.refresh_game_label()
            self.show_message(f"Detected {name}. Click Save to use it.", INFO_COLOR)
        self.frame.winfo_toplevel().lift()

    def clear_game(self):
        self.settings["game_process"] = ""
        self.refresh_game_label()
        self.show_message("Translation keys will work in any window. Click Save to use it.", INFO_COLOR)

    def refresh_key_buttons(self):
        for action, button in self.key_buttons.items():
            if action == self.waiting_for_key:
                button.config(text="Press a key...")
            else:
                button.config(text=self.settings[action].upper())

    def show_message(self, text, color=ERROR_COLOR):
        self.message.config(text=text, fg=color)

    def start_key_capture(self, action):
        if self.waiting_for_key is None:
            self.pause_hotkeys()
        self.waiting_for_key = action
        self.refresh_key_buttons()
        self.show_message("Press the new key now (Esc to cancel).", INFO_COLOR)
        self.frame.winfo_toplevel().focus_force()

    def stop_key_capture(self):
        if self.waiting_for_key is not None:
            self.waiting_for_key = None
            self.resume_hotkeys()
        self.refresh_key_buttons()

    # Runs for every key pressed while the control panel is focused
    def on_key_press(self, event):
        if self.waiting_for_key is None:
            return None

        if event.keysym == "Escape":
            self.stop_key_capture()
            self.show_message("")
            return "break"

        key = keysym_to_key(event.keysym)
        if key is None:
            self.show_message(f"'{event.keysym}' is not supported. Use F1-F12, a letter, a digit, "
                              "Page Up/Down, Home, End, Insert or Delete.")
            return "break"

        self.settings[self.waiting_for_key] = key
        self.stop_key_capture()
        if key in GAME_KEYS:
            self.show_message(f"Warning: '{key.upper()}' is also the TFT key for {GAME_KEYS[key]}. "
                              "Pressing it will do both.", WARNING_COLOR)
        else:
            self.show_message("")
        return "break"  # stop the key from doing anything else (e.g. pressing a button)

    def reset_to_defaults(self):
        self.stop_key_capture()
        self.settings = dict(DEFAULT_SETTINGS)
        self.fill_fields()
        self.show_message("Default settings restored. Click Save to keep them.", INFO_COLOR)

    # Check the fields; return an error message, or None if everything is fine
    def validate(self):
        keys = [self.settings[action] for action in KEY_ACTIONS]
        if len(set(keys)) != len(keys):
            return "Two actions use the same key. Please choose different keys."
        if has_duplicate_mouse_buttons(self.settings):
            return "Two actions use the same mouse button. Please choose different buttons."
        try:
            seconds = int(self.auto_hide_var.get())
        except ValueError:
            return "Auto-hide must be a whole number of seconds."
        if not 5 <= seconds <= 120:
            return "Auto-hide must be between 5 and 120 seconds."
        return None

    def save(self):
        self.stop_key_capture()
        for action, variable in self.mouse_vars.items():
            self.settings[action] = MOUSE_OPTIONS[variable.get()]
        error = self.validate()
        if error:
            self.show_message(error)
            return
        self.settings["language"] = LANGUAGE_OPTIONS[self.language_var.get()]
        self.settings["auto_hide_seconds"] = int(self.auto_hide_var.get())
        self.settings["description_in_place"] = self.in_place_var.get()
        self.settings["use_card_memory"] = self.card_memory_var.get()
        self.settings["panel_side"] = PANEL_OPTIONS[self.panel_var.get()]
        self.saved_settings = dict(self.settings)
        self.on_save(dict(self.settings))
        self.show_message("Saved. The new settings are used right away.", INFO_COLOR)

    # Throw away the edits that were not saved
    def undo_changes(self):
        self.stop_key_capture()
        self.settings = dict(self.saved_settings)
        self.fill_fields()
        self.show_message("Changes undone.", INFO_COLOR)
