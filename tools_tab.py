import os
import queue
import subprocess
import sys
import threading
import tkinter as tk

# The folder of the app, so the tools find their files wherever the app is started from
APP_FOLDER = os.path.dirname(os.path.abspath(__file__))

# Developer tools: name -> (button text, arguments for Python)
TOOLS = {
    "build_data": ("Update game data", ["build_game_data.py"]),
    "tests": ("Run tests", ["-m", "pytest", "-v"]),
    "eval": ("Run evaluation", ["evaluate.py"]),
}

SUCCESS_COLOR = "#2e7d32"
ERROR_COLOR = "#c62828"
INFO_COLOR = "#1565c0"


# The "Tools" tab of the control panel: runs a developer tool with the app's own Python
# and shows its output in a text box, so no extra terminal window is needed.
# Only one tool runs at a time.
class ToolsTab:
    def __init__(self, parent, on_tool_finished):
        self.on_tool_finished = on_tool_finished  # called with (tool name, success) at the end
        self.running_tool = None  # name of the tool that is running, or None
        self.process = None
        self.output = queue.Queue()  # lines from the reading thread to the window

        self.frame = tk.Frame(parent, padx=12, pady=12)

        buttons = tk.Frame(self.frame)
        buttons.pack(fill="x")
        self.buttons = {}
        for name, (text, _) in TOOLS.items():
            button = tk.Button(buttons, text=text, command=lambda n=name: self.run(n))
            button.pack(side="left", padx=(0, 6))
            self.buttons[name] = button
        tk.Button(buttons, text="Clear", command=self.clear).pack(side="right")

        self.status = tk.Label(self.frame, text="Pick a tool to run.", anchor="w", fg=INFO_COLOR)
        self.status.pack(fill="x", pady=(8, 4))

        text_frame = tk.Frame(self.frame)
        text_frame.pack(fill="both", expand=True)
        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")
        self.text = tk.Text(text_frame, width=90, height=20, font=("Consolas", 9),
                            state="disabled", wrap="word", yscrollcommand=scrollbar.set)
        self.text.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.text.yview)

        self.frame.after(100, self.show_new_output)

    def run(self, name):
        if self.running_tool is not None:
            return
        text, arguments = TOOLS[name]
        self.running_tool = name
        for button in self.buttons.values():
            button.config(state="disabled")
        self.status.config(text=f"{text}: running...", fg=INFO_COLOR)
        self.add_line(f"===== {text} =====")

        environment = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # do not open a terminal (Windows)
        try:
            self.process = subprocess.Popen(
                [sys.executable, *arguments], cwd=APP_FOLDER, env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=no_window,
            )
        except OSError as error:
            self.output.put(("line", f"Could not start: {error}"))
            self.output.put(("done", -1))
            return
        threading.Thread(target=self.read_output, args=(self.process,), daemon=True).start()

    # Runs in a separate thread: reading waits for the tool, so it must not block the window
    def read_output(self, process):
        for raw_line in process.stdout:
            self.output.put(("line", raw_line.decode("utf-8", errors="replace").rstrip()))
        self.output.put(("done", process.wait()))

    # Runs on the main thread every 100 ms and copies new lines into the text box
    def show_new_output(self):
        while not self.output.empty():
            kind, value = self.output.get()
            if kind == "line":
                self.add_line(value)
            else:
                self.finish(value)
        self.frame.after(100, self.show_new_output)

    def finish(self, exit_code):
        name = self.running_tool
        text = TOOLS[name][0]
        success = exit_code == 0
        if success:
            self.status.config(text=f"{text}: finished.", fg=SUCCESS_COLOR)
        else:
            self.status.config(text=f"{text}: failed (exit code {exit_code}), see the output.", fg=ERROR_COLOR)
        self.add_line("")
        self.running_tool = None
        self.process = None
        for button in self.buttons.values():
            button.config(state="normal")
        self.on_tool_finished(name, success)

    def add_line(self, line):
        self.text.config(state="normal")
        self.text.insert("end", line + "\n")
        self.text.see("end")
        self.text.config(state="disabled")

    def clear(self):
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.config(state="disabled")

    # Stop the running tool (used when the app quits)
    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
