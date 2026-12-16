import customtkinter as ctk

from zifbot import token_store
from zifbot.panel import theme as t
from zifbot.settings import Settings, load_settings, save_settings, settings_path


class ConfigFrame(t.BasePage):
    def __init__(self, master, **kwargs):
        super().__init__(master, "Configuration", "Réglages du bot. Ils s'appliquent au prochain démarrage.", **kwargs)
        self.settings = load_settings()

        form = t.card(self)
        form.pack(fill="x", padx=32, pady=(16, 12))

        self.token_entry = self._field(form, "Token du bot", show="•")
        self.token_status = ctk.CTkLabel(form, text="", font=t.font(12), text_color=t.MUTED, anchor="w")
        self.token_status.pack(anchor="w", padx=24, pady=(4, 0))
        self.activity_entry = self._field(form, "Statut affiché", placeholder="Ex. : joue à Valorant")

        self.auto_start = self._switch(form, "Démarrer le bot au déverrouillage du panneau", pady=(18, 6))
        self.auto_restart = self._switch(form, "Redémarrer automatiquement après une erreur", pady=(6, 6))
        self.verbose_logs = self._switch(form, "Afficher les logs détaillés dans le terminal", pady=(6, 22))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=32)
        t.primary_button(buttons, "Enregistrer la configuration", self.save, width=220).pack(side="left", padx=(0, 10))
        t.secondary_button(buttons, "Annuler les modifications", self.fill_form, width=200).pack(
            side="left", padx=(0, 10)
        )
        t.secondary_button(buttons, "Effacer le token", self.clear_token, width=140).pack(side="left")

        self.feedback = ctk.CTkLabel(self, text="", font=t.font(13), text_color=t.OK, anchor="w", wraplength=560)
        self.feedback.pack(anchor="w", padx=32, pady=12)

        self.fill_form()

    def _field(self, parent, label, show=None, placeholder=""):
        ctk.CTkLabel(parent, text=label, font=t.font(13), text_color=t.MUTED).pack(anchor="w", padx=24, pady=(18, 4))
        entry = ctk.CTkEntry(
            parent, height=38, font=t.font(14), fg_color=t.BG, border_color=t.INPUT_BORDER,
            placeholder_text=placeholder, show=show,
        )
        entry.pack(anchor="w", padx=24, fill="x")
        return entry

    def _switch(self, parent, text, pady):
        switch = ctk.CTkSwitch(parent, text=text, font=t.font(14), progress_color=t.ACCENT)
        switch.pack(anchor="w", padx=24, pady=pady)
        return switch

    def _refresh_token_status(self):
        if token_store.token_from_environment():
            text = "Token fourni par la variable DISCORD_TOKEN : il est prioritaire."
        else:
            try:
                stored = token_store.stored_token()
            except token_store.TokenStoreError as error:
                text = str(error)
            else:
                text = (
                    "Un token est enregistré dans le trousseau du système. Laissez vide pour le garder."
                    if stored
                    else "Aucun token enregistré."
                )
        self.token_status.configure(text=text)

    def fill_form(self):
        self.settings = load_settings()
        self.token_entry.delete(0, "end")  # the stored token is never shown again
        self.activity_entry.delete(0, "end")
        self.activity_entry.insert(0, self.settings.activity)
        for switch, value in (
            (self.auto_start, self.settings.auto_start),
            (self.auto_restart, self.settings.auto_restart),
            (self.verbose_logs, self.settings.verbose_logs),
        ):
            (switch.select if value else switch.deselect)()
        self._refresh_token_status()
        self.feedback.configure(text="")

    def _show_error(self, text):
        self.feedback.configure(text=text, text_color=t.DANGER_TEXT)

    def save(self):
        new_token = self.token_entry.get().strip()
        if new_token and not token_store.looks_like_token(new_token):
            self._show_error(
                "Ce texte ne ressemble pas à un token de bot Discord (trois parties séparées par des points)."
            )
            return
        self.settings = Settings(
            activity=self.activity_entry.get().strip(),
            auto_start=bool(self.auto_start.get()),
            auto_restart=bool(self.auto_restart.get()),
            verbose_logs=bool(self.verbose_logs.get()),
        )
        try:
            save_settings(self.settings)
            if new_token:
                token_store.set_token(new_token)
        except OSError as error:
            self._show_error(f"Enregistrement impossible dans {settings_path()} : {error}")
            return
        except token_store.TokenStoreError as error:
            self._show_error(f"Réglages enregistrés, mais pas le token : {error}")
            return
        self.token_entry.delete(0, "end")
        self._refresh_token_status()
        self.feedback.configure(text="Configuration enregistrée.", text_color=t.OK)
        self.app.log("Configuration enregistrée.")

    def clear_token(self):
        t.confirm(
            self,
            "Effacer le token ?",
            "Le token sera supprimé du trousseau du système. Pour redémarrer le bot, il faudra le coller à nouveau "
            "depuis le portail développeur Discord.",
            "Effacer le token",
            self._clear_token_confirmed,
        )

    def _clear_token_confirmed(self):
        try:
            token_store.set_token("")
        except token_store.TokenStoreError as error:
            self._show_error(str(error))
            return
        self._refresh_token_status()
        self.feedback.configure(text="Token effacé du trousseau.", text_color=t.OK)
