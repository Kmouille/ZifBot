import json
import os
import customtkinter as ctk
import scripts.Affichage.theme as t

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
DEFAULTS = {"token": "", "prefix": "!", "activity": "", "auto_restart": True, "verbose_logs": False, "auto_start": True}


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return {**DEFAULTS, **json.load(f)}
    except (OSError, ValueError):
        return dict(DEFAULTS)


class ConfigFrame(t.BasePage):
    def __init__(self, master, **kwargs):
        super().__init__(master, "Configuration", "Réglages du bot, enregistrés dans config.json.", **kwargs)
        self.config_data = load_config()

        form = t.card(self)
        form.pack(fill="x", padx=32, pady=(16, 12))

        self.token_entry = self._field(form, "Token du bot", show="•", placeholder="Vide = DISCORD_TOKEN du fichier .env")
        self.prefix_entry = self._field(form, "Préfixe des commandes", width=120)
        self.activity_entry = self._field(form, "Statut affiché", placeholder="Ex. : joue à Valorant")

        self.auto_start = ctk.CTkSwitch(
            form, text="Lancé automatiquement le bot",
            font=t.font(14), progress_color=t.ACCENT,
        )
        self.auto_start.pack(anchor='w', padx=24, pady=(18, 6))
        self.auto_restart = ctk.CTkSwitch(
            form, text="Redémarrer automatiquement après une erreur",
            font=t.font(14), progress_color=t.ACCENT,
        )
        self.auto_restart.pack(anchor="w", padx=24, pady=(6, 6))
        self.verbose_logs = ctk.CTkSwitch(
            form, text="Afficher les logs détaillés dans le terminal",
            font=t.font(14), progress_color=t.ACCENT,
        )
        self.verbose_logs.pack(anchor="w", padx=24, pady=(6, 22))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=32)
        t.primary_button(buttons, "Enregistrer", self.save, width=140).pack(side="left", padx=(0, 10))
        t.secondary_button(buttons, "Annuler les modifications", self.fill_form, width=200).pack(side="left")

        self.feedback = ctk.CTkLabel(self, text="", font=t.font(13), text_color=t.OK)
        self.feedback.pack(anchor="w", padx=32, pady=12)

        self.fill_form()

    def _field(self, parent, label, width=None, show=None, placeholder=""):
        ctk.CTkLabel(parent, text=label, font=t.font(13), text_color=t.MUTED).pack(anchor="w", padx=24, pady=(18, 4))
        kw = {"width": width} if width else {}
        entry = ctk.CTkEntry(
            parent, height=38, font=t.font(14), fg_color=t.BG, border_color=t.BORDER,
            placeholder_text=placeholder, show=show, **kw,
        )
        entry.pack(anchor="w", padx=24, **({} if width else {"fill": "x"}))
        return entry

    def fill_form(self):
        c = self.config_data
        for entry, key in ((self.token_entry, "token"), (self.prefix_entry, "prefix"), (self.activity_entry, "activity")):
            entry.delete(0, "end")
            entry.insert(0, c[key])
        (self.auto_start.select if c["auto_start"] else self.auto_start.deselect)()
        (self.auto_restart.select if c["auto_restart"] else self.auto_restart.deselect)()
        (self.verbose_logs.select if c["verbose_logs"] else self.verbose_logs.deselect)()
        self.feedback.configure(text="")

    def save(self):
        prefix = self.prefix_entry.get().strip()
        if not prefix:
            self.feedback.configure(text="Le préfixe ne peut pas être vide.", text_color=t.DANGER)
            return
        self.config_data = {
            "token": self.token_entry.get().strip(),
            "prefix": prefix,
            "activity": self.activity_entry.get().strip(),
            "auto_start": bool(self.auto_start.get()),
            "auto_restart": bool(self.auto_restart.get()),
            "verbose_logs": bool(self.verbose_logs.get()),
        }
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, indent=2, ensure_ascii=False)
        except OSError as e:
            self.feedback.configure(text=f"Enregistrement impossible : {e}", text_color=t.DANGER)
            return
        self.feedback.configure(text="Configuration enregistrée.", text_color=t.OK)
        self.app.log("Configuration enregistrée.")