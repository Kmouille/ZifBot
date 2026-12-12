import asyncio
import logging
import discord
import os
from pathlib import Path
from dotenv import load_dotenv
from discord.ext import commands

client = None  # [AJOUT] bot en cours d'exécution, pour pouvoir l'arrêter depuis l'interface


class MonBot(commands.Bot):
    def __init__(self, log, command_callback=None, **kwargs):
        super().__init__(**kwargs)
        self.log = log
        self.command_callback = command_callback

    async def setup_hook(self):
        for extension in ['scripts.bot.cogs.ticket.ticket', "scripts.bot.cogs.nom_serveur"]:
            await self.load_extension(extension)
            self.log(f"Extension {extension} chargée.")
        await self.tree.sync()
        self.log("Commandes slash synchronisées.")

    async def on_app_command_completion(self, interaction, command):
        if self.command_callback:
            self.command_callback(interaction, command)

# [AJOUT] envoie les logs internes de discord.py vers le terminal de l'interface
class _TerminalHandler(logging.Handler):
    def __init__(self, send):
        super().__init__(level=logging.INFO)
        self.send = send
        self.setFormatter(logging.Formatter("[%(name)s] %(message)s"))

    def emit(self, record):
        self.send(self.format(record))


# [MODIF] paramètres optionnels, fournis par la page Configuration.
# Renvoie False uniquement si le bot a planté de façon inattendue
# (c'est ce qui déclenche le redémarrage automatique dans starts.py).
def start(log, token=None, prefix=None, activity=None, verbose=False, command_callback=None):
    global client
    load_dotenv(dotenv_path=Path(__file__).with_name(".env"))

    token = token or os.getenv("DISCORD_TOKEN")
    if not token:
        log("Erreur : DISCORD_TOKEN introuvable ")
        return True

    log("Démarrage du bot...")
    intents = discord.Intents.default()
    intents.message_content = True

    bot_client = MonBot(
        command_prefix=prefix or "!", intents=intents, log=log,
        activity=discord.Game(activity) if activity else None,
        command_callback=command_callback
    )
    client = bot_client

    @bot_client.event
    async def on_ready():
        log(f"Bot connecté : {bot_client.user}.")

    handler = None
    run_options = {}
    if verbose:
        handler = _TerminalHandler(log)
        logging.getLogger("discord").addHandler(handler)
        logging.getLogger("discord").setLevel(logging.INFO)
        run_options["log_handler"] = None  # évite le doublon avec la console

    clean = True
    try:
        bot_client.run(token, **run_options)
    except discord.LoginFailure:
        log("Erreur : token invalide.")
    except Exception as e:
        log(f"Erreur : {e}")
        clean = False
    finally:
        if handler:
            logging.getLogger("discord").removeHandler(handler)
        client = None
        log("Bot arrêté.")
    return clean


# [AJOUT] arrêt propre depuis un autre thread (bouton « Arrêter le bot »)
def stop():
    bot_client = client
    if bot_client is None or bot_client.is_closed():
        return
    try:
        asyncio.run_coroutine_threadsafe(bot_client.close(), bot_client.loop)
    except Exception:
        pass  # la boucle n'a pas encore démarré

def quitter_serveur(guild_id: int):
    bot_client = client
    if bot_client is None or bot_client.is_closed():
        return None
    cog = bot_client.get_cog("Serveurs")
    if cog is None:
        return None
    return asyncio.run_coroutine_threadsafe(
        cog.quitter_serveur(int(guild_id)), bot_client.loop
    )
