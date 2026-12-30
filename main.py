import json
import math
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import Optional

import customtkinter as ctk
import psutil
import pyttsx3
import requests
import sounddevice as sd
from PIL import Image
from pynput.keyboard import Controller, Key
from vosk import KaldiRecognizer, Model


APP_NAME = "JarvisXD"
APP_VERSION = "1.0"
STUDIO = "Breakfast Studio"
ACCENT = "#06B6D4"
ACCENT_LIGHT = "#38BDF8"
OBSIDIAN = "#070B14"
CARD = "#0F172A"
BORDER = "#1E3A5F"
ICE = "#F8FAFC"
STEEL = "#94A3B8"
LIGHT_BG = "#F5F7FA"
LIGHT_CARD = "#FFFFFF"
SYSTEM_PROMPT = (
    "You are JarvisXD by Breakfast Studio, a sharp, witty J.A.R.V.I.S.-style "
    "AI assistant. Reply clearly in 1 to 2 short sentences without markdown."
)


def app_path(relative: str) -> Path:
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return Path(base) / relative


def parse_version(value: str) -> tuple[int, ...]:
    parts = []
    for item in value.replace("-", ".").split("."):
        try:
            parts.append(int(item))
        except ValueError:
            break
    return tuple(parts or [0])


class JarvisXD(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.title(f"{APP_NAME} • {STUDIO}")
        self.geometry("1180x760")
        self.minsize(980, 660)
        self.configure(fg_color=OBSIDIAN)

        self.light_mode = False
        self.mic_active = False
        self.speaking = False
        self.listening_volume = 0.0
        self.status = "STANDBY"
        self.mode = "AI Chat"
        self.tts_enabled = ctk.BooleanVar(value=True)
        self.auto_type = ctk.BooleanVar(value=False)
        self.light_var = ctk.BooleanVar(value=False)
        self.stream = None
        self.recognizer = None
        self.model = None
        self.audio_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self.pending_speech = []
        self.keyboard = Controller()
        self.quick_target = self.find_promptxd()
        self.quick_target_label = ctk.StringVar(
            value=Path(self.quick_target).name if self.quick_target else "PromptXD"
        )
        self.telemetry_enabled = False
        self.telemetry_path: Optional[Path] = None
        self.telemetry_lock = threading.Lock()
        self.last_text = ""
        self.mini_window = None
        self.mini_status = None

        self._build_ui()
        self._bind_shortcuts()
        self._scan_telemetry()
        self._animate_reactor()
        self._start_audio_engine()
        self._refresh_telemetry()
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(
            self, width=270, fg_color=CARD, corner_radius=0,
            border_width=0
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        logo_path = app_path("logo.png")
        logo_img = ctk.CTkImage(
            light_image=Image.open(logo_path),
            dark_image=Image.open(logo_path),
            size=(88, 88),
        )
        ctk.CTkLabel(self.sidebar, text="", image=logo_img).pack(pady=(22, 4))
        ctk.CTkLabel(
            self.sidebar, text="JARVISXD", font=("Segoe UI", 22, "bold"),
            text_color=ICE
        ).pack()
        ctk.CTkLabel(
            self.sidebar, text="Breakfast Studio • J.A.R.V.I.S. OS",
            font=("Segoe UI", 11), text_color=STEEL
        ).pack(pady=(2, 18))

        ctk.CTkLabel(
            self.sidebar, text="CONTROL MODE", font=("Segoe UI", 11, "bold"),
            text_color=STEEL
        ).pack(anchor="w", padx=20)
        self.mode_seg = ctk.CTkSegmentedButton(
            self.sidebar, values=["🤖 JarvisXD AI Chat", "🎙️ Voice Typing"],
            command=self._change_mode, fg_color=OBSIDIAN,
            selected_color=ACCENT, selected_hover_color=ACCENT_LIGHT,
            unselected_color=CARD, unselected_hover_color=BORDER,
            text_color=ICE, font=("Segoe UI", 11)
        )
        self.mode_seg.set("🤖 JarvisXD AI Chat")
        self.mode_seg.pack(fill="x", padx=16, pady=(8, 16))

        self.mic_button = ctk.CTkButton(
            self.sidebar, text="🎙️ Activate Mic (F8)", height=48,
            font=("Segoe UI", 13, "bold"), fg_color=ACCENT,
            hover_color=ACCENT_LIGHT, text_color=OBSIDIAN,
            command=self.toggle_mic
        )
        self.mic_button.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkSwitch(
            self.sidebar, text="🔊 Spoken Voice Replies",
            variable=self.tts_enabled, progress_color=ACCENT,
            button_color=ACCENT_LIGHT, font=("Segoe UI", 12),
            text_color=ICE
        ).pack(anchor="w", padx=20, pady=7)
        ctk.CTkSwitch(
            self.sidebar, text="⌨️ Auto-Type Into Active Window",
            variable=self.auto_type, progress_color=ACCENT,
            button_color=ACCENT_LIGHT, font=("Segoe UI", 12),
            text_color=ICE
        ).pack(anchor="w", padx=20, pady=7)
        ctk.CTkSwitch(
            self.sidebar, text="☀️ Stark Lab Light Mode",
            variable=self.light_var, command=self._toggle_light,
            progress_color=ACCENT, button_color=ACCENT_LIGHT,
            font=("Segoe UI", 12), text_color=ICE
        ).pack(anchor="w", padx=20, pady=7)

        ctk.CTkLabel(
            self.sidebar, text="QUICK-TARGET APP", font=("Segoe UI", 11, "bold"),
            text_color=STEEL
        ).pack(anchor="w", padx=20, pady=(18, 4))
        target_frame = ctk.CTkFrame(self.sidebar, fg_color=OBSIDIAN, corner_radius=10)
        target_frame.pack(fill="x", padx=16)
        ctk.CTkLabel(
            target_frame, textvariable=self.quick_target_label,
            text_color=ICE, font=("Segoe UI", 11)
        ).pack(side="left", padx=(10, 4), pady=8)
        ctk.CTkButton(
            target_frame, text="Choose", width=66, height=28,
            fg_color=BORDER, hover_color=ACCENT,
            command=self._choose_target
        ).pack(side="right", padx=6)

        ctk.CTkButton(
            self.sidebar, text="📌 Pin Mini HUD Pill", height=38,
            fg_color="transparent", border_width=1, border_color=ACCENT,
            hover_color=BORDER, text_color=ACCENT,
            command=self._pin_mini
        ).pack(fill="x", padx=16, pady=(18, 4))
        ctk.CTkButton(
            self.sidebar, text="🔄 Re-Scan PC", height=36,
            fg_color="transparent", border_width=1, border_color=BORDER,
            hover_color=CARD, text_color=STEEL,
            command=self._scan_telemetry
        ).pack(fill="x", padx=16, pady=(4, 0))

        ctk.CTkLabel(
            self.sidebar,
            text=f"{STUDIO} • {APP_NAME} v{APP_VERSION}",
            font=("Segoe UI", 10), text_color=STEEL
        ).pack(side="bottom", pady=16)

        self.main = ctk.CTkFrame(self, fg_color=OBSIDIAN, corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(2, weight=1)

        self.hero = ctk.CTkFrame(
            self.main, fg_color=CARD, corner_radius=14,
            border_width=1, border_color=BORDER
        )
        self.hero.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        self.hero.grid_columnconfigure(1, weight=1)

        self.reactor = ctk.CTkCanvas(
            self.hero, width=160, height=160, bg=CARD, highlightthickness=0
        )
        self.reactor.grid(row=0, column=0, rowspan=2, padx=(14, 8), pady=8)
        status = ctk.CTkFrame(self.hero, fg_color="transparent")
        status.grid(row=0, column=1, sticky="nsew", padx=12, pady=(18, 4))
        ctk.CTkLabel(
            status, text="JARVISXD NEURAL LINK",
            font=("Segoe UI", 11, "bold"), text_color=ACCENT
        ).pack(anchor="w")
        self.status_label = ctk.CTkLabel(
            status, text="ONLINE • STANDBY",
            font=("Segoe UI", 22, "bold"), text_color=ICE
        )
        self.status_label.pack(anchor="w", pady=(4, 2))
        self.status_sub = ctk.CTkLabel(
            status, text="Calm voice wake • Offline Vosk ear • Keyless AI",
            font=("Segoe UI", 11), text_color=STEEL
        )
        self.status_sub.pack(anchor="w")

        self.telemetry_card = ctk.CTkFrame(
            self.hero, fg_color=OBSIDIAN, corner_radius=12,
            border_width=1, border_color=BORDER
        )
        self.telemetry_card.grid(row=1, column=1, sticky="ew", padx=12, pady=(4, 14))
        self.telemetry_card.grid_columnconfigure((0, 1, 2), weight=1)
        self._build_telemetry_card()

        self.chat_card = ctk.CTkFrame(
            self.main, fg_color=CARD, corner_radius=14,
            border_width=1, border_color=BORDER
        )
        self.chat_card.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 10))
        self.chat_card.grid_rowconfigure(1, weight=1)
        self.chat_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.chat_card, text="NEURAL CONVERSATION",
            font=("Segoe UI", 11, "bold"), text_color=STEEL
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self.chat_log = ctk.CTkTextbox(
            self.chat_card, fg_color=OBSIDIAN, text_color=ICE,
            font=("Segoe UI", 13), corner_radius=10,
            border_width=1, border_color=BORDER
        )
        self.chat_log.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.chat_log.insert("1.0", "JarvisXD: Systems online. Awaiting your command.\n")
        self.chat_log.configure(state="disabled")

        ctk.CTkFrame(self.main, fg_color=OBSIDIAN, height=1).grid(
            row=2, column=0, sticky="ew", padx=18
        )
        self.bottom_status = ctk.CTkLabel(
            self.main, text="OFFLINE EAR: READY  •  AI: KEYLESS ONLINE LINK",
            font=("Segoe UI", 10), text_color=STEEL
        )
        self.bottom_status.grid(row=3, column=0, sticky="w", padx=18, pady=(4, 12))

    def _build_telemetry_card(self) -> None:
        for widget in self.telemetry_card.winfo_children():
            widget.destroy()
        if not self.telemetry_enabled:
            ctk.CTkLabel(
                self.telemetry_card,
                text="🔒 Telemetry HUD Locked — Install or update PromptXD (v3.0+) "
                     "by Breakfast Studio to unlock live PC diagnostics",
                wraplength=560, justify="left", text_color=STEEL,
                font=("Segoe UI", 11)
            ).pack(padx=14, pady=12)
            return

        self.cpu_label = ctk.CTkLabel(
            self.telemetry_card, text="CPU  --%", font=("Segoe UI", 11, "bold"),
            text_color=ACCENT
        )
        self.ram_label = ctk.CTkLabel(
            self.telemetry_card, text="RAM  --%", font=("Segoe UI", 11, "bold"),
            text_color=ACCENT
        )
        self.disk_label = ctk.CTkLabel(
            self.telemetry_card, text="C: Drive  --%", font=("Segoe UI", 11, "bold"),
            text_color=ACCENT
        )
        self.health_label = ctk.CTkLabel(
            self.telemetry_card, text="PC Health  --",
            font=("Segoe UI", 11, "bold"), text_color=ACCENT
        )
        for index, label in enumerate(
            (self.cpu_label, self.ram_label, self.disk_label, self.health_label)
        ):
            label.grid(row=0, column=index, padx=8, pady=(10, 4), sticky="w")
        ctk.CTkButton(
            self.telemetry_card, text="⚡ Launch PromptXD", height=28,
            fg_color=ACCENT, hover_color=ACCENT_LIGHT, text_color=OBSIDIAN,
            command=self._launch_promptxd
        ).grid(row=1, column=0, columnspan=4, padx=10, pady=(4, 10), sticky="ew")

    def _bind_shortcuts(self) -> None:
        self.bind("<F8>", lambda event: self.toggle_mic())
        self.bind("<Escape>", lambda event: self._stop_mic())
        self.focus_force()

    def _change_mode(self, value: str) -> None:
        self.mode = "Voice Typing" if value.startswith("🎙") else "AI Chat"
        self._set_status("ONLINE • READY")
        self._append_chat(f"Mode: {self.mode}")

    def _toggle_light(self) -> None:
        self.light_mode = self.light_var.get()
        ctk.set_appearance_mode("Light" if self.light_mode else "Dark")
        bg = LIGHT_BG if self.light_mode else OBSIDIAN
        card = LIGHT_CARD if self.light_mode else CARD
        self.configure(fg_color=bg)
        self.main.configure(fg_color=bg)
        self.sidebar.configure(fg_color=card)
        self.hero.configure(fg_color=card)
        self.chat_card.configure(fg_color=card)
        self.telemetry_card.configure(fg_color=bg)
        self.reactor.configure(bg=card)
        self.status_label.configure(text_color=OBSIDIAN if self.light_mode else ICE)

    def _choose_target(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose Quick-Target App",
            filetypes=[("Windows Executable", "*.exe"), ("All files", "*.*")],
        )
        if path:
            self.quick_target = path
            self.quick_target_label.set(Path(path).name)

    def _set_status(self, status: str) -> None:
        self.status = status
        self.status_label.configure(text=f"ONLINE • {status}" if status != "STANDBY" else "ONLINE • STANDBY")
        if self.mini_status:
            self.mini_status.configure(text=status)

    def _append_chat(self, text: str) -> None:
        self.chat_log.configure(state="normal")
        self.chat_log.insert("end", f"{text}\n")
        self.chat_log.see("end")
        self.chat_log.configure(state="disabled")

    def _stream_reply(self, text: str) -> None:
        self.pending_speech.append(text)
        self._append_chat("JarvisXD: ")
        index = [0]

        def next_word() -> None:
            if index[0] >= len(text):
                self._set_status("STANDBY")
                self.speaking = False
                return
            self.chat_log.configure(state="normal")
            self.chat_log.insert("end", text[index[0]])
            self.chat_log.see("end")
            self.chat_log.configure(state="disabled")
            index[0] += 1
            self.after(22, next_word)

        self.after(22, next_word)
        if self.tts_enabled.get():
            threading.Thread(target=self._speak, args=(text,), daemon=True).start()

    def _speak(self, text: str) -> None:
        try:
            self.speaking = True
            engine = pyttsx3.init()
            engine.setProperty("rate", 165)
            engine.setProperty("volume", 0.88)
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass
        finally:
            self.speaking = False

    def _start_audio_engine(self) -> None:
        try:
            model_path = app_path("vosk_model")
            if not model_path.exists():
                raise FileNotFoundError
            self.model = Model(str(model_path))
            self.bottom_status.configure(text="OFFLINE EAR: READY  •  AI: KEYLESS ONLINE LINK")
        except Exception as exc:
            self.bottom_status.configure(text=f"OFFLINE EAR: MODEL UNAVAILABLE • {exc}")

    def toggle_mic(self) -> None:
        if self.mic_active:
            self._stop_mic()
        else:
            self._start_mic()

    def _start_mic(self) -> None:
        if self.mic_active:
            return
        if self.model is None:
            self._append_chat("JarvisXD: Offline ear model unavailable.")
            self._set_status("STANDBY")
            return
        self.stop_event.clear()
        self.mic_active = True
        self.mic_button.configure(text="⏹ Stop Mic (F8)", fg_color="#E11D48")
        self._set_status("LISTENING")
        self.recognizer = KaldiRecognizer(self.model, 16000)
        self.audio_thread = threading.Thread(target=self._audio_loop, daemon=True)
        self.audio_thread.start()

    def _stop_mic(self) -> None:
        self.mic_active = False
        self.stop_event.set()
        self.mic_button.configure(text="🎙️ Activate Mic (F8)", fg_color=ACCENT)
        self._set_status("STANDBY")

    def _audio_loop(self) -> None:
        block = 800

        def callback(indata, frames, time_info, status) -> None:
            if not self.mic_active:
                return
            try:
                rms = float((indata * indata).mean() ** 0.5)
                self.listening_volume = min(1.0, rms * 18)
                if self.recognizer.AcceptWaveform(bytes(indata)):
                    result = json.loads(self.recognizer.Result())
                    text = result.get("text", "").strip()
                    if text:
                        self.after(0, lambda t=text: self._handle_speech(t))
            except Exception:
                pass

        try:
            with sd.RawInputStream(
                samplerate=16000, blocksize=block, dtype="int16",
                channels=1, callback=callback
            ):
                while self.mic_active and not self.stop_event.wait(0.08):
                    pass
        except Exception as exc:
            self.after(0, lambda: self._append_chat(f"JarvisXD: Microphone error: {exc}"))
            self.after(0, self._stop_mic)

    def _handle_speech(self, text: str) -> None:
        text_lower = text.lower().strip()
        self.last_text = text
        self._append_chat(f"You: {text}")
        self._set_status("PROCESSING...")

        if "stop listening" in text_lower:
            self._stop_mic()
            self._append_chat("JarvisXD: Listening stopped.")
            return

        if "jarvis open that app" in text_lower:
            target = self.quick_target or self.find_promptxd()
            if target:
                self._launch_target(target)
                self._stream_reply("Right away. Launching target application now.")
            else:
                self._stream_reply("No target application is selected.")
            return

        commands = [
            ("jarvis open notepad", "notepad.exe", "Opening Notepad."),
            ("jarvis open calculator", "calc.exe", "Opening Calculator."),
            ("jarvis open task manager", "taskmgr.exe", "Opening Task Manager."),
            ("jarvis open chrome", "chrome.exe", "Opening Chrome."),
            ("jarvis open edge", "msedge.exe", "Opening Microsoft Edge."),
            ("jarvis open promptxd", "PromptXD.exe", "Opening PromptXD."),
        ]
        for trigger, executable, response in commands:
            if trigger in text_lower:
                self._launch_target(executable)
                self._stream_reply(response)
                return

        if "flush internet" in text_lower:
            try:
                subprocess.run(
                    ["ipconfig", "/flushdns"], check=False, capture_output=True,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                self._stream_reply("Network DNS cache purged.")
            except Exception:
                self._stream_reply("I could not purge the DNS cache.")
            return

        if "hey jarvis" in text_lower or text_lower == "hello":
            self._stream_reply("At your service. All systems nominal.")
            return

        if "new line" in text_lower:
            self.keyboard.press(Key.enter)
            self.keyboard.release(Key.enter)
            self._stream_reply("New line.")
            return

        if "delete that" in text_lower:
            with self.keyboard.pressed(Key.ctrl):
                self.keyboard.press(Key.backspace)
                self.keyboard.release(Key.backspace)
            self._stream_reply("Deleted.")
            return

        if ("jarvis pc status" in text_lower or "jarvis diagnostics" in text_lower):
            if self.telemetry_enabled:
                self._speak_diagnostics()
            else:
                self._stream_reply(
                    "Telemetry is locked. Install or update PromptXD version 3 or newer."
                )
            return

        if self.mode == "Voice Typing":
            if self.auto_type.get():
                self._type_text(text)
            self._stream_reply("Voice typing complete.")
            return

        threading.Thread(target=self._ask_ai, args=(text,), daemon=True).start()

    def _ask_ai(self, text: str) -> None:
        try:
            response = requests.post(
                "https://text.pollinations.ai/",
                json={
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": text},
                    ],
                    "model": "openai",
                },
                timeout=12,
            )
            response.raise_for_status()
            reply = response.text.strip()
            if not reply:
                raise ValueError("Empty response")
        except Exception:
            reply = "The online link is unavailable. Voice typing and local commands remain ready."
        self.after(0, lambda: self._stream_reply(reply))

    def _type_text(self, text: str) -> None:
        try:
            self.keyboard.type(text)
        except Exception:
            pass

    def _launch_target(self, target: str) -> None:
        try:
            path = Path(target)
            if path.exists():
                os.startfile(str(path))
            else:
                subprocess.Popen(
                    [target], shell=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
        except Exception as exc:
            self.after(0, lambda: self._append_chat(f"JarvisXD: Launch failed: {exc}"))

    def find_promptxd(self) -> str:
        candidates = []
        appdata = os.getenv("APPDATA")
        if appdata:
            manifest = Path(appdata) / "BreakfastStudio" / "promptxd_manifest.json"
            if manifest.exists():
                try:
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    candidates.append(data.get("executable") or data.get("path"))
                except Exception:
                    pass
        for folder in (
            Path.home() / "Desktop",
            Path.home() / "Downloads",
            Path(os.getenv("LOCALAPPDATA", "")) / "Programs",
        ):
            if folder.exists():
                candidates.extend(str(path) for path in folder.rglob("PromptXD.exe"))
        for candidate in candidates:
            if candidate and Path(candidate).exists():
                return candidate
        return ""

    def _scan_telemetry(self) -> None:
        manifest_path = None
        appdata = os.getenv("APPDATA")
        if appdata:
            manifest_path = Path(appdata) / "BreakfastStudio" / "promptxd_manifest.json"
        version = "0"
        executable = ""
        if manifest_path and manifest_path.exists():
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
                version = str(data.get("version", "0"))
                executable = str(data.get("executable") or data.get("path") or "")
            except Exception:
                pass
        if not executable:
            executable = self.find_promptxd()
        unlocked = bool(executable) and parse_version(version) >= (3, 0, 0)
        self.telemetry_enabled = unlocked
        self.telemetry_path = Path(executable) if executable else None
        self.quick_target = executable or self.quick_target
        self._build_telemetry_card()
        self._refresh_telemetry()

    def _launch_promptxd(self) -> None:
        if self.telemetry_path:
            self._launch_target(str(self.telemetry_path))

    def _refresh_telemetry(self) -> None:
        if not self.telemetry_enabled:
            return
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("C:\\").percent
            health = max(0, min(100, int(round(100 - (cpu * 0.35 + ram * 0.35 + disk * 0.3)))))
            self.cpu_label.configure(text=f"CPU  {cpu:.0f}%")
            self.ram_label.configure(text=f"RAM  {ram:.0f}%")
            self.disk_label.configure(text=f"C: Drive  {disk:.0f}%")
            self.health_label.configure(text=f"PC Health  {health}")
        except Exception:
            pass
        self.after(5000, self._refresh_telemetry)

    def _speak_diagnostics(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("C:\\").percent
            reply = (
                f"CPU utilization is {cpu:.0f} percent, RAM is {ram:.0f} percent, "
                f"and C drive usage is {disk:.0f} percent."
            )
        except Exception:
            reply = "Telemetry is temporarily unavailable."
        self._stream_reply(reply)

    def _animate_reactor(self) -> None:
        now = time.monotonic()
        canvas = self.reactor
        canvas.delete("all")
        w = h = 160
        cx = cy = 80
        volume = self.listening_volume if self.mic_active else 0.0
        pulse = (math.sin(now * 5.2) + 1) / 2
        core_pulse = 0.12 + 0.10 * pulse
        if self.speaking:
            core_pulse = 0.16 + 0.13 * pulse
        core_radius = 25 + volume * 16 + core_pulse * 35
        core_color = "#0EA5E9" if self.mic_active or self.speaking else ACCENT

        canvas.create_oval(12, 12, 148, 148, outline="#164E63", width=2)
        for index in range(12):
            angle = now * 0.85 + index * math.tau / 12
            r1, r2 = 61, 71
            x1 = cx + r1 * math.cos(angle)
            y1 = cy + r1 * math.sin(angle)
            x2 = cx + r2 * math.cos(angle)
            y2 = cy + r2 * math.sin(angle)
            canvas.create_line(x1, y1, x2, y2, fill=ACCENT_LIGHT, width=3)

        canvas.create_oval(28, 28, 132, 132, outline=ACCENT, width=3)
        canvas.create_oval(
            cx - core_radius, cy - core_radius,
            cx + core_radius, cy + core_radius,
            fill=core_color, outline=ACCENT_LIGHT, width=4
        )
        canvas.create_text(cx, cy, text="J-xD", fill=ICE,
                           font=("Segoe UI", 16, "bold"))
        self.after(20, self._animate_reactor)

    def _pin_mini(self) -> None:
        if self.mini_window and self.mini_window.winfo_exists():
            self.mini_window.focus()
            return
        mini = ctk.CTkToplevel(self)
        mini.geometry("300x58+20+20")
        mini.overrideredirect(True)
        mini.attributes("-topmost", True)
        mini.configure(fg_color=OBSIDIAN)
        mini_frame = ctk.CTkFrame(
            mini, fg_color=CARD, corner_radius=14, border_width=2,
            border_color=ACCENT
        )
        mini_frame.pack(fill="both", expand=True)
        ctk.CTkButton(
            mini_frame, text="🎙", width=42, height=36, fg_color=ACCENT,
            hover_color=ACCENT_LIGHT, text_color=OBSIDIAN,
            command=self.toggle_mic
        ).pack(side="left", padx=(8, 6), pady=8)
        self.mini_status = ctk.CTkLabel(
            mini_frame, text=self.status, text_color=ICE,
            font=("Segoe UI", 12, "bold")
        )
        self.mini_status.pack(side="left", padx=4)
        ctk.CTkButton(
            mini_frame, text="Expand", width=70, height=32,
            fg_color=BORDER, hover_color=ACCENT,
            command=lambda: self._expand_mini(mini)
        ).pack(side="right", padx=8)
        self.mini_window = mini
        mini.bind("<B1-Motion>", lambda event: mini.geometry(
            f"300x58+{mini.winfo_pointerx()}+{mini.winfo_pointery()}"
        ))

    def _expand_mini(self, mini) -> None:
        mini.destroy()
        self.mini_window = None
        self.mini_status = None
        self.deiconify()
        self.focus_force()

    def close_app(self) -> None:
        self._stop_mic()
        self.destroy()


if __name__ == "__main__":
    app = JarvisXD()
    app.mainloop()
