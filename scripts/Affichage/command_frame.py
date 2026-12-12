import time
import customtkinter as ctk
import scripts.Affichage.theme as t

HELP_LINES = [
    ("help", "affiche cette aide"),
    ("status", "indique l'état du bot"),
    ("start", "démarre le bot"),
    ("stop", "arrête le bot"),
    ("clear", "vide le terminal"),
]


class CommandsFrame(t.BasePage):
    def __init__(self, master, **kwargs):
        super().__init__(master, "Commandes", "Terminal et aide sur les commandes disponibles.", **kwargs)
        self.window = master

        t.secondary_button(self.header, "Aide", self.show_help, width=90).place(relx=1.0, rely=0.5, anchor="e")

        self.terminal = ctk.CTkTextbox(
            self, state="disabled", fg_color="#0a0a11", text_color=t.TEXT, font=t.mono(13),
            corner_radius=12, border_width=1, border_color=t.BORDER, wrap="word",
        )
        self.terminal.pack(fill="both", expand=True, padx=32, pady=(16, 10))

        # Couleurs des niveaux de log (via le widget tk sous-jacent)
        tk_text = self.terminal._textbox
        tk_text.tag_config("time", foreground=t.MUTED)
        tk_text.tag_config("info", foreground=t.TEXT)
        tk_text.tag_config("ok", foreground=t.OK)
        tk_text.tag_config("error", foreground=t.DANGER)
        tk_text.tag_config("input", foreground="#8f9bff")

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=32, pady=(0, 24))
        self.entry = ctk.CTkEntry(
            row, height=40, font=t.mono(13), fg_color=t.CARD, border_color=t.BORDER,
            placeholder_text="Tapez une commande (help pour la liste)",
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.entry.bind("<Return>", lambda _e: self.submit())
        t.primary_button(row, "Envoyer", self.submit, width=100, height=40).pack(side="left")

        self.log_terminal("Terminal prêt. Tapez « help » pour voir les commandes.")

    # ── Terminal ───────────────────────────────────────────────────────
    def log_terminal(self, text, level="info"):
        self.terminal.configure(state="normal")
        stamp = time.strftime("%H:%M:%S")
        self.terminal._textbox.insert("end", f"{stamp}  ", "time")
        self.terminal._textbox.insert("end", text + "\n", level)
        self.terminal.configure(state="disabled")
        self.terminal.see("end")

    def clear(self):
        self.terminal.configure(state="normal")
        self.terminal.delete("1.0", "end")
        self.terminal.configure(state="disabled")

    def show_help(self):
        self.log_terminal("Commandes disponibles :")
        for name, desc in HELP_LINES:
            self.log_terminal(f"  {name:<8} {desc}")

    # ── Saisie ─────────────────────────────────────────────────────────
    def submit(self):
        cmd = self.entry.get().strip().lower()
        if not cmd:
            return
        self.entry.delete(0, "end")
        self.log_terminal(f"> {cmd}", "input")
        self.window.command_count += 1

        if cmd == "help":
            self.show_help()
        elif cmd == "clear":
            self.clear()
        elif cmd == "status":
            self.log_terminal("Bot en ligne." if self.window.bot_running else "Bot hors ligne.")
        elif cmd == "start":
            if self.window.bot_running:
                self.log_terminal("Le bot est déjà démarré.", "error")
            else:
                self.window.toggle_bot()
        elif cmd == "stop":
            if not self.window.bot_running:
                self.log_terminal("Le bot est déjà arrêté.", "error")
            else:
                self.window.toggle_bot()
        else:
            self.log_terminal(f"Commande inconnue : « {cmd} ». Tapez « help ».", "error")