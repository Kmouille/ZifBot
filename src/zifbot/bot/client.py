"""The Discord client: loads the cogs, syncs slash commands only when they changed, reports to a listener."""

import hashlib
import json
import logging
from collections.abc import Callable

import discord
from discord.ext import commands

from zifbot import paths
from zifbot.settings import Settings
from zifbot.storage import Storage

logger = logging.getLogger(__name__)

EXTENSIONS = ("zifbot.bot.cogs.tickets",)

# What the ticket system needs on a server: create and delete ticket channels, set who sees them, post and read.
INVITE_PERMISSIONS = discord.Permissions(
    view_channel=True,
    manage_channels=True,
    manage_roles=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
)


def invite_url(application_id: int) -> str:
    """Link a server admin opens to add the bot, with its slash commands and the permissions above."""
    return discord.utils.oauth_url(
        application_id, permissions=INVITE_PERMISSIONS, scopes=("bot", "applications.commands")
    )


COMMANDS_HASH_FILE_NAME = "commands.sha256"


class BotListener:
    """What the client reports. The controller overrides these; the headless runner keeps the defaults."""

    def on_ready(self, guild_count: int) -> None: ...

    def on_guild_count(self, guild_count: int) -> None: ...

    def on_command_used(self, command_name: str) -> None: ...


def bot_intents(transcripts_enabled: bool) -> discord.Intents:
    """No privileged intent by default. Ticket transcripts need Message Content, enabled in the developer portal."""
    intents = discord.Intents.default()
    intents.message_content = transcripts_enabled
    return intents


class ZifBot(commands.Bot):
    def __init__(self, listener: BotListener | None = None, settings: Settings | None = None, **kwargs):
        settings = settings or Settings()
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=bot_intents(settings.ticket_transcripts),
            activity=discord.Game(settings.activity) if settings.activity else None,
            **kwargs,
        )
        self.listener = listener or BotListener()
        self.transcripts_enabled = settings.ticket_transcripts
        self.storage: Storage | None = None

    async def setup_hook(self) -> None:
        self.storage = await Storage.open()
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

    async def close(self) -> None:
        await super().close()
        if self.storage is not None:
            await self.storage.close()
            self.storage = None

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


ClientFactory = Callable[[BotListener, Settings], ZifBot]


def create_client(listener: BotListener, settings: Settings) -> ZifBot:
    return ZifBot(listener=listener, settings=settings)
