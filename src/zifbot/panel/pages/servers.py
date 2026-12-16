import zifbot.panel.theme as t
import customtkinter as ctk
import zifbot.bot.runner as bot


class ServeurCard(ctk.CTkFrame):
    # [CORRIGÉ] ajout du paramètre on_quitter (la fonction à appeler au clic)
    def __init__(self, master, nom, serveur_id, membres, on_quitter, icone=None, hauteur=60, **kwargs):
        super().__init__(master, corner_radius=8, fg_color=getattr(t, "CARD", "#1a1b26"), **kwargs)
        self.ouvert = False

        self.header = ctk.CTkFrame(self, height=hauteur, fg_color="transparent", corner_radius=8)
        self.header.pack(fill="x")
        self.header.pack_propagate(False)

        self.nom_server = ctk.CTkLabel(
            self.header, text=nom, text_color=t.TEXT, font=t.font(), anchor="w"
        )
        self.nom_server.pack(side="left", padx=16)

        self.header.bind("<Button 1>", lambda e: self.toggle())
        self.nom_server.bind("<Button 1>", lambda e: self.toggle())

        self.bouton = ctk.CTkButton(
            self.header, text="▼", width=32,
            fg_color=t.ACCENT, hover_color=t.ACCENT_HOVER, text_color="#ffffff",
            command=self.toggle,
        )
        self.bouton.pack(side="right", padx=12)

        self.details = ctk.CTkFrame(self, fg_color="transparent")
        ctk.CTkLabel(
            self.details,
            text=f"ID : {serveur_id}\nMembres : {membres}",
            text_color=t.TEXT, justify="left", anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 12))


        self.toggle_button = ctk.CTkButton(
            self.details, text="Retirer le bot du serveur", command=lambda: on_quitter(serveur_id, nom), width=170, fg_color=t.DANGER, hover_color="#ff7a87"
        )
        self.toggle_button.pack(anchor="w", padx=16, pady=(0, 12))

    def toggle(self):
        if self.ouvert:
            self.details.pack_forget()
            self.bouton.configure(text="▼")
        else:
            self.details.pack(fill="x")
            self.bouton.configure(text="▲")
        self.ouvert = not self.ouvert


class ServeurFrame(t.BasePage):
    def __init__(self, master, **kwargs):
        super().__init__(master, "Serveurs", "Listes des différents serveur du bot", **kwargs)

        self.btn = ctk.CTkButton(
            self, text="Actualiser", command=self.actualiser,
            fg_color=t.ACCENT, text_color="#ffffff", hover_color=t.ACCENT_HOVER,
        )
        self.btn.pack(pady=(8, 0))

        self.serveur_frames = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.serveur_frames.pack(fill="both", expand=True, padx=32, pady=(8, 24))


    def actualiser(self):
        for widget in self.serveur_frames.winfo_children():
            widget.destroy()

        client = bot.client
        if client is None or not client.is_ready():
            self.master.log("Le bot n'est pas connecté.", "error")
            return

        cog = client.get_cog("Serveurs")
        if cog is None:
            self.master.log("Le module Serveurs n'est pas chargé.", "error")
            return

        for s in cog.get_serveurs():
            self.serveur_list(s["id"], s["nom"], s["icone"], s["membres"])

    def serveur_list(self, serveur_id, nom, icone, membres):
        self.master.log(f"{serveur_id} | {nom} | {membres}")

        carte = ServeurCard(self.serveur_frames, nom, serveur_id, membres, self.quitter, icone)
        carte.pack(fill="x", pady=(0, 8))

    def quitter(self, id, nom):
        t.confirm(
            self,
            f"Retirer le bot de « {nom} » ?",
            f"Le bot quittera le serveur « {nom} ». Pour le remettre, un administrateur de ce serveur "
            "devra l'inviter à nouveau.",
            "Retirer le bot",
            lambda: self._quitter_confirme(id, nom),
        )

    def _quitter_confirme(self, id, nom):
        bot.quitter_serveur(id)
        self.master.log(f"le bot a quitté le serv {nom}")
        self.after(1500, self.actualiser)