import os
import time
import customtkinter as ctk
from PIL import Image
import zifbot.panel.theme as t

HERE = os.path.dirname(os.path.abspath(__file__))


class HomeFrame(t.BasePage):
    def __init__(self, master, **kwargs):
        super().__init__(master, "Accueil", "Vue d'ensemble de votre bot.", **kwargs)

        # Bouton paramètres, en haut à droite (suit le redimensionnement)
        gear = Image.open(os.path.join(HERE, os.pardir, "assets", "gear.png")).convert("RGBA")
        self.gear_image = ctk.CTkImage(light_image=gear, dark_image=gear, size=(26, 26))
        self.button_param = ctk.CTkButton(
            self, image=self.gear_image, text="", width=44, height=44, corner_radius=10,
            fg_color=t.CARD, hover_color=t.CARD_HOVER, command=self.open_parametre,
        )
        self.button_param.place(relx=1.0, x=-32, y=30, anchor="ne")

        # Carte d'état
        self.status_card = t.card(self)
        self.status_card.pack(fill="x", padx=32, pady=(16, 12))

        left = ctk.CTkFrame(self.status_card, fg_color="transparent")
        left.pack(side="left", padx=24, pady=22)
        self.status_title = ctk.CTkLabel(left, text="Hors ligne", font=t.font(22, "bold"), text_color=t.DANGER)
        self.status_title.pack(anchor="w")
        self.status_hint = ctk.CTkLabel(
            left, text="Le bot est arrêté.", font=t.font(13), text_color=t.MUTED
        )
        self.status_hint.pack(anchor="w", pady=(2, 0))

        self.toggle_button = t.primary_button(
            self.status_card, "Démarrer le bot", self.toggle_bot, width=170
        )
        self.toggle_button.pack(side="right", padx=24)

        # Statistiques
        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.pack(fill="x", padx=32, pady=6)
        stats.grid_columnconfigure((0, 1, 2), weight=1, uniform="stats")

        self.uptime_value = self._stat(stats, 0, "Temps de fonctionnement", "—")
        self.commands_value = self._stat(stats, 1, "Commandes saisies", "0")
        self.command_discord_value = self._stat(stats,2, "Commandes sur discord", "0")

        # Accès rapides
        ctk.CTkLabel(
            self, text="Accès rapides", font=t.font(16, "bold"), text_color=t.TEXT
        ).pack(anchor="w", padx=32, pady=(20, 8))
        quick = ctk.CTkFrame(self, fg_color="transparent")
        quick.pack(fill="x", padx=32)

        t.secondary_button(quick, "Configurer le bot", lambda: master.show("config")).pack(side="left", padx=(0, 10))
        t.secondary_button(quick, "Ouvrir le terminal", lambda: master.show("cmd")).pack(side="left",padx=(0, 10))
        t.secondary_button(quick, "Vérouiller", lambda: self.app.locked()).pack(side="left")

        self._tick()

    def _stat(self, parent, col, label, value):
        box = t.card(parent)
        box.grid(row=0, column=col, sticky="nsew", padx=(0, 12) if col < 2 else 0)
        ctk.CTkLabel(box, text=label, font=t.font(13), text_color=t.MUTED).pack(anchor="w", padx=20, pady=(16, 0))
        val = ctk.CTkLabel(box, text=value, font=t.font(24, "bold"), text_color=t.TEXT)
        val.pack(anchor="w", padx=20, pady=(2, 16))
        return val

    # ── Actions ────────────────────────────────────────────────────────
    def toggle_bot(self):
        self.app.toggle_bot()

    def refresh(self, running):
        if running:
            self.status_title.configure(text="En ligne", text_color=t.OK)
            self.status_hint.configure(text="Le bot est en cours d'exécution.")
            self.toggle_button.configure(
                text="Arrêter le bot", fg_color=t.DANGER, hover_color="#ff7a87"
            )
        else:
            self.status_title.configure(text="Hors ligne", text_color=t.DANGER)
            self.status_hint.configure(text="Le bot est arrêté.")
            self.toggle_button.configure(
                text="Démarrer le bot", fg_color=t.ACCENT, hover_color=t.ACCENT_HOVER
            )

    def _tick(self):
        if self.app.bot_running and self.app.started_at:
            s = int(time.time() - self.app.started_at)
            self.uptime_value.configure(text=f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}")
        else:
            self.uptime_value.configure(text="—")
        self.commands_value.configure(text=str(self.app.command_count))
        self.command_discord_value.configure(text=str(self.app.command_discord))
        self.after(1000, self._tick)

    # ── Fenêtre des paramètres ─────────────────────────────────────────
    def open_parametre(self):
        if getattr(self, "param_window", None) and self.param_window.winfo_exists():
            self.param_window.focus()
            return

        win = ctk.CTkToplevel(self, fg_color=t.BG)
        self.param_window = win
        win.title("Paramètres")
        win.geometry("420x360")
        win.resizable(False, False)
        win.transient(self.winfo_toplevel())
        win.after(100, win.focus)

        ctk.CTkLabel(win, text="Paramètres de l'application", font=t.font(20, "bold"), text_color=t.TEXT).pack(
            anchor="w", padx=24, pady=(24, 12)
        )

        panel = ctk.CTkScrollableFrame(win, fg_color=t.CARD, corner_radius=12)
        panel.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        # Taille de l'interface
        ctk.CTkLabel(panel, text="Taille de l'interface", font=t.font(14), text_color=t.TEXT).pack(anchor="w", pady=(8, 4))
        scale = ctk.CTkOptionMenu(
            panel, values=["75%", "80%", "90%", "100%", "120%"], font=t.font(13),
            fg_color=t.CARD_HOVER, button_color=t.ACCENT, button_hover_color=t.ACCENT_HOVER,
            command=lambda v: ctk.set_widget_scaling(int(v[:-1]) / 100),
        )
        scale.set("100%")
        scale.pack(anchor="w")

        # Toujours au premier plan
        top = ctk.CTkSwitch(
            panel, text="Toujours au premier plan", font=t.font(14), progress_color=t.ACCENT,
            command=lambda: self.winfo_toplevel().attributes("-topmost", bool(top.get())),
        )
        if self.winfo_toplevel().attributes("-topmost"):
            top.select()
        top.pack(anchor="w", pady=(20, 4))