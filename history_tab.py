import os
import time
import tkinter as tk

from PIL import Image, ImageTk

HEADER_FONT = ("Segoe UI", 11, "bold")


# The "History" tab of the control panel: everything translated before, newest first.
# Click an entry to read its translation again, without asking the AI.
class HistoryTab:
    def __init__(self, parent, history):
        self.history = history
        self.shown = []  # the entries in the list, in the same order
        self.picture = None  # the picture on screen (kept here, or tkinter forgets it)

        self.frame = tk.Frame(parent, padx=12, pady=12)

        top = tk.Frame(self.frame)
        top.pack(fill="x")
        tk.Label(top, text="Search").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self.refresh())  # filter while typing
        tk.Entry(top, textvariable=self.search_var, width=30).pack(side="left", padx=(6, 0))
        tk.Button(top, text="Clear history", command=self.clear).pack(side="right")

        body = tk.Frame(self.frame)
        body.pack(fill="both", expand=True, pady=(8, 0))

        scrollbar = tk.Scrollbar(body)
        scrollbar.pack(side="left", fill="y")
        self.list = tk.Listbox(body, width=34, height=20, activestyle="none",
                               yscrollcommand=scrollbar.set, exportselection=False)
        self.list.pack(side="left", fill="y")
        scrollbar.config(command=self.list.yview)
        self.list.bind("<<ListboxSelect>>", lambda event: self.show_selected())

        self.details = tk.Text(body, width=60, height=20, wrap="word", state="disabled",
                               font=("Segoe UI", 10), padx=8, pady=6)
        self.details.tag_config("title", font=HEADER_FONT)
        self.details.pack(side="left", fill="both", expand=True, padx=(8, 0))

        self.refresh()

    # Fill the list again (after a new translation, or when the search text changes)
    def refresh(self):
        self.shown = self.history.search(self.search_var.get())
        self.list.delete(0, "end")
        for entry in self.shown:
            clock = time.strftime("%H:%M", time.localtime(entry["time"]))
            self.list.insert("end", f"{clock}  {entry['translated_name']}")
        if self.shown:
            self.list.selection_set(0)
        self.show_selected()

    def show_selected(self):
        selection = self.list.curselection()
        self.details.config(state="normal")
        self.details.delete("1.0", "end")
        if selection:
            entry = self.shown[selection[0]]
            self.insert_picture(entry)
            self.details.insert("end", entry["translated_name"] + "\n", "title")
            if entry["english_name"] and entry["english_name"] != entry["translated_name"]:
                self.details.insert("end", f"English: {entry['english_name']}\n")
            self.details.insert("end", f"Original: {entry['original']}   ({entry['type']})\n")
            when = time.strftime("%d/%m %H:%M", time.localtime(entry["time"]))
            self.details.insert("end", f"Translated: {when}\n\n")
            self.details.insert("end", entry["description"] or "(no description)")
        elif not self.history.entries:
            self.details.insert("end", "Nothing translated yet.")
        self.details.config(state="disabled")

    # The original card/tooltip, cut out of the screenshot, above the translation
    def insert_picture(self, entry):
        path = self.history.picture_path(entry)
        if not path or not os.path.exists(path):
            return
        try:
            self.picture = ImageTk.PhotoImage(Image.open(path))
        except OSError:
            return  # damaged file: just show the text
        self.details.image_create("end", image=self.picture)
        self.details.insert("end", "\n\n")

    def clear(self):
        self.history.clear()
        self.refresh()
