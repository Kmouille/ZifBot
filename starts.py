import queue, threading, time

from customtkinter import CTk, set_appearance_mode

from scripts.Affichage.menu_frame import MenuFrame
from scripts.Affichage.command_frame import CommandsFrame
from scripts.Affichage.config_frame import ConfigFrame, load_config
from scripts.Affichage.home_frame import HomeFrame
from scripts.Affichage.serveur_frame import ServeurFrame
from scripts.Affichage.password_access import Verification

import scripts.bot.starts_bot as bot

MAX_RESTARTS = 3    # limite pour l'option « redémarrer après une erreur »


class Window(CTk):
    def __init__(self):
        super().__init__()
        set_appearance_mode("dark")

        icon = "logo_plus_petit.ico"
        self.title("ZifBot config pannel")
        self.geometry("900x600")
        self.config(
            bg="#09090d",
            width=900,
            height=600,
        )
        self.resizable(width=False, height=False)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0)  # menu fixe
        self.grid_columnconfigure(1, weight=1)  # zone restante
        try:
            self.iconbitmap(str(icon))
        except Exception:
            pass  # icône introuvable ou non gérée par le système

        # État partagé avec les pages (lu par HomeFrame, CommandsFrame...)
        self.bot_running = False
        self.started_at = None
        self.command_count = 0
        self.command_discord = 0
        self.stop_requested = False  # vrai si l'utilisateur a demandé l'arrêt

        # Le bot tourne dans un thread : il écrit dans cette file, l'UI la vide.
        # La file accepte des textes (logs) ou des fonctions (à exécuter côté UI).
        self.bot_logs = queue.Queue()

        self.frames = {
            "home": HomeFrame(self),
            "config": ConfigFrame(self),
            "cmd": CommandsFrame(self),
            "serveur": ServeurFrame(self),
        }
        self.menu = MenuFrame(self, self.frames)

        self.locked()

        if self.auto_lancer():
            self.after(200, self.start_bot)

    def on_unlocked(self):
        pass

    def locked(self):
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.display_bot_logs)
        self.password = Verification(self, on_success=self.on_unlocked)

    # ── Navigation / journal ───────────────────────────────────────────
    def show(self, name):
        self.menu.changer_main_frame(name)

    def log(self, text, level="info"):
        """À appeler depuis le thread de l'interface uniquement."""
        self.frames["cmd"].log_terminal(text, level)

    def bot_log(self, text):
        """Message venant du bot : couleur déduite du texte."""
        low = text.lower()
        level = "error" if low.startswith("erreur") else "ok" if "connecté" in low else "info"
        self.log(text, level)

    def command_discord_count(self, interaction, command):
        self.command_discord += 1

    def display_bot_logs(self):
        while True:
            try:
                item = self.bot_logs.get_nowait()
            except queue.Empty:
                break
            try:
                item() if callable(item) else self.bot_log(item)
            except Exception as e:
                print("Erreur UI :", e)

        self.after(100, self.display_bot_logs)

    def auto_lancer(self):
        return load_config()["auto_start"]

        # ── Démarrage / arrêt du bot ───────────────────────────────────────
    def toggle_bot(self):
        if self.bot_running:
            self.stop_requested = True
            self.log("Arrêt du bot…")
            bot.stop()
        else:
            self.start_bot()

    def start_bot(self):
        if self.bot_running:
            return
        self.stop_requested = False
        self.set_running(True)
        threading.Thread(target=self.run_bot, daemon=True).start()

    def run_bot(self):
        """Exécuté dans un thread : bot.start() bloque jusqu'à l'arrêt du bot."""
        restarts = 0
        while True:
            cfg = load_config()  # relue à chaque tour : les changements sont pris en compte
            try:
                ok = bot.start(
                    self.bot_logs.put,
                    command_callback = self.command_discord_count,
                    token=cfg["token"] or None,
                    prefix=cfg["prefix"],
                    activity=cfg["activity"] or None,
                    verbose=cfg["verbose_logs"],
                )
            except Exception as e:

                self.bot_logs.put(f"Erreur : {e}")
                ok = False

            # On ne relance que si le bot a planté, sans demande d'arrêt, et si l'option est active
            if ok is not False or self.stop_requested or not cfg["auto_restart"]:
                break
            restarts += 1
            if restarts > MAX_RESTARTS:
                self.bot_logs.put("Erreur : trop de redémarrages, abandon.")
                break
            self.bot_logs.put(f"Redémarrage dans 5 s ({restarts}/{MAX_RESTARTS})…")
            for _ in range(5):
                if self.stop_requested:
                    break
                time.sleep(1)
            if self.stop_requested:
                break

        self.bot_logs.put(lambda: self.set_running(False))

    def set_running(self, running):
        self.bot_running = running
        self.started_at = time.time() if running else None
        self.frames["home"].refresh(running)
        self.menu.set_status(running)

    def on_close(self):
        self.stop_requested = True
        if self.bot_running:
            bot.stop()
        self.destroy()


window = Window()
window.mainloop()