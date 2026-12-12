import customtkinter as ctk
import scripts.Affichage.theme as t


class MenuFrame(ctk.CTkFrame):
    ITEMS = [
        ("home", "Accueil"),
        ("config", "Configuration"),
        ("serveur", "Serveurs"),
        ("cmd", "Commandes"),
    ]

    def __init__(self, master, frames, **kwargs):
        super().__init__(master, width=230, corner_radius=0, fg_color=t.SIDEBAR, **kwargs)
        self.grid(row=0, column=0, sticky="nsew")
        self.grid_propagate(False)

        self.frames = frames
        self.buttons = {}

        ctk.CTkLabel(
            self, text="ZifBot", font=t.font(20, "bold"), text_color=t.TEXT, anchor="w"
        ).pack(fill="x", padx=24, pady=(28, 24))

        for key, label in self.ITEMS:
            btn = ctk.CTkButton(
                self, text=label, anchor="w", height=42, corner_radius=8,
                font=t.font(15), fg_color="transparent", text_color=t.MUTED,
                hover_color=t.CARD, command=lambda k=key: self.changer_main_frame(k),
            )
            btn.pack(fill="x", padx=16, pady=3)
            self.buttons[key] = btn

        # Indicateur d'état du bot, en bas de la barre
        self.status_box = ctk.CTkFrame(self, fg_color=t.CARD, corner_radius=10)
        self.status_box.pack(side="bottom", fill="x", padx=16, pady=20)
        self.status_dot = ctk.CTkLabel(self.status_box, text="●", text_color=t.DANGER, font=t.font(14))
        self.status_dot.pack(side="left", padx=(14, 6), pady=12)
        self.status_text = ctk.CTkLabel(
            self.status_box, text="Bot hors ligne", font=t.font(13), text_color=t.TEXT
        )
        self.status_text.pack(side="left", pady=12)

        self.status_box.bind("<Button-1>", lambda e: self.master.toggle_bot())
        self.status_dot.bind("<Button-1>", lambda e: self.master.toggle_bot())
        self.status_text.bind("<Button-1>", lambda e: self.master.toggle_bot())

        self.changer_main_frame("home")


    def changer_main_frame(self, frame):
        self.frames[frame].tkraise()
        for key, btn in self.buttons.items():
            active = key == frame
            btn.configure(
                fg_color=t.ACCENT if active else "transparent",
                text_color="#ffffff" if active else t.MUTED,
                hover_color=t.ACCENT_HOVER if active else t.CARD,
            )

    def set_status(self, running):
        self.status_dot.configure(text_color=t.OK if running else t.DANGER)
        self.status_text.configure(text="Bot en ligne" if running else "Bot hors ligne")