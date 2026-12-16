"""The Discord client: loads the cogs, syncs slash commands only when they changed, reports to a listener."""

import hashlib
import json
import logging
from collections.abc import Callable

import discord
from discord.ext import commands

from zifbot import paths

logger = logging.getLogger(__name__)

EXTENSIONS = ("zifbot.bot.cogs.tickets",)
COMMANDS_HASH_FILE_NAME = "commands.sha256"


class BotListener:
    """What the client reports. The controller overrides these; the headless runner keeps the defaults."""

    def on_ready(self, guild_count: int) -> None: ...

    def on_guild_count(self, guild_count: int) -> None: ...

    def on_command_used(self, command_name: str) -> None: ...


class ZifBot(commands.Bot):
    def __init__(self, listener: BotListener | None = None, activity_text: str = "", **kwargs):
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=discord.Intents.default(),  # no privileged intent: only slash commands and buttons
            activity=discord.Game(activity_text) if activity_text else None,
            **kwargs,
        )
        self.listener = listener or BotListener()

    async def setup_hook(self) -> None:
        for extension in EXTENSIONS:
            await self.load_extension(extension)
            logger.info("Extension %s chargée.", extension)
        await self.sync_commands_if_changed()

    def commands_signature(self) -> str:
        payload = sorted(
            (command.to_dict(self.tree) for command in self.tree.get_commands()), key=lambda item: item["name"]
        )
        # The application id is part of it: a new token for another bot application must sync again.
        signed = {"application_id": self.application_id, "commands": payload}
        return hashlib.sha256(json.dumps(signed, sort_keys=True).encode()).hexdigest()

    async def sync_commands_if_changed(self) -> None:
        """Global sync is slow and rate limited: do it only when the command definitions changed."""
        hash_file = paths.data_dir() / COMMANDS_HASH_FILE_NAME
        signature = self.commands_signature()
        if hash_file.exists() and hash_file.read_text(encoding="utf-8").strip() == signature:
            logger.info("Commandes slash inchangées, pas de synchronisation.")
            return
        await self.sync_commands()
        hash_file.write_text(signature, encoding="utf-8")

    async def sync_commands(self) -> int:
        synced = await self.tree.sync()
        logger.info("%d commande(s) slash synchronisée(s) avec Discord.", len(synced))
        return len(synced)

    async def on_ready(self) -> None:
        logger.info("Bot connecté : %s, sur %d serveur(s).", self.user, len(self.guilds))
        self.listener.on_ready(len(self.guilds))

    async def on_guild_join(self, guild: discord.Guild) -> None:
        logger.info("Ajouté au serveur « %s ».", guild.name)
        self.listener.on_guild_count(len(self.guilds))

    async def on_guild_remove(self, guild: discord.Guild) -> None:
        logger.info("Retiré du serveur « %s ».", guild.name)
        self.listener.on_guild_count(len(self.guilds))

    async def on_app_command_completion(self, interaction: discord.Interaction, command) -> None:
        self.listener.on_command_used(command.qualified_name)


ClientFactory = Callable[[BotListener, str], ZifBot]


def create_client(listener: BotListener, activity_text: str) -> ZifBot:
    return ZifBot(listener=listener, activity_text=activity_text)
