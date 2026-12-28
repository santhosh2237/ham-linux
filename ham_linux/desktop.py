import os
import queue
import threading
import tkinter as tk
import importlib.util
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .actions import execute
from .config import load_settings, save_settings
from .planner import PROVIDER_PRESETS, plan


def _migrate_provider_settings(settings: dict[str, str]) -> dict[str, str]:
    """Fill in provider defaults for settings written by older Ham versions."""
    migrated = dict(settings)
    provider = migrated.get("provider", "")
    base = migrated.get("api_base", "") or os.getenv("HAM_API_BASE", "")
    model = migrated.get("model", "") or os.getenv("HAM_MODEL", "")
    key = migrated.get("api_key", "")

    if not provider:
        ollama_base = PROVIDER_PRESETS["Ollama"][0]
        if (key or os.getenv("OPENAI_API_KEY")) and (
            not base or base == ollama_base
        ):
            provider = "OpenAI"
        elif not base or base == ollama_base:
            provider = "Ollama"
        else:
            provider = "Custom"

    if provider in PROVIDER_PRESETS:
        default_base, default_model = PROVIDER_PRESETS[provider]
        if not provider == "Ollama" and base == PROVIDER_PRESETS["Ollama"][0]:
            base = default_base
        if not base:
            base = default_base
        if not model or (provider != "Ollama" and model == PROVIDER_PRESETS["Ollama"][1]):
            model = default_model
    elif provider:
        provider = "Custom"

    migrated["provider"] = provider
    migrated["api_base"] = base
    migrated["model"] = model
    if key:
        migrated["api_key"] = key
    else:
        migrated.pop("api_key", None)
    return migrated


class HamWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Ham")
        self.geometry("800x800")
        self.minsize(680, 650)
        self.configure(padx=22, pady=18, background="#f5f6fa")
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        loaded_settings = load_settings()
        self.settings = _migrate_provider_settings(loaded_settings)
        if self.settings != loaded_settings:
            save_settings(self.settings)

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
        self.provider_hint = ttk.Label(
            settings_frame,
            text="",
            style="Hint.TLabel",
        )
        self.provider_hint.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))

        ttk.Label(settings_frame, text="Provider").grid(row=1, column=0, sticky="w", pady=3)
        provider_value = self.settings["provider"]
        if provider_value == "Custom":
            provider_value = "Custom OpenAI-compatible"
        self.provider = tk.StringVar(value=provider_value)
        self.provider_select = ttk.Combobox(
            settings_frame,
            textvariable=self.provider,
            values=("Ollama", "OpenAI", "OpenRouter", "Custom OpenAI-compatible"),
            state="readonly",
        )
        self.provider_select.grid(row=1, column=1, sticky="ew", pady=3)
        self.provider_select.bind("<<ComboboxSelected>>", self._provider_selected)

        ttk.Label(settings_frame, text="API address").grid(row=2, column=0, sticky="w", pady=3)
        self.api_base = ttk.Entry(settings_frame)
        self.api_base.insert(0, self.settings.get("api_base", ""))
        self.api_base.grid(row=2, column=1, sticky="ew", pady=3)

        ttk.Label(settings_frame, text="Model").grid(row=3, column=0, sticky="w", pady=3)
        self.model = ttk.Entry(settings_frame)
        self.model.insert(0, self.settings.get("model", ""))
        self.model.grid(row=3, column=1, sticky="ew", pady=3)

        ttk.Label(settings_frame, text="API key (optional)").grid(row=4, column=0, sticky="w", pady=3)
        self.api_key = ttk.Entry(settings_frame, show="•")
        self.api_key.grid(row=4, column=1, sticky="ew", pady=3)
        self.clear_key = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            settings_frame,
            text="Clear saved key",
            variable=self.clear_key,
        ).grid(row=5, column=1, sticky="w")
        ttk.Button(settings_frame, text="Save settings", command=self.save).grid(
            row=6, column=1, sticky="e", pady=(8, 0)
        )

        ttk.Separator(settings_frame, orient="horizontal").grid(
            row=7, column=0, columnspan=3, sticky="ew", pady=(10, 8)
        )
        ttk.Label(settings_frame, text="Voice model folder").grid(row=8, column=0, sticky="w", pady=3)
        self.voice_model = ttk.Entry(settings_frame)
        voice_model = self.settings.get("voice_model", "")
        if not voice_model:
            voice_model = str(self._default_voice_model_path())
        self.voice_model.insert(0, voice_model)
        self.voice_model.grid(row=8, column=1, sticky="ew", pady=3)
        ttk.Button(settings_frame, text="Browse…", command=self._browse_voice_model).grid(
            row=8, column=2, sticky="e", padx=(6, 0)
        )
        settings_frame.columnconfigure(1, weight=1)
        self._update_provider_hint()

        self._append("Welcome to Ham. Configure your AI provider below, then enter a request.")
        self.after(100, self._drain_events)

    def _provider_selected(self, _event=None) -> None:
        selected = self.provider.get()
        if selected in PROVIDER_PRESETS:
            base, model = PROVIDER_PRESETS[selected]
            self.api_base.delete(0, "end")
            self.api_base.insert(0, base)
            self.model.delete(0, "end")
            self.model.insert(0, model)
        elif selected == "Custom OpenAI-compatible":
            self.api_base.delete(0, "end")
            self.model.delete(0, "end")
        self._update_provider_hint()

    def _update_provider_hint(self) -> None:
        provider = self.provider.get()
        if provider == "Ollama":
            text = "Ollama runs locally and does not use an API key."
        elif provider == "OpenAI":
            text = "Uses OpenAI's hosted API."
        elif provider == "OpenRouter":
            text = "Uses OpenRouter's hosted API."
        else:
            text = (
                "Custom providers require an OpenAI-compatible API URL and model name. "
                "Compatibility is not guaranteed."
            )
        self.provider_hint.configure(text=text)

    def _default_voice_model_path(self) -> Path:
        from_env = os.getenv("HAM_VOSK_MODEL")
        if from_env:
            return Path(os.path.expanduser(from_env))
        from .voice import default_model_path

        return default_model_path()

    def _browse_voice_model(self) -> None:
        current = self.voice_model.get().strip()
        initial = current if current else str(self._default_voice_model_path())
        folder = filedialog.askdirectory(
            title="Choose a Vosk model folder",
            initialdir=initial if Path(initial).exists() else str(Path(initial).parent),
        )
        if folder:
            self.voice_model.delete(0, "end")
            self.voice_model.insert(0, folder)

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
                    status = str(value)
                    if status.startswith("Downloading"):
                        self._set_busy(True, status)
                    else:
                        self._set_busy(False, status)
                elif kind == "voice_model":
                    model_path = str(value)
                    self.voice_model.delete(0, "end")
                    self.voice_model.insert(0, model_path)
                    settings = dict(self.settings)
                    settings["voice_model"] = model_path
                    try:
                        save_settings(settings)
                        self.settings = settings
                    except RuntimeError as error:
                        self._append(f"Could not save voice model folder: {error}")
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
        missing = [
            name
            for name in ("vosk", "sounddevice")
            if importlib.util.find_spec(name) is None
        ]
        if missing:
            self.events.put((
                "error",
                "Voice support is missing. Install the optional packages 'vosk' and "
                "'sounddevice' before using Listen.",
            ))
            return

        model_text = self.voice_model.get().strip()
        model_path = str(Path(os.path.expanduser(model_text))) if model_text else str(
            self._default_voice_model_path()
        )
        model_directory = Path(model_path)
        if not model_directory.is_dir():
            accepted = messagebox.askyesno(
                "Download voice model?",
                "A small English Vosk speech model (about 40 MB) is not installed. "
                "Download it from alphacephei.com over HTTPS? Microphone audio stays on this computer.",
                icon="question",
            )
            if not accepted:
                self.status.set("Voice model download cancelled")
                self._append("Voice model download cancelled. No files or audio were uploaded.")
                return
        else:
            accepted = None

        self._set_busy(True, "Listening for 5 seconds…")
        threading.Thread(
            target=self._listen_worker,
            args=(model_path, accepted is True),
            daemon=True,
        ).start()

    def _listen_worker(self, model_path: str, download_if_missing: bool) -> None:
        try:
            model_directory = Path(model_path)
            if download_if_missing or not model_directory.is_dir():
                from . import voice
                if not hasattr(voice, "download_default_model"):
                    raise RuntimeError(
                        "Automatic voice-model download is not available in this Ham installation."
                    )

                def progress(downloaded: int, total: int | None) -> None:
                    if total:
                        percentage = downloaded * 100 // total
                        status = f"Downloading voice model… {percentage}%"
                    else:
                        megabytes = downloaded // (1024 * 1024)
                        status = f"Downloading voice model… {megabytes} MB"
                    self.events.put(("status", status))

                self.events.put(("status", "Downloading voice model…"))
                downloaded = voice.download_default_model(progress)
                model_directory = Path(downloaded)
                self.events.put(("voice_model", str(model_directory)))

            from .voice import listen_once

            recognized = listen_once(str(model_directory))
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
        except OSError as error:
            if "PortAudio library not found" in str(error):
                self.events.put((
                    "error",
                    "Microphone input needs your Linux distribution's PortAudio runtime "
                    "(often named libportaudio2 or portaudio). Text commands still work.",
                ))
            else:
                self.events.put(("error", error))
        except Exception as error:
            self.events.put(("error", error))

    def save(self) -> None:
        selected = self.provider.get()
        key = self.api_key.get().strip()

        if selected == "Custom OpenAI-compatible":
            provider = "Custom"
        else:
            provider = selected

        if provider == "Ollama" and key:
            provider = "OpenAI"
            base, model = PROVIDER_PRESETS["OpenAI"]
            self.api_base.delete(0, "end")
            self.api_base.insert(0, base)
            self.model.delete(0, "end")
            self.model.insert(0, model)
            self.provider.set("OpenAI")
        else:
            base = self.api_base.get().strip()
            model = self.model.get().strip()

        existing_key = self.settings.get("api_key", "")
        has_key = bool(
            key
            or (existing_key and not self.clear_key.get())
            or os.getenv("OPENAI_API_KEY")
        )
        if not base or not model:
            messagebox.showerror(
                "Provider setup incomplete",
                "Enter both the provider API address and model name.",
            )
            return
        if provider in ("OpenAI", "OpenRouter") and not has_key:
            messagebox.showerror(
                "API key required",
                f"Paste an API key for {provider}, or select Ollama for local use.",
            )
            return

        settings = {
            "provider": provider,
            "api_base": base,
            "model": model,
            "voice_model": self.voice_model.get().strip(),
        }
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
        self.clear_key.set(False)
        self._append("Settings saved.")
        self.status.set("Settings saved")


def run() -> None:
    HamWindow().mainloop()
