import queue, threading, time

from customtkinter import CTk, set_appearance_mode

from zifbot.panel.menu import MenuFrame
from zifbot.panel.pages.terminal import CommandsFrame
from zifbot.panel.pages.config import ConfigFrame
from zifbot.panel.pages.home import HomeFrame
from zifbot.panel.pages.servers import ServeurFrame
from zifbot.panel.lock import LockScreen
from zifbot.settings import load_settings
from zifbot import migrate, token_store

import zifbot.bot.runner as bot

MAX_RESTARTS = 3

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
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        try:
            self.iconbitmap(str(icon))
        except Exception:
            pass


        self.bot_running = False
        self.started_at = None
        self.command_count = 0
        self.command_discord = 0
        self.stop_requested = False



        self.bot_logs = queue.Queue()
        self.unlocked_once = False
        self.current_page = "home"

        self.frames = {
            "home": HomeFrame(self),
            "config": ConfigFrame(self),
            "cmd": CommandsFrame(self),
            "serveur": ServeurFrame(self),
        }
        self.menu = MenuFrame(self, self.frames)

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.display_bot_logs)
        for message in migrate.migrate_legacy_files():
            self.log(message)
        self.lock()

    # ── Verrouillage ───────────────────────────────────────────────────
    def lock(self):
        """Hide every page, so nothing behind the lock screen can be reached with Tab."""
        self.menu.grid_remove()
        for frame in self.frames.values():
            frame.grid_remove()
        LockScreen(self, on_unlocked=self.on_unlocked).show()

    def on_unlocked(self):
        self.menu.grid()
        for frame in self.frames.values():
            frame.grid()
        self.show(self.current_page)
        if not self.unlocked_once:
            self.unlocked_once = True
            if load_settings().auto_start:
                self.start_bot()

    # ── Navigation / journal ───────────────────────────────────────────
    def show(self, name):
        self.current_page = name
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
            cfg = load_settings()
            try:
                token = token_store.get_token()
            except token_store.TokenStoreError as error:
                self.bot_logs.put(f"Erreur : {error}")
                break
            try:
                ok = bot.start(
                    self.bot_logs.put,
                    command_callback=self.command_discord_count,
                    token=token,
                    activity=cfg.activity or None,
                    verbose=cfg.verbose_logs,
                )
            except Exception as e:

                self.bot_logs.put(f"Erreur : {e}")
                ok = False

            if ok is not False or self.stop_requested or not cfg.auto_restart:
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


def main():
    window = Window()
    window.mainloop()


if __name__ == "__main__":
    main()
