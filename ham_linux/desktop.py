import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from .actions import execute
from .config import load_settings, save_settings
from .planner import plan


class HamWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Ham")
        self.geometry("760x700")
        self.minsize(620, 560)
        self.configure(padx=22, pady=18, background="#f5f6fa")
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.settings = load_settings()

        style = ttk.Style(self)
        style.configure("Title.TLabel", font=("Sans", 22, "bold"), background="#f5f6fa")
        style.configure("Hint.TLabel", font=("Sans", 10), background="#f5f6fa", foreground="#51576b")
        style.configure("TFrame", background="#f5f6fa")

        ttk.Label(self, text="Ham", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            self,
            text="Your desktop assistant. Type a request, or use your microphone.",
            style="Hint.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        command_frame = ttk.Frame(self)
        command_frame.pack(fill="x")
        self.entry = ttk.Entry(command_frame, font=("Sans", 12))
        self.entry.pack(side="left", fill="x", expand=True, ipady=7)
        self.entry.bind("<Return>", self.submit)
        self.run_button = ttk.Button(command_frame, text="Run", command=self.submit)
        self.run_button.pack(side="left", padx=(8, 0), ipady=4)
        self.voice_button = ttk.Button(command_frame, text="🎙 Listen", command=self.listen)
        self.voice_button.pack(side="left", padx=(8, 0), ipady=4)

        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status, style="Hint.TLabel").pack(anchor="w", pady=(8, 6))
        self.output = tk.Text(
            self,
            height=12,
            wrap="word",
            font=("Sans", 10),
            background="white",
            foreground="#202431",
            relief="flat",
            padx=12,
            pady=10,
            state="disabled",
        )
        self.output.pack(fill="both", expand=True)

        settings_frame = ttk.LabelFrame(self, text="AI setup", padding=12)
        settings_frame.pack(fill="x", pady=(14, 0))
        ttk.Label(
            settings_frame,
            text="Use local Ollama (no key) or an OpenAI-compatible provider.",
            style="Hint.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(settings_frame, text="API address").grid(row=1, column=0, sticky="w", pady=3)
        self.api_base = ttk.Entry(settings_frame)
        self.api_base.insert(0, self.settings.get("api_base", "http://localhost:11434"))
        self.api_base.grid(row=1, column=1, sticky="ew", pady=3)

        ttk.Label(settings_frame, text="Model").grid(row=2, column=0, sticky="w", pady=3)
        self.model = ttk.Entry(settings_frame)
        self.model.insert(0, self.settings.get("model", "llama3.2"))
        self.model.grid(row=2, column=1, sticky="ew", pady=3)

        ttk.Label(settings_frame, text="API key (optional)").grid(row=3, column=0, sticky="w", pady=3)
        self.api_key = ttk.Entry(settings_frame, show="•")
        self.api_key.insert(0, self.settings.get("api_key", ""))
        self.api_key.grid(row=3, column=1, sticky="ew", pady=3)
        self.clear_key = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            settings_frame,
            text="Clear saved key",
            variable=self.clear_key,
        ).grid(row=4, column=1, sticky="w")
        ttk.Button(settings_frame, text="Save settings", command=self.save).grid(
            row=5, column=1, sticky="e", pady=(8, 0)
        )
        settings_frame.columnconfigure(1, weight=1)

        self._append("Welcome to Ham. Configure your AI provider below, then enter a request.")
        self.after(100, self._drain_events)

    def _append(self, message: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", message + "\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def _set_busy(self, busy: bool, message: str) -> None:
        self.run_button.configure(state="disabled" if busy else "normal")
        self.voice_button.configure(state="disabled" if busy else "normal")
        self.status.set(message)

    def _drain_events(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line":
                    self._append(str(value))
                elif kind == "status":
                    self._set_busy(False, str(value))
                elif kind == "error":
                    self._append(f"Error: {value}")
                    self._set_busy(False, "Something went wrong")
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def submit(self, _event=None) -> None:
        command = self.entry.get().strip()
        if not command:
            return
        self.entry.delete(0, "end")
        self._append(f"You: {command}")
        self._set_busy(True, "Thinking…")
        threading.Thread(target=self._run_command, args=(command,), daemon=True).start()

    def _run_command(self, command: str) -> None:
        try:
            actions = plan(command)
            results = execute(actions)
            for result in results:
                label = "Done" if result.ok else "Could not do that"
                self.events.put(("line", f"{label}: {result.message}"))
            self.events.put(("status", "Ready"))
        except Exception as error:
            self.events.put(("error", error))

    def listen(self) -> None:
        model_path = os.getenv(
            "HAM_VOSK_MODEL",
            os.path.expanduser("~/.cache/vosk-model"),
        )
        self._set_busy(True, "Listening for 5 seconds…")
        threading.Thread(target=self._listen_worker, args=(model_path,), daemon=True).start()

    def _listen_worker(self, model_path: str) -> None:
        try:
            from .voice import listen_once

            recognized = listen_once(model_path)
            if not recognized:
                self.events.put(("line", "No speech detected. Try again."))
                self.events.put(("status", "Ready"))
                return
            self.events.put(("line", f"You said: {recognized}"))
            actions = plan(recognized)
            results = execute(actions)
            for result in results:
                label = "Done" if result.ok else "Could not do that"
                self.events.put(("line", f"{label}: {result.message}"))
            self.events.put(("status", "Ready"))
        except ImportError:
            self.events.put((
                "error",
                "Microphone support is not installed. Install Ham's optional voice dependencies "
                "as described in the Voice input section of the setup guide.",
            ))
        except FileNotFoundError:
            self.events.put((
                "error",
                f"Vosk model not found at {model_path}. Download and unpack a model from "
                "https://alphacephei.com/vosk/models, then set HAM_VOSK_MODEL to its folder.",
            ))
        except Exception as error:
            self.events.put(("error", error))

    def save(self) -> None:
        settings = {
            "api_base": self.api_base.get().strip(),
            "model": self.model.get().strip(),
        }
        key = self.api_key.get().strip()
        if key:
            settings["api_key"] = key
        elif not self.clear_key.get() and self.settings.get("api_key"):
            settings["api_key"] = self.settings["api_key"]
        try:
            save_settings(settings)
        except RuntimeError as error:
            messagebox.showerror("Could not save settings", str(error))
            return
        self.settings = settings
        self.api_key.delete(0, "end")
        self.api_key.insert(0, settings.get("api_key", ""))
        self.clear_key.set(False)
        self._append("Settings saved.")
        self.status.set("Settings saved")


def run() -> None:
    HamWindow().mainloop()
