import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
from datetime import datetime

from chat_fetcher import YouTubeChatFetcher, replace_emoji_shortcodes
from overlay_server import OverlayServer


class YouTubeOBSApp:
    def __init__(self, root):
        self.root = root
        self.root.title("YouTube Stream Chat -> OBS")
        self.root.geometry("820x660")
        self.root.minsize(720, 560)
        self.root.configure(bg="#0f172a")

        self.server_port = 8765
        self.server = OverlayServer(host="127.0.0.1", port=self.server_port)
        self.fetcher = YouTubeChatFetcher(
            on_message=self._on_chat_message,
            on_status=self._on_status_change,
            on_error=self._on_error,
        )
        self.message_count = 0

        self.url_var = tk.StringVar()
        self.obs_url_var = tk.StringVar(value=f"http://127.0.0.1:{self.server_port}/obs")
        self.status_var = tk.StringVar(value="Kutish holatida")
        self.count_var = tk.StringVar(value="Xabarlar: 0")
        self.theme_var = tk.StringVar(value="glass")
        self.font_size_var = tk.IntVar(value=18)
        self.max_messages_var = tk.IntVar(value=25)
        self.show_timestamps_var = tk.BooleanVar(value=False)

        self._setup_styles()
        self._build_ui()
        self._start_server()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#0f172a")
        style.configure("Card.TFrame", background="#1e293b")
        style.configure("TLabel", background="#0f172a", foreground="#e2e8f0", font=("Segoe UI", 10))
        style.configure("Card.TLabel", background="#1e293b", foreground="#e2e8f0", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#0f172a", foreground="#f8fafc", font=("Segoe UI", 16, "bold"))
        style.configure("Section.TLabel", background="#1e293b", foreground="#94a3b8", font=("Segoe UI", 9, "bold"))
        style.configure("TCheckbutton", background="#1e293b", foreground="#e2e8f0", font=("Segoe UI", 10))
        style.map("TCheckbutton", background=[("active", "#1e293b")])
        style.configure("TCombobox", fieldbackground="#0f172a", background="#334155", foreground="#f8fafc")

    def _build_ui(self):
        main = tk.Frame(self.root, bg="#0f172a", padx=18, pady=16)
        main.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(main, bg="#0f172a")
        header.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            header,
            text="YouTube Live Chat -> OBS Overlay",
            bg="#0f172a",
            fg="#f8fafc",
            font=("Segoe UI", 16, "bold"),
        ).pack(side=tk.LEFT)

        status_box = tk.Frame(header, bg="#1e293b", padx=10, pady=4)
        status_box.pack(side=tk.RIGHT)
        self.status_dot = tk.Label(status_box, text="●", bg="#1e293b", fg="#94a3b8", font=("Segoe UI", 11))
        self.status_dot.pack(side=tk.LEFT, padx=(0, 6))
        tk.Label(status_box, textvariable=self.status_var, bg="#1e293b", fg="#f8fafc", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)

        stream_card = tk.Frame(main, bg="#1e293b", padx=14, pady=12)
        stream_card.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            stream_card,
            text="YOUTUBE STREAM URL",
            bg="#1e293b",
            fg="#94a3b8",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        url_row = tk.Frame(stream_card, bg="#1e293b")
        url_row.pack(fill=tk.X, pady=(0, 10))

        self.url_entry = tk.Entry(
            url_row,
            textvariable=self.url_var,
            bg="#0f172a",
            fg="#f8fafc",
            insertbackground="#f8fafc",
            relief=tk.FLAT,
            font=("Segoe UI", 11),
        )
        self.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7, padx=(0, 8))

        tk.Button(
            url_row,
            text="Paste",
            command=self._paste_url,
            bg="#334155",
            fg="#f8fafc",
            activebackground="#475569",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=6,
            font=("Segoe UI", 10),
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.start_btn = tk.Button(
            url_row,
            text="Boshlash",
            command=self._start_chat,
            bg="#10b981",
            fg="#052e16",
            activebackground="#34d399",
            activeforeground="#052e16",
            relief=tk.FLAT,
            padx=16,
            pady=6,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_btn = tk.Button(
            url_row,
            text="To'xtatish",
            command=self._stop_chat,
            bg="#ef4444",
            fg="#ffffff",
            activebackground="#f87171",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=14,
            pady=6,
            font=("Segoe UI", 10, "bold"),
            state=tk.DISABLED,
            cursor="hand2",
        )
        self.stop_btn.pack(side=tk.LEFT)

        obs_row = tk.Frame(stream_card, bg="#1e293b")
        obs_row.pack(fill=tk.X)

        tk.Label(
            obs_row,
            text="OBS Browser Source URL:",
            bg="#1e293b",
            fg="#cbd5e1",
            font=("Segoe UI", 10),
        ).pack(side=tk.LEFT, padx=(0, 8))

        obs_entry = tk.Entry(
            obs_row,
            textvariable=self.obs_url_var,
            state="readonly",
            readonlybackground="#0f172a",
            fg="#38bdf8",
            relief=tk.FLAT,
            font=("Consolas", 10, "bold"),
        )
        obs_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5, padx=(0, 8))

        tk.Button(
            obs_row,
            text="Nusxa olish",
            command=self._copy_obs_url,
            bg="#3b82f6",
            fg="#ffffff",
            activebackground="#60a5fa",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            obs_row,
            text="Brauzerda ochish",
            command=self._open_in_browser,
            bg="#334155",
            fg="#f8fafc",
            activebackground="#475569",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side=tk.LEFT)

        settings_card = tk.Frame(main, bg="#1e293b", padx=14, pady=10)
        settings_card.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            settings_card,
            text="OBS OVERLAY SOZLAMALARI",
            bg="#1e293b",
            fg="#94a3b8",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 8))

        controls = tk.Frame(settings_card, bg="#1e293b")
        controls.pack(fill=tk.X)

        tk.Label(controls, text="Mavzu:", bg="#1e293b", fg="#e2e8f0", font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 6))
        theme_box = ttk.Combobox(
            controls,
            textvariable=self.theme_var,
            values=("glass", "dark", "minimal"),
            state="readonly",
            width=10,
        )
        theme_box.pack(side=tk.LEFT, padx=(0, 14))
        theme_box.bind("<<ComboboxSelected>>", lambda e: self._apply_overlay_config())

        tk.Label(controls, text="Shrift:", bg="#1e293b", fg="#e2e8f0", font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 6))
        font_spin = tk.Spinbox(
            controls,
            from_=12,
            to=36,
            textvariable=self.font_size_var,
            width=4,
            command=self._apply_overlay_config,
            bg="#0f172a",
            fg="#f8fafc",
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        font_spin.pack(side=tk.LEFT, padx=(0, 14))

        tk.Label(controls, text="Max xabar:", bg="#1e293b", fg="#e2e8f0", font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 6))
        max_spin = tk.Spinbox(
            controls,
            from_=5,
            to=50,
            textvariable=self.max_messages_var,
            width=4,
            command=self._apply_overlay_config,
            bg="#0f172a",
            fg="#f8fafc",
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        max_spin.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Checkbutton(
            controls,
            text="Vaqt",
            variable=self.show_timestamps_var,
            command=self._apply_overlay_config,
        ).pack(side=tk.LEFT, padx=(0, 14))

        tk.Button(
            controls,
            text="Test xabar",
            command=self._send_test_message,
            bg="#8b5cf6",
            fg="#ffffff",
            activebackground="#a78bfa",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(6, 0))

        tk.Button(
            controls,
            text="Tozalash",
            command=self._clear_chat,
            bg="#475569",
            fg="#f8fafc",
            activebackground="#64748b",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        log_card = tk.Frame(main, bg="#1e293b", padx=14, pady=12)
        log_card.pack(fill=tk.BOTH, expand=True)

        log_header = tk.Frame(log_card, bg="#1e293b")
        log_header.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            log_header,
            text="JONLI CHAT OQIMI",
            bg="#1e293b",
            fg="#94a3b8",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT)

        tk.Label(
            log_header,
            textvariable=self.count_var,
            bg="#1e293b",
            fg="#cbd5e1",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.RIGHT)

        text_frame = tk.Frame(log_card, bg="#0f172a")
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.chat_log = tk.Text(
            text_frame,
            bg="#0f172a",
            fg="#e2e8f0",
            relief=tk.FLAT,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Segoe UI", 10),
            padx=10,
            pady=10,
        )
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.chat_log.yview)
        self.chat_log.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.chat_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.chat_log.tag_config("author", foreground="#60a5fa", font=("Segoe UI", 10, "bold"))
        self.chat_log.tag_config("owner", foreground="#fbbf24", font=("Segoe UI", 10, "bold"))
        self.chat_log.tag_config("mod", foreground="#34d399", font=("Segoe UI", 10, "bold"))
        self.chat_log.tag_config("amount", foreground="#fb923c", font=("Segoe UI", 10, "bold"))
        self.chat_log.tag_config("time", foreground="#64748b", font=("Segoe UI", 9))
        self.chat_log.tag_config("system", foreground="#fbbf24", font=("Segoe UI", 10, "bold"))

    def _start_server(self):
        try:
            self.server.start()
        except Exception as exc:
            messagebox.showerror("Server xatoligi", f"Local server ishga tushmadi:\n{exc}")

    def _paste_url(self):
        try:
            clip = self.root.clipboard_get()
            self.url_var.set(clip.strip())
        except tk.TclError:
            pass

    def _copy_obs_url(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.obs_url_var.get())
        self.root.update()

    def _open_in_browser(self):
        webbrowser.open(self.obs_url_var.get())

    def _start_chat(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Diqqat", "Iltimos, YouTube stream URL manzilini kiriting.")
            return
        started = self.fetcher.start(url)
        if started:
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)

    def _stop_chat(self):
        self.fetcher.stop()
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

    def _apply_overlay_config(self):
        try:
            font_size = int(self.font_size_var.get())
        except (ValueError, tk.TclError):
            font_size = 18
        try:
            max_messages = int(self.max_messages_var.get())
        except (ValueError, tk.TclError):
            max_messages = 25
        self.server.update_config(
            {
                "theme": self.theme_var.get(),
                "fontSize": max(12, min(36, font_size)),
                "maxMessages": max(5, min(50, max_messages)),
                "showTimestamps": bool(self.show_timestamps_var.get()),
            }
        )

    def _send_test_message(self):
        sample = {
            "id": str(datetime.now().timestamp()),
            "author": "Test Tomoshabin",
            "message": "Salom! OBS chat overlay muvaffaqiyatli ishlayapti!",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "amount": None,
            "is_owner": False,
            "is_moderator": False,
            "is_member": True,
        }
        self._on_chat_message(sample)

    def _clear_chat(self):
        self.server.clear_messages()
        self.message_count = 0
        self.count_var.set("Xabarlar: 0")
        self.chat_log.config(state=tk.NORMAL)
        self.chat_log.delete("1.0", tk.END)
        self.chat_log.config(state=tk.DISABLED)

    def _on_chat_message(self, data):
        self.server.push_message(data)
        self.root.after(0, self._append_log, data)

    def _append_log(self, data):
        self.message_count += 1
        self.count_var.set(f"Xabarlar: {self.message_count}")
        self.chat_log.config(state=tk.NORMAL)
        author_tag = "author"
        if data.get("is_owner"):
            author_tag = "owner"
        elif data.get("is_moderator"):
            author_tag = "mod"

        ts = data.get("timestamp") or ""
        if ts:
            self.chat_log.insert(tk.END, f"[{ts}] ", "time")
        self.chat_log.insert(tk.END, f"{data.get('author', 'User')}", author_tag)
        if data.get("amount"):
            self.chat_log.insert(tk.END, f" ({data['amount']})", "amount")
        self.chat_log.insert(tk.END, f": {replace_emoji_shortcodes(data.get('message', ''))}\n")
        self.chat_log.see(tk.END)
        self.chat_log.config(state=tk.DISABLED)

    def _on_status_change(self, status_text):
        self.root.after(0, self._update_status_ui, status_text)

    def _update_status_ui(self, status_text):
        self.status_var.set(status_text)
        if "Ulangan" in status_text:
            self.status_dot.config(fg="#10b981")
        elif "Ulanmoqda" in status_text:
            self.status_dot.config(fg="#f59e0b")
        elif "Xatolik" in status_text:
            self.status_dot.config(fg="#ef4444")
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
        elif "yakunlandi" in status_text.lower():
            self.status_dot.config(fg="#f59e0b")
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self._append_system_notice("Stream yakunlandi. Dastur ishlayapti, yangi stream URL kiritishingiz mumkin.")
            messagebox.showinfo("Stream yakunlandi", "Stream yakunlandi. Dastur ochiq qoldi va yangi stream uchun tayyor.")
        else:
            self.status_dot.config(fg="#94a3b8")
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)

    def _append_system_notice(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        self.chat_log.config(state=tk.NORMAL)
        self.chat_log.insert(tk.END, f"[{ts}] ", "time")
        self.chat_log.insert(tk.END, f"{text}\n", "system")
        self.chat_log.see(tk.END)
        self.chat_log.config(state=tk.DISABLED)

    def _on_error(self, message):
        self.root.after(0, lambda: messagebox.showerror("Xatolik", message))

    def _on_close(self):
        self.fetcher.stop()
        self.server.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = YouTubeOBSApp(root)
    root.report_callback_exception = lambda exc, val, tb: messagebox.showerror("Xatolik", str(val))
    root.mainloop()
