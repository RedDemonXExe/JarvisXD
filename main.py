import ctypes
import math
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
from pathlib import Path
from tkinter import filedialog

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

try:
    import customtkinter as ctk
    import numpy as np
    import psutil
    import pyttsx3
    import requests
    import sounddevice as sd
    import speech_recognition as sr
    import webview
    from PIL import Image
    from pynput.keyboard import Controller, Key, Listener

    try:
        import pythoncom
        import win32com.client
    except ImportError:
        pythoncom = None
        win32com = None
except Exception:
    try:
        ctypes.windll.user32.MessageBoxW(
            0, traceback.format_exc(), "JarvisXD Startup Diagnostic", 0x10
        )
    except Exception:
        pass
    raise


APP_NAME = "JarvisXD"
APP_VERSION = "1.0.0"
STUDIO = "Breakfast Studio"
ACCENT = "#06B6D4"
ACCENT_LIGHT = "#38BDF8"
OBSIDIAN = "#070B14"
CARD = "#0F172A"
BORDER = "#1E3A5F"
ICE = "#F8FAFC"
STEEL = "#94A3B8"
GREEN = "#22C55E"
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
        self.minsize(980, 680)
        self.configure(fg_color=OBSIDIAN)

        self.stop_event = threading.Event()
        self.mic_stop_event = threading.Event()
        self.speech_queue = queue.Queue()
        self.recognizer = sr.Recognizer()
        self.recognizer.pause_threshold = 0.8
        self.keyboard = Controller()
        self.mic_active = False
        self.mic_volume = 0.0
        self.mic_devices = []
        self.selected_mic = ctk.StringVar(value="Default microphone")
        self.mic_names = []
        self.mic_level = ctk.DoubleVar(value=0.0)
        self.last_heard = ctk.StringVar(value="🎤 Last Heard: Waiting...")
        self.status = ctk.StringVar(value="Systems nominal")
        self.chat_text = ctk.StringVar(value="")
        self.active_title = ctk.StringVar(value="No active window")
        self.cpu_value = ctk.DoubleVar(value=0.0)
        self.ram_value = ctk.DoubleVar(value=0.0)
        self.disk_value = ctk.DoubleVar(value=0.0)
        self.mini_window = None
        self.current_reactor_angle = 0
        self._webview_window = None

        self.speech_worker = threading.Thread(
            target=self._speech_worker, daemon=True, name="JarvisXD-TTS"
        )
        self.speech_worker.start()
        self._query_mics()
        threading.Thread(target=self._mic_volume_loop, daemon=True).start()
        self._build_ui()
        self._bind_shortcuts()
        self._refresh_windows()
        self._refresh_telemetry()
        self._animate_reactor()
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def _query_mics(self) -> None:
        try:
            devices = sd.query_devices()
            if not isinstance(devices, (list, tuple)):
                devices = [devices]
            for index, device in enumerate(devices):
                if int(device.get("max_input_channels", 0)) > 0:
                    self.mic_devices.append(index)
                    self.mic_names.append(f"{index}: {device.get('name', 'Microphone')}")
            if self.mic_names:
                self.selected_mic.set(self.mic_names[0])
        except Exception as exc:
            self.mic_names = ["Default microphone"]
            self.status.set(f"Microphone discovery failed: {exc}")

    def _mic_volume_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                device_index = self._selected_device_index()
                device = sd.query_devices(device_index, "input")
                rate = int(device["default_samplerate"])
                frames = max(256, int(rate * 0.08))
                samples = sd.rec(
                    frames,
                    samplerate=rate,
                    channels=1,
                    dtype="float32",
                    device=device_index,
                    blocking=True,
                )
                rms = float(np.sqrt(np.mean(np.square(samples))))
                level = min(1.0, max(0.0, rms * 12.0))
                self.after(0, lambda value=level: self.mic_level.set(value))
            except Exception:
                time.sleep(0.5)
            time.sleep(0.08)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        container = ctk.CTkFrame(self, fg_color=OBSIDIAN, corner_radius=0)
        container.grid(row=0, column=0, sticky="nsew")
        container.grid_columnconfigure((0, 1), weight=1)
        container.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(container, fg_color=CARD, corner_radius=16)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            header,
            text="J.A.R.V.I.S.",
            font=("Segoe UI", 24, "bold"),
            text_color=ACCENT_LIGHT,
        ).pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(
            header,
            textvariable=self.status,
            font=("Segoe UI", 11),
            text_color=STEEL,
        ).pack(side="right", padx=18)

        left = ctk.CTkFrame(container, fg_color=CARD, corner_radius=18)
        left.grid(row=1, column=0, sticky="nsew", padx=(16, 8), pady=8)
        left.grid_columnconfigure(0, weight=1)

        reactor = ctk.CTkCanvas(
            left, width=390, height=270, bg=OBSIDIAN, highlightthickness=0
        )
        reactor.grid(row=0, column=0, pady=(16, 0))
        self.reactor = reactor
        ctk.CTkLabel(
            left,
            textvariable=self.last_heard,
            font=("Segoe UI", 12),
            text_color=ICE,
            wraplength=430,
        ).grid(row=1, column=0, padx=18, pady=(4, 10))

        ctk.CTkLabel(left, text="Microphone", text_color=STEEL).grid(
            row=2, column=0, sticky="w", padx=24
        )
        self.mic_selector = ctk.CTkOptionMenu(
            left,
            values=self.mic_names or ["Default microphone"],
            variable=self.selected_mic,
            command=lambda _: self._set_status("Microphone selected"),
            fg_color=OBSIDIAN,
            button_color=BORDER,
            button_hover_color=ACCENT,
        )
        self.mic_selector.grid(row=3, column=0, sticky="ew", padx=24, pady=(4, 8))
        ctk.CTkProgressBar(
            left,
            height=10,
            fg_color=OBSIDIAN,
            progress_color=ACCENT,
            variable=self.mic_level,
        ).grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 10))

        controls = ctk.CTkFrame(left, fg_color="transparent")
        controls.grid(row=5, column=0, sticky="ew", padx=24, pady=(4, 12))
        controls.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkButton(
            controls,
            text="🎙️ Start Listening",
            command=self.toggle_mic,
            fg_color=ACCENT,
            hover_color=ACCENT_LIGHT,
            text_color=OBSIDIAN,
        ).grid(row=0, column=0, sticky="ew", padx=3)
        ctk.CTkButton(
            controls,
            text="🌐 Open WebView2 Live AI Portal",
            command=self.open_webview,
            fg_color=BORDER,
            hover_color=ACCENT,
        ).grid(row=0, column=1, sticky="ew", padx=3)
        ctk.CTkButton(
            controls,
            text="📌 Mini HUD",
            command=self._pin_mini,
            fg_color=BORDER,
            hover_color=ACCENT,
        ).grid(row=0, column=2, sticky="ew", padx=3)

        right = ctk.CTkFrame(container, fg_color=CARD, corner_radius=18)
        right.grid(row=1, column=1, sticky="nsew", padx=(8, 16), pady=8)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            right,
            text="LIVE WINDOWS VIEW",
            font=("Segoe UI", 13, "bold"),
            text_color=ACCENT_LIGHT,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(
            right,
            textvariable=self.active_title,
            text_color=ICE,
            wraplength=430,
        ).grid(row=1, column=0, sticky="w", padx=18)
        self.window_list = ctk.CTkScrollableFrame(right, fg_color=OBSIDIAN)
        self.window_list.grid(row=2, column=0, sticky="nsew", padx=18, pady=10)

        telemetry = ctk.CTkFrame(right, fg_color=OBSIDIAN)
        telemetry.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 10))
        self._gauge(telemetry, "CPU", self.cpu_value, 0)
        self._gauge(telemetry, "RAM", self.ram_value, 1)
        self._gauge(telemetry, "DISK", self.disk_value, 2)

        ctk.CTkLabel(
            right,
            text="Type a command",
            text_color=STEEL,
        ).grid(row=4, column=0, sticky="w", padx=18)
        command_row = ctk.CTkFrame(right, fg_color="transparent")
        command_row.grid(row=5, column=0, sticky="ew", padx=18, pady=(4, 16))
        command_row.grid_columnconfigure(0, weight=1)
        self.command_entry = ctk.CTkEntry(command_row, placeholder_text="jarvis open chrome")
        self.command_entry.grid(row=0, column=0, sticky="ew")
        self.command_entry.bind("<Return>", lambda _: self._submit_command())
        ctk.CTkButton(
            command_row,
            text="Send",
            width=70,
            command=self._submit_command,
            fg_color=ACCENT,
            hover_color=ACCENT_LIGHT,
            text_color=OBSIDIAN,
        ).grid(row=0, column=1, padx=(8, 0))

        self.chat = ctk.CTkTextbox(
            right, fg_color=OBSIDIAN, text_color=ICE, height=90
        )
        self.chat.grid(row=6, column=0, sticky="nsew", padx=18, pady=(0, 10))
        self.chat.insert("end", "JarvisXD Web Assistant ready.\n")
        self.chat.configure(state="disabled")

        ctk.CTkLabel(
            container,
            text=f"{STUDIO} • {APP_NAME} v{APP_VERSION}",
            font=("Segoe UI", 10),
            text_color=STEEL,
        ).grid(row=2, column=0, columnspan=2, pady=(0, 10))

    def _gauge(self, parent, label, variable, column) -> None:
        parent.grid_columnconfigure(column, weight=1)
        frame = ctk.CTkFrame(parent, fg_color=CARD)
        frame.grid(row=0, column=column, sticky="ew", padx=4, pady=6)
        ctk.CTkLabel(frame, text=label, text_color=STEEL).pack()
        ctk.CTkProgressBar(
            frame, variable=variable, fg_color=OBSIDIAN, progress_color=ACCENT
        ).pack(fill="x", padx=8, pady=(2, 8))
        ctk.CTkLabel(frame, textvariable=variable, text_color=ICE).pack()

    def _set_status(self, text: str) -> None:
        self.after(0, lambda: self.status.set(text))

    def toggle_mic(self) -> None:
        if self.mic_active:
            self.mic_stop_event.set()
            self.mic_active = False
            self._set_status("Listening stopped")
            return
        self.mic_stop_event.clear()
        self.mic_active = True
        threading.Thread(target=self._audio_loop, daemon=True).start()
        self._set_status("Listening")

    def _selected_device_index(self):
        for item in self.mic_names:
            if item == self.selected_mic.get():
                try:
                    return int(item.split(":", 1)[0])
                except ValueError:
                    pass
        return None

    def _audio_loop(self) -> None:
        device_index = self._selected_device_index()
        try:
            device = sd.query_devices(device_index, "input")
            native_rate = int(device["default_samplerate"])
            mic = sr.Microphone(
                device_index=device_index,
                sample_rate=native_rate,
                chunk_size=1024,
            )
            with mic as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.35)
                while self.mic_active and not self.mic_stop_event.is_set():
                    try:
                        audio = self.recognizer.listen(source, timeout=1, phrase_time_limit=8)
                        text = self.recognizer.recognize_google(audio)
                        self.after(0, lambda value=text: self.last_heard.set(f"🎤 Last Heard: {value}"))
                        self._handle_command(text)
                    except sr.WaitTimeoutError:
                        continue
                    except sr.UnknownValueError:
                        continue
        except Exception as exc:
            self._set_status(f"Microphone error: {exc}")
            self.mic_active = False

    def _submit_command(self) -> None:
        text = self.command_entry.get().strip()
        if text:
            self.command_entry.delete(0, "end")
            self._handle_command(text)

    def _handle_command(self, text: str) -> None:
        lowered = text.lower().strip()
        if lowered.startswith("jarvis "):
            lowered = lowered[7:].strip()
        if lowered in ("stop listening", "stop"):
            self.mic_stop_event.set()
            self.mic_active = False
            self._speak("Listening stopped")
        elif "open " in lowered:
            app = lowered.split("open ", 1)[1].strip()
            self._launch_target(app)
        elif "pc status" in lowered:
            self._speak(
                f"CPU is {psutil.cpu_percent()} percent. "
                f"Memory usage is {psutil.virtual_memory().percent} percent."
            )
        elif "flush internet" in lowered:
            self._flush_internet()
        elif lowered == "new line":
            self.keyboard.press(Key.enter)
            self.keyboard.release(Key.enter)
            self._speak("New line")
        else:
            self._ask_ai(text)

    def _launch_target(self, target: str) -> None:
        aliases = {
            "notepad": ("notepad.exe",),
            "calculator": ("calc.exe",),
            "task manager": ("taskmgr.exe",),
            "chrome": ("chrome.exe",),
        }
        command = aliases.get(target)
        if not command:
            self._speak(f"I could not match {target}")
            return
        try:
            subprocess.Popen(command, shell=False)
            self._speak(f"Opening {target}")
        except Exception as exc:
            self._speak(f"Unable to open {target}: {exc}")

    def _flush_internet(self) -> None:
        try:
            subprocess.run(
                ["ipconfig", "/flushdns"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=15,
            )
            self._speak("DNS cache flushed")
        except Exception as exc:
            self._speak(f"Unable to flush DNS: {exc}")

    def _ask_ai(self, text: str) -> None:
        def worker() -> None:
            try:
                prompt = urllib.parse.quote(f"{SYSTEM_PROMPT}\n\nUser: {text}")
                response = requests.get(
                    f"https://text.pollinations.ai/{prompt}",
                    params={"model": "openai", "stream": "true"},
                    stream=True,
                    timeout=(10, 60),
                )
                response.raise_for_status()
                reply = ""
                for chunk in response.iter_content(chunk_size=16, decode_unicode=True):
                    if not chunk:
                        continue
                    reply += chunk
                    for word in chunk.split():
                        self.after(0, lambda value=word: self._append_chat(f"{value} "))
                        time.sleep(0.045)
                self.after(0, lambda: self._append_chat("\n"))
                self._speak(reply[-1200:])
            except Exception as exc:
                self._append_chat(f"\nAI unavailable: {exc}\n")
                self._speak("The AI portal is unavailable")

        threading.Thread(target=worker, daemon=True).start()

    def _append_chat(self, text: str) -> None:
        self.chat.configure(state="normal")
        self.chat.insert("end", text)
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def open_webview(self) -> None:
        if self._webview_window is not None:
            try:
                self._webview_window.restore()
                self._webview_window.show()
                return
            except Exception:
                pass

        def create() -> None:
            html = """
            <html><head><meta charset='utf-8'><style>
            body{margin:0;background:#070b14;color:#f8fafc;font-family:Segoe UI;
            display:grid;place-items:center}main{width:min(92vw,900px)}
            h1{color:#38bdf8}.card{background:#0f172a;border:1px solid #1e3a5f;
            border-radius:18px;padding:24px}input{width:78%;padding:14px;
            background:#070b14;color:white;border:1px solid #06b6d4;border-radius:10px}
            button{padding:14px;background:#06b6d4;border:0;border-radius:10px}
            #reply{white-space:pre-wrap;margin-top:20px;line-height:1.5}
            </style></head><body><main><h1>JarvisXD WebView2 Core</h1>
            <div class='card'><input id='q' placeholder='Ask JarvisXD...'>
            <button onclick='ask()'>Send</button><div id='reply'></div></div></main>
            <script>
            async function ask(){const q=document.querySelector('#q').value;
            const r=document.querySelector('#reply');r.textContent='Thinking...';
            const u='https://text.pollinations.ai/'+encodeURIComponent(q)+'?model=openai';
            const x=await fetch(u);r.textContent=await x.text();}
            </script></body></html>
            """
            self._webview_window = webview.create_window(
                "JarvisXD WebView2 Core",
                html=html,
                width=960,
                height=680,
                frameless=False,
                easy_drag=True,
                background_color="#070B14",
            )
            webview.start(gui="edgechromium", private_mode=False)

        threading.Thread(target=create, daemon=True).start()
        self._set_status("WebView2 AI portal opening")

    def _speech_worker(self) -> None:
        while not self.stop_event.is_set():
            try:
                text = self.speech_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                if pythoncom is not None:
                    pythoncom.CoInitialize()
                engine = pyttsx3.init()
                engine.say(text)
                engine.runAndWait()
                engine.stop()
            except Exception as exc:
                self._set_status(f"TTS error: {exc}")
            finally:
                if pythoncom is not None:
                    pythoncom.CoUninitialize()

    def _speak(self, text: str) -> None:
        self.speech_queue.put(str(text))

    def _refresh_windows(self) -> None:
        try:
            if sys.platform == "win32":
                import win32gui

                def callback(hwnd, windows):
                    if win32gui.IsWindowVisible(hwnd):
                        title = win32gui.GetWindowText(hwnd)
                        if title:
                            windows.append((hwnd, title))

                windows = []
                win32gui.EnumWindows(callback, windows)
                self.active_title.set(windows[0][1] if windows else "No visible windows")
                for child in self.window_list.winfo_children():
                    child.destroy()
                for hwnd, title in windows[:30]:
                    ctk.CTkButton(
                        self.window_list,
                        text=title,
                        anchor="w",
                        fg_color=CARD,
                        command=lambda handle=hwnd: self._switch_window(handle),
                    ).pack(fill="x", padx=4, pady=2)
        except Exception as exc:
            self.active_title.set(f"Windows view unavailable: {exc}")
        self.after(5000, self._refresh_windows)

    def _switch_window(self, hwnd) -> None:
        try:
            import win32gui

            win32gui.ShowWindow(hwnd, 9)
            win32gui.SetForegroundWindow(hwnd)
        except Exception as exc:
            self._set_status(f"Window switch failed: {exc}")

    def _refresh_telemetry(self) -> None:
        self.cpu_value.set(psutil.cpu_percent() / 100)
        self.ram_value.set(psutil.virtual_memory().percent / 100)
        try:
            self.disk_value.set(psutil.disk_usage("/").percent / 100)
        except Exception:
            self.disk_value.set(0)
        self.after(1000, self._refresh_telemetry)

    def _animate_reactor(self) -> None:
        self.reactor.delete("all")
        cx, cy = 195, 135
        self.current_reactor_angle = (self.current_reactor_angle + 4) % 360
        for radius, width, alpha in ((105, 2, "#0E7490"), (82, 5, ACCENT), (58, 2, ACCENT_LIGHT)):
            self.reactor.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                outline=alpha, width=width,
            )
        for angle in range(0, 360, 45):
            radians = math.radians(angle + self.current_reactor_angle)
            x1 = cx + 68 * math.cos(radians)
            y1 = cy + 68 * math.sin(radians)
            x2 = cx + 92 * math.cos(radians)
            y2 = cy + 92 * math.sin(radians)
            self.reactor.create_line(x1, y1, x2, y2, fill=ACCENT_LIGHT, width=3)
        self.reactor.create_oval(cx - 26, cy - 26, cx + 26, cy + 26, fill=ACCENT)
        self.reactor.create_text(cx, cy, text="J", fill=ICE, font=("Segoe UI", 22, "bold"))
        self.after(16, self._animate_reactor)

    def _bind_shortcuts(self) -> None:
        def on_press(key):
            if key == Key.f8:
                self.toggle_mic()

        self.keyboard_listener = Listener(on_press=on_press)
        self.keyboard_listener.start()

    def _pin_mini(self) -> None:
        if self.mini_window is not None:
            try:
                self.mini_window.destroy()
            except Exception:
                pass
            self.mini_window = None
            return
        mini = ctk.CTkToplevel(self)
        mini.geometry("320x74+40+40")
        mini.overrideredirect(True)
        mini.configure(fg_color=CARD)
        ctk.CTkLabel(
            mini,
            text="J.A.R.V.I.S.",
            font=("Segoe UI", 18, "bold"),
            text_color=ACCENT_LIGHT,
        ).pack(side="left", padx=12)
        ctk.CTkButton(
            mini,
            text="Expand",
            command=lambda: (mini.destroy(), self.deiconify()),
            fg_color=ACCENT,
            text_color=OBSIDIAN,
        ).pack(side="right", padx=10)
        self.mini_window = mini

    def close_app(self) -> None:
        self.stop_event.set()
        self.mic_stop_event.set()
        self.mic_active = False
        try:
            self.keyboard_listener.stop()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    app = JarvisXD()
    app.mainloop()
