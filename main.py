import ctypes
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from tkinter import filedialog

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

try:
    import customtkinter as ctk
    import psutil
    import requests
    import sounddevice as sd
    import vosk
    from PIL import Image
    from pynput.keyboard import Controller, Key, Listener
except Exception:
    ctypes.windll.user32.MessageBoxW(
        0,
        traceback.format_exc(),
        "JarvisXD Startup Diagnostic",
        0x10,
    )
    raise

vosk.SetLogLevel(-1)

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
SYSTEM_PROMPT = (
    "You are JarvisXD by Breakfast Studio, a sharp, witty J.A.R.V.I.S.-style "
    "AI assistant. Reply clearly in 1 to 2 short sentences without markdown."
)


def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


class JarvisXD(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.title(f"{APP_NAME} • {STUDIO}")
        self.geometry("1180x760")
        self.minsize(980, 660)
        self.configure(fg_color=OBSIDIAN)

        self.mic_active = False
        self.mic_test_active = False
        self.test_mic_stream = None
        self.listening_volume = 0.0
        self.model = None
        self.model_ready = False
        self.recognizer = None
        self.stop_event = threading.Event()
        self.mic_stop_event = threading.Event()
        self.keyboard = Controller()
        self.quick_target = ""
        self.quick_target_label = ctk.StringVar(value="No Quick-Target selected")
        self.mini_window = None
        self.mini_status = None
        self.speech_queue = queue.Queue()
        self.speech_worker = threading.Thread(
            target=self._speech_worker, daemon=True, name="JarvisXD-TTS"
        )
        self.speech_worker.start()

        self.mic_permission = ctk.BooleanVar(value=False)
        self.tts_permission = ctk.BooleanVar(value=False)
        self.live_view_permission = ctk.BooleanVar(value=False)
        self.auto_type_permission = ctk.BooleanVar(value=False)
        self.tts_enabled = ctk.BooleanVar(value=True)
        self.auto_type = ctk.BooleanVar(value=False)

        self._build_setup_screen()
        self._build_hud()
        self._bind_shortcuts()
        self._show_setup()
        self._start_model_loader()
        self._refresh_windows()
        self._refresh_telemetry()
        self._animate_reactor()
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def _build_setup_screen(self) -> None:
        self.setup = ctk.CTkFrame(self, fg_color=OBSIDIAN, corner_radius=0)
        self.setup.grid_columnconfigure(0, weight=1)
        self.setup.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(
            self.setup,
            fg_color=CARD,
            corner_radius=18,
            border_width=1,
            border_color=BORDER,
        )
        card.grid(row=0, column=0, sticky="nsew", padx=72, pady=48)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="🛡️ J.A.R.V.I.S. System Initialization & Permissions",
            font=("Segoe UI", 24, "bold"),
            text_color=ICE,
        ).grid(row=0, column=0, sticky="w", padx=28, pady=(24, 4))
        ctk.CTkLabel(
            card,
            text="Calibrate local audio, Windows control, and hands-free input before launch.",
            font=("Segoe UI", 12),
            text_color=STEEL,
        ).grid(row=1, column=0, sticky="w", padx=28, pady=(0, 18))

        self._permission_row(
            card,
            2,
            "🎙️ Microphone & Offline Vosk Voice Engine Permission",
            self.mic_permission,
            "Test Mic",
            self._test_mic,
        )
        self.mic_test_bar = ctk.CTkProgressBar(
            card, height=10, fg_color=OBSIDIAN, progress_color=ACCENT
        )
        self.mic_test_bar.grid(row=3, column=0, sticky="ew", padx=34, pady=(0, 12))
        self.mic_test_bar.set(0)

        self._permission_row(
            card,
            4,
            "🔊 Spoken Voice Output (Windows SAPI5 TTS) Permission",
            self.tts_permission,
            "Test Voice",
            self._test_voice,
        )
        self._permission_row(
            card,
            5,
            "🪟 Windows Live View & App Launch Control Permission",
            self.live_view_permission,
        )
        self._permission_row(
            card,
            6,
            "⌨️ Hands-Free Keyboard Auto-Type Permission",
            self.auto_type_permission,
        )

        self.permission_status = ctk.CTkLabel(
            card,
            text="All permissions are off. Enable the controls you want to use.",
            text_color=STEEL,
            font=("Segoe UI", 11),
        )
        self.permission_status.grid(row=7, column=0, sticky="w", padx=28, pady=(10, 4))
        ctk.CTkButton(
            card,
            text="⚡ Grant Permissions & Launch J.A.R.V.I.S. HUD",
            height=48,
            fg_color=ACCENT,
            hover_color=ACCENT_LIGHT,
            text_color=OBSIDIAN,
            font=("Segoe UI", 13, "bold"),
            command=self._grant_permissions,
        ).grid(row=8, column=0, sticky="ew", padx=28, pady=(10, 26))

    def _permission_row(
        self, parent, row, label, variable, button_text=None, command=None
    ) -> None:
        frame = ctk.CTkFrame(parent, fg_color=OBSIDIAN, corner_radius=10)
        frame.grid(row=row, column=0, sticky="ew", padx=28, pady=5)
        ctk.CTkLabel(
            frame,
            text=label,
            text_color=ICE,
            font=("Segoe UI", 12),
            wraplength=720,
        ).pack(side="left", padx=14, pady=12)
        if button_text:
            ctk.CTkButton(
                frame,
                text=button_text,
                width=96,
                height=32,
                fg_color=BORDER,
                hover_color=ACCENT,
                command=command,
            ).pack(side="right", padx=(4, 8))
        ctk.CTkSwitch(
            frame,
            text="",
            variable=variable,
            progress_color=ACCENT,
            button_color=ACCENT_LIGHT,
            width=44,
        ).pack(side="right", padx=(4, 10))

    def _build_hud(self) -> None:
        self.hud = ctk.CTkFrame(self, fg_color=OBSIDIAN, corner_radius=0)
        self.hud.grid_columnconfigure(0, weight=0)
        self.hud.grid_columnconfigure(1, weight=1)
        self.hud.grid_rowconfigure(0, weight=1)
        self.hud.grid_remove()

        sidebar = ctk.CTkFrame(
            self.hud, width=270, fg_color=CARD, corner_radius=0
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        logo_path = resource_path("logo.png")
        try:
            logo_img = ctk.CTkImage(
                light_image=Image.open(logo_path),
                dark_image=Image.open(logo_path),
                size=(88, 88),
            )
            ctk.CTkLabel(sidebar, text="", image=logo_img).pack(pady=(22, 4))
        except Exception:
            pass
        ctk.CTkLabel(
            sidebar,
            text="JARVISXD",
            font=("Segoe UI", 22, "bold"),
            text_color=ICE,
        ).pack()
        ctk.CTkLabel(
            sidebar,
            text="Breakfast Studio • J.A.R.V.I.S. OS",
            font=("Segoe UI", 11),
            text_color=STEEL,
        ).pack(pady=(2, 18))

        self.mic_button = ctk.CTkButton(
            sidebar,
            text="🎙️ Activate Mic (F8)",
            height=48,
            fg_color=ACCENT,
            hover_color=ACCENT_LIGHT,
            text_color=OBSIDIAN,
            font=("Segoe UI", 13, "bold"),
            command=self.toggle_mic,
        )
        self.mic_button.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkSwitch(
            sidebar,
            text="🔊 Spoken Voice Replies",
            variable=self.tts_enabled,
            progress_color=ACCENT,
            button_color=ACCENT_LIGHT,
            text_color=ICE,
        ).pack(anchor="w", padx=20, pady=7)
        ctk.CTkSwitch(
            sidebar,
            text="⌨️ Auto-Type Into Active Window",
            variable=self.auto_type,
            progress_color=ACCENT,
            button_color=ACCENT_LIGHT,
            text_color=ICE,
        ).pack(anchor="w", padx=20, pady=7)

        ctk.CTkLabel(
            sidebar,
            text="QUICK-TARGET APP",
            font=("Segoe UI", 11, "bold"),
            text_color=STEEL,
        ).pack(anchor="w", padx=20, pady=(18, 4))
        target_frame = ctk.CTkFrame(sidebar, fg_color=OBSIDIAN, corner_radius=10)
        target_frame.pack(fill="x", padx=16)
        ctk.CTkLabel(
            target_frame,
            textvariable=self.quick_target_label,
            text_color=ICE,
            font=("Segoe UI", 11),
        ).pack(side="left", padx=(10, 4), pady=8)
        ctk.CTkButton(
            target_frame,
            text="Choose",
            width=66,
            height=28,
            fg_color=BORDER,
            hover_color=ACCENT,
            command=self._choose_target,
        ).pack(side="right", padx=6)

        ctk.CTkButton(
            sidebar,
            text="🔄 Re-open Permissions",
            height=38,
            fg_color="transparent",
            border_width=1,
            border_color=ACCENT,
            hover_color=BORDER,
            text_color=ACCENT,
            command=self._show_setup,
        ).pack(fill="x", padx=16, pady=(18, 4))
        ctk.CTkButton(
            sidebar,
            text="📌 Pin Mini HUD Pill",
            height=38,
            fg_color="transparent",
            border_width=1,
            border_color=ACCENT,
            hover_color=BORDER,
            text_color=ACCENT,
            command=self._pin_mini,
        ).pack(fill="x", padx=16, pady=(4, 0))
        ctk.CTkLabel(
            sidebar,
            text=f"{STUDIO} • {APP_NAME} v{APP_VERSION}",
            font=("Segoe UI", 10),
            text_color=STEEL,
        ).pack(side="bottom", pady=16)

        dashboard = ctk.CTkFrame(self.hud, fg_color=OBSIDIAN, corner_radius=0)
        dashboard.grid(row=0, column=1, sticky="nsew")
        dashboard.grid_columnconfigure(0, weight=1)
        dashboard.grid_rowconfigure(1, weight=1)

        hero = ctk.CTkFrame(
            dashboard,
            fg_color=CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER,
        )
        hero.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        hero.grid_columnconfigure(1, weight=1)

        self.reactor = ctk.CTkCanvas(
            hero, width=160, height=160, bg=CARD, highlightthickness=0
        )
        self.reactor.grid(row=0, column=0, rowspan=2, padx=(14, 8), pady=8)
        status = ctk.CTkFrame(hero, fg_color="transparent")
        status.grid(row=0, column=1, sticky="nsew", padx=12, pady=(18, 4))
        ctk.CTkLabel(
            status,
            text="JARVISXD NEURAL LINK",
            font=("Segoe UI", 11, "bold"),
            text_color=ACCENT,
        ).pack(anchor="w")
        self.status_label = ctk.CTkLabel(
            status,
            text="ONLINE • STANDBY",
            font=("Segoe UI", 22, "bold"),
            text_color=ICE,
        )
        self.status_label.pack(anchor="w", pady=(4, 2))
        self.status_sub = ctk.CTkLabel(
            status,
            text="Offline Vosk ear • Keyless online AI • Windows control",
            font=("Segoe UI", 11),
            text_color=STEEL,
        )
        self.status_sub.pack(anchor="w")
        self.model_status = ctk.CTkLabel(
            status,
            text="Loading offline voice model...",
            font=("Segoe UI", 10),
            text_color=STEEL,
        )
        self.model_status.pack(anchor="w", pady=(4, 0))

        telemetry = ctk.CTkFrame(
            hero,
            fg_color=OBSIDIAN,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        telemetry.grid(row=1, column=1, sticky="ew", padx=12, pady=(4, 14))
        telemetry.grid_columnconfigure((0, 1, 2), weight=1)
        self.cpu_label = ctk.CTkLabel(
            telemetry, text="CPU  --%", font=("Segoe UI", 11, "bold"), text_color=ACCENT
        )
        self.ram_label = ctk.CTkLabel(
            telemetry, text="RAM  --%", font=("Segoe UI", 11, "bold"), text_color=ACCENT
        )
        self.disk_label = ctk.CTkLabel(
            telemetry,
            text="C: Drive  --%",
            font=("Segoe UI", 11, "bold"),
            text_color=ACCENT,
        )
        self.cpu_label.grid(row=0, column=0, padx=8, pady=10)
        self.ram_label.grid(row=0, column=1, padx=8, pady=10)
        self.disk_label.grid(row=0, column=2, padx=8, pady=10)

        content = ctk.CTkFrame(dashboard, fg_color=OBSIDIAN, corner_radius=0)
        content.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 10))
        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=1)
        content.grid_rowconfigure(0, weight=1)

        chat_card = ctk.CTkFrame(
            content,
            fg_color=CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER,
        )
        chat_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        chat_card.grid_rowconfigure(1, weight=1)
        chat_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            chat_card,
            text="NEURAL CONVERSATION",
            font=("Segoe UI", 11, "bold"),
            text_color=STEEL,
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self.chat_log = ctk.CTkTextbox(
            chat_card,
            fg_color=OBSIDIAN,
            text_color=ICE,
            font=("Segoe UI", 13),
            corner_radius=10,
            border_width=1,
            border_color=BORDER,
        )
        self.chat_log.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.chat_log.insert("1.0", "JarvisXD: Systems online. Awaiting your command.\n")
        self.chat_log.configure(state="disabled")
        self.command_entry = ctk.CTkEntry(
            chat_card,
            height=42,
            placeholder_text="Type Command or Ask JarvisXD...",
            fg_color=OBSIDIAN,
            border_color=ACCENT,
            text_color=ICE,
        )
        self.command_entry.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 12))
        self.command_entry.bind("<Return>", lambda event: self._submit_command())

        windows_card = ctk.CTkFrame(
            content,
            fg_color=CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER,
        )
        windows_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        windows_card.grid_columnconfigure(0, weight=1)
        windows_card.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            windows_card,
            text="🪟 Windows Live View",
            font=("Segoe UI", 11, "bold"),
            text_color=STEEL,
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self.focused_label = ctk.CTkLabel(
            windows_card,
            text="Currently Focused Window: --",
            text_color=ACCENT,
            font=("Segoe UI", 12, "bold"),
            wraplength=420,
        )
        self.focused_label.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
        self.windows_list = ctk.CTkScrollableFrame(
            windows_card, fg_color=OBSIDIAN, corner_radius=10
        )
        self.windows_list.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))

        self.bottom_status = ctk.CTkLabel(
            dashboard,
            text="OFFLINE EAR: LOADING  •  AI: KEYLESS ONLINE LINK",
            font=("Segoe UI", 10),
            text_color=STEEL,
        )
        self.bottom_status.grid(row=2, column=0, sticky="w", padx=18, pady=(4, 12))

    def _bind_shortcuts(self) -> None:
        self.bind("<F8>", lambda event: self.toggle_mic())
        self.bind("<Escape>", lambda event: self._stop_mic())
        try:
            Listener(on_press=self._global_key).start()
        except Exception:
            pass

    def _global_key(self, key) -> None:
        try:
            if key == Key.f8:
                self.after(0, self.toggle_mic)
        except Exception:
            pass

    def _show_setup(self) -> None:
        self.hud.grid_remove()
        self.setup.grid(row=0, column=0, sticky="nsew")
        self._stop_mic()

    def _grant_permissions(self) -> None:
        self.auto_type.set(self.auto_type_permission.get())
        self.tts_enabled.set(self.tts_permission.get())
        self.setup.grid_remove()
        self.hud.grid(row=0, column=0, sticky="nsew")
        self.permission_status.configure(
            text="Permissions calibrated. J.A.R.V.I.S. systems online."
        )
        self._set_status("STANDBY")
        self.focus_force()

    def _test_mic(self) -> None:
        if self.mic_test_active:
            self.mic_test_active = False
            self.mic_stop_event.set()
            return
        self.mic_test_active = True
        self.mic_stop_event.clear()
        threading.Thread(target=self._mic_test_loop, daemon=True).start()

    def _mic_test_loop(self) -> None:
        def callback(indata, frames, time_info, status) -> None:
            if not self.mic_test_active:
                return
            try:
                rms = float((indata * indata).mean() ** 0.5)
                volume = min(1.0, rms * 18)
                self.after(0, lambda value=volume: self.mic_test_bar.set(value))
            except Exception:
                pass

        try:
            with sd.RawInputStream(
                samplerate=16000,
                blocksize=800,
                dtype="int16",
                channels=1,
                callback=callback,
            ):
                while self.mic_test_active and not self.mic_stop_event.wait(0.08):
                    pass
        except Exception as exc:
            self.after(
                0,
                lambda: self.permission_status.configure(
                    text=f"Microphone test unavailable: {exc}"
                ),
            )
        finally:
            self.mic_test_active = False
            self.after(0, lambda: self.mic_test_bar.set(0))

    def _test_voice(self) -> None:
        self.speech_queue.put("Audio systems calibrated and online")

    def _speech_worker(self) -> None:
        try:
            import pythoncom
            import pyttsx3

            pythoncom.CoInitialize()
            engine = pyttsx3.init("sapi5")
            engine.setProperty("rate", 165)
            engine.setProperty("volume", 0.88)
            while True:
                text = self.speech_queue.get()
                if text is None:
                    break
                try:
                    engine.say(text)
                    engine.runAndWait()
                except Exception:
                    pass
                finally:
                    self.speech_queue.task_done()
        except Exception:
            pass

    def _start_model_loader(self) -> None:
        def load() -> None:
            try:
                model_path = resource_path("vosk_model")
                if not os.path.isdir(model_path):
                    raise FileNotFoundError("Bundled Vosk model not found")
                loaded_model = vosk.Model(model_path)
                self.model = loaded_model
                self.model_ready = True
                self.after(
                    0,
                    lambda: self.model_status.configure(
                        text="Offline Vosk voice model ready"
                    ),
                )
                self.after(
                    0,
                    lambda: self.bottom_status.configure(
                        text="OFFLINE EAR: READY  •  AI: KEYLESS ONLINE LINK"
                    ),
                )
            except Exception as exc:
                self.model_ready = False
                self.after(
                    0,
                    lambda: self.model_status.configure(
                        text=f"Offline voice model unavailable: {exc}"
                    ),
                )

        threading.Thread(target=load, daemon=True, name="JarvisXD-Vosk").start()

    def toggle_mic(self) -> None:
        if not self.mic_permission.get():
            self._append_chat("JarvisXD: Microphone permission is not enabled.")
            return
        if self.mic_active:
            self._stop_mic()
        else:
            self._start_mic()

    def _start_mic(self) -> None:
        if self.mic_active:
            return
        if not self.model_ready or self.model is None:
            self._append_chat("JarvisXD: Offline voice model is still loading.")
            return
        self.mic_active = True
        self.stop_event.clear()
        self.recognizer = vosk.KaldiRecognizer(self.model, 16000)
        self.mic_button.configure(text="⏹ Stop Mic (F8)", fg_color="#E11D48")
        self._set_status("LISTENING")
        threading.Thread(target=self._audio_loop, daemon=True).start()

    def _stop_mic(self) -> None:
        self.mic_active = False
        self.stop_event.set()
        if hasattr(self, "mic_button"):
            self.mic_button.configure(text="🎙️ Activate Mic (F8)", fg_color=ACCENT)
        self._set_status("STANDBY")

    def _audio_loop(self) -> None:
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
                        self.after(0, lambda value=text: self._handle_command(value))
            except Exception:
                pass

        try:
            with sd.RawInputStream(
                samplerate=16000,
                blocksize=800,
                dtype="int16",
                channels=1,
                callback=callback,
            ):
                while self.mic_active and not self.stop_event.wait(0.08):
                    pass
        except Exception as exc:
            self.after(0, lambda: self._append_chat(f"JarvisXD: Microphone error: {exc}"))
            self.after(0, self._stop_mic)

    def _submit_command(self) -> None:
        text = self.command_entry.get().strip()
        if not text:
            return
        self.command_entry.delete(0, "end")
        self._handle_command(text)

    def _handle_command(self, text: str) -> None:
        lowered = text.lower().strip()
        self._append_chat(f"You: {text}")
        self._set_status("PROCESSING...")

        if "stop listening" in lowered:
            self._stop_mic()
            self._append_chat("JarvisXD: Listening stopped.")
            return
        if "jarvis open that app" in lowered:
            if self.quick_target:
                self._launch_target(self.quick_target)
                self._stream_reply("Right away. Launching target application.")
            else:
                self._stream_reply("No Quick-Target application is selected.")
            return

        local_commands = [
            ("jarvis open notepad", "notepad.exe", "Opening Notepad."),
            ("jarvis open calculator", "calc.exe", "Opening Calculator."),
            ("jarvis open task manager", "taskmgr.exe", "Opening Task Manager."),
            ("jarvis open chrome", "chrome.exe", "Opening Chrome."),
            ("jarvis open edge", "msedge.exe", "Opening Microsoft Edge."),
        ]
        for trigger, executable, reply in local_commands:
            if trigger in lowered:
                self._launch_target(executable)
                self._stream_reply(reply)
                return

        if "flush internet" in lowered:
            try:
                subprocess.run(
                    ["ipconfig", "/flushdns"],
                    check=False,
                    capture_output=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                self._stream_reply("Network DNS cache purged.")
            except Exception:
                self._stream_reply("I could not purge the DNS cache.")
            return
        if "pc status" in lowered:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("C:\\").percent
            self._stream_reply(
                f"CPU is {cpu:.0f} percent, RAM is {ram:.0f} percent, "
                f"and C drive usage is {disk:.0f} percent."
            )
            return
        if "new line" in lowered and self.auto_type_permission.get():
            self.keyboard.press(Key.enter)
            self.keyboard.release(Key.enter)
            self._stream_reply("New line.")
            return

        if self.auto_type.get() and self.auto_type_permission.get():
            self._type_text(text)
            self._stream_reply("Voice text typed into the active window.")
            return
        threading.Thread(target=self._ask_ai, args=(text,), daemon=True).start()

    def _ask_ai(self, text: str) -> None:
        reply = ""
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
        except Exception:
            try:
                response = requests.get(
                    "https://text.pollinations.ai/",
                    params={"prompt": text, "model": "openai"},
                    timeout=12,
                )
                response.raise_for_status()
                reply = response.text.strip()
            except Exception:
                reply = (
                    "The online link is unavailable. Local commands and "
                    "offline voice typing remain ready."
                )
        self.after(0, lambda: self._stream_reply(reply))

    def _stream_reply(self, text: str) -> None:
        self._append_chat("JarvisXD: ")
        words = text.split()
        index = [0]

        def next_word() -> None:
            if index[0] >= len(words):
                self._set_status("STANDBY")
                if self.tts_permission.get() and self.tts_enabled.get():
                    self.speech_queue.put(text)
                return
            self.chat_log.configure(state="normal")
            self.chat_log.insert("end", words[index[0]] + (" " if index[0] < len(words) - 1 else ""))
            self.chat_log.see("end")
            self.chat_log.configure(state="disabled")
            index[0] += 1
            self.after(22, next_word)

        self.after(22, next_word)

    def _type_text(self, text: str) -> None:
        try:
            self.keyboard.type(text)
        except Exception:
            pass

    def _launch_target(self, target: str) -> None:
        if not self.live_view_permission.get():
            self._append_chat("JarvisXD: App launch permission is not enabled.")
            return
        try:
            path = Path(target)
            if path.exists():
                os.startfile(str(path))
            else:
                subprocess.Popen(
                    [target],
                    shell=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
        except Exception as exc:
            self.after(0, lambda: self._append_chat(f"JarvisXD: Launch failed: {exc}"))

    def _choose_target(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose Quick-Target App",
            filetypes=[("Windows Executable", "*.exe"), ("All files", "*.*")],
        )
        if path:
            self.quick_target = path
            self.quick_target_label.set(Path(path).name)

    def _set_status(self, status: str) -> None:
        self.status_label.configure(text=f"ONLINE • {status}")
        if self.mini_status:
            self.mini_status.configure(text=status)

    def _append_chat(self, text: str) -> None:
        self.chat_log.configure(state="normal")
        self.chat_log.insert("end", f"{text}\n")
        self.chat_log.see("end")
        self.chat_log.configure(state="disabled")

    def _refresh_telemetry(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("C:\\").percent
            self.cpu_label.configure(text=f"CPU  {cpu:.0f}%")
            self.ram_label.configure(text=f"RAM  {ram:.0f}%")
            self.disk_label.configure(text=f"C: Drive  {disk:.0f}%")
        except Exception:
            pass
        self.after(1500, self._refresh_telemetry)

    def _refresh_windows(self) -> None:
        if not self.live_view_permission.get():
            self.focused_label.configure(
                text="Currently Focused Window: Permission required"
            )
            self.after(1500, self._refresh_windows)
            return
        try:
            user32 = ctypes.windll.user32
            foreground = user32.GetForegroundWindow()
            focused_title = self._window_title(user32, foreground)
            self.focused_label.configure(
                text=f"Currently Focused Window: {focused_title or 'Unknown'}"
            )
            windows = []
            shell_window = user32.GetShellWindow()

            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def enum_callback(hwnd, lparam):
                if hwnd == shell_window or not user32.IsWindowVisible(hwnd):
                    return True
                title = self._window_title(user32, hwnd)
                if title:
                    windows.append((hwnd, title))
                return True

            user32.EnumWindows(enum_callback, 0)
            for widget in self.windows_list.winfo_children():
                widget.destroy()
            for hwnd, title in windows:
                row = ctk.CTkFrame(self.windows_list, fg_color=CARD, corner_radius=8)
                row.pack(fill="x", pady=3)
                ctk.CTkLabel(
                    row,
                    text=title,
                    text_color=ICE,
                    font=("Segoe UI", 11),
                    anchor="w",
                    wraplength=290,
                ).pack(side="left", padx=(8, 4), pady=7, fill="x", expand=True)
                ctk.CTkButton(
                    row,
                    text="Switch To",
                    width=72,
                    height=28,
                    fg_color=BORDER,
                    hover_color=ACCENT,
                    command=lambda handle=hwnd: self._switch_window(handle),
                ).pack(side="right", padx=2)
                ctk.CTkButton(
                    row,
                    text="Close",
                    width=58,
                    height=28,
                    fg_color="#991B1B",
                    hover_color="#E11D48",
                    command=lambda handle=hwnd: self._close_window(handle),
                ).pack(side="right", padx=(2, 6))
        except Exception:
            self.focused_label.configure(text="Currently Focused Window: unavailable")
        self.after(1500, self._refresh_windows)

    @staticmethod
    def _window_title(user32, hwnd) -> str:
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value.strip()

    def _switch_window(self, hwnd) -> None:
        try:
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass

    def _close_window(self, hwnd) -> None:
        try:
            ctypes.windll.user32.SendMessageW(hwnd, 0x0010, 0, 0)
        except Exception:
            pass

    def _animate_reactor(self) -> None:
        now = time.monotonic()
        canvas = self.reactor
        canvas.delete("all")
        cx = cy = 80
        volume = self.listening_volume if self.mic_active else 0.0
        pulse = (math.sin(now * 5.2) + 1) / 2
        core_radius = 25 + volume * 16 + (0.12 + 0.10 * pulse) * 35
        core_color = "#0EA5E9" if self.mic_active else ACCENT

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
            cx - core_radius,
            cy - core_radius,
            cx + core_radius,
            cy + core_radius,
            fill=core_color,
            outline=ACCENT_LIGHT,
            width=4,
        )
        canvas.create_text(
            cx,
            cy,
            text="J-xD",
            fill=ICE,
            font=("Segoe UI", 16, "bold"),
        )
        self.after(16, self._animate_reactor)

    def _pin_mini(self) -> None:
        if self.mini_window and self.mini_window.winfo_exists():
            self.mini_window.focus()
            return
        mini = ctk.CTkToplevel(self)
        mini.geometry("300x58+20+20")
        mini.overrideredirect(True)
        mini.attributes("-topmost", True)
        mini.configure(fg_color=OBSIDIAN)
        frame = ctk.CTkFrame(
            mini,
            fg_color=CARD,
            corner_radius=14,
            border_width=2,
            border_color=ACCENT,
        )
        frame.pack(fill="both", expand=True)
        ctk.CTkButton(
            frame,
            text="🎙",
            width=42,
            height=36,
            fg_color=ACCENT,
            hover_color=ACCENT_LIGHT,
            text_color=OBSIDIAN,
            command=self.toggle_mic,
        ).pack(side="left", padx=(8, 6), pady=8)
        self.mini_status = ctk.CTkLabel(
            frame,
            text="STANDBY",
            text_color=ICE,
            font=("Segoe UI", 12, "bold"),
        )
        self.mini_status.pack(side="left", padx=4)
        ctk.CTkButton(
            frame,
            text="Expand",
            width=70,
            height=32,
            fg_color=BORDER,
            hover_color=ACCENT,
            command=lambda: self._expand_mini(mini),
        ).pack(side="right", padx=8)
        self.mini_window = mini

    def _expand_mini(self, mini) -> None:
        mini.destroy()
        self.mini_window = None
        self.mini_status = None
        self.deiconify()
        self.focus_force()

    def close_app(self) -> None:
        self._stop_mic()
        self.speech_queue.put(None)
        self.destroy()


if __name__ == "__main__":
    try:
        app = JarvisXD()
        app.mainloop()
    except Exception:
        try:
            ctypes.windll.user32.MessageBoxW(
                0,
                traceback.format_exc(),
                "JarvisXD Startup Diagnostic",
                0x10,
            )
        finally:
            raise
