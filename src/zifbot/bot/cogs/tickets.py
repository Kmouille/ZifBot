"""Ticket system: members open private channels, staff handle them, closed tickets are logged."""

import asyncio
import io
import logging
import re
import time
from datetime import UTC, datetime

import discord
from discord import app_commands
from discord.ext import commands, tasks

from zifbot.storage import GuildSettings, Storage, Ticket

logger = logging.getLogger(__name__)

REASON_MAX_LENGTH = 200
TRANSCRIPT_MESSAGE_LIMIT = 5000
INACTIVITY_CHECK_MINUTES = 30
INACTIVITY_WARNING_SECONDS = 24 * 3600
EMBED_COLOUR = discord.Color.purple()
MISSING_MANAGE_ROLES = "Le bot a besoin de la permission « Gérer les rôles » sur le serveur pour changer les accès."

# The owner is also written in the channel topic, readable by people and used when the database has no row.
OWNER_TOPIC_PATTERN = re.compile(r"owner:(\d+)")
UNKNOWN_OWNER = 0  # a ticket from version 0.1 whose owner cannot be found: only staff can act on it


def owner_topic(member: discord.abc.User) -> str:
    return f"Ticket ouvert par {member} · owner:{member.id}"


def ticket_owner_id(channel: discord.abc.GuildChannel) -> int | None:
    topic = getattr(channel, "topic", None) or ""
    match = OWNER_TOPIC_PATTERN.search(topic)
    return int(match.group(1)) if match else None


def legacy_ticket_name(member: discord.abc.User) -> str:
    """How version 0.1 named a ticket channel (Discord may have rewritten some characters since)."""
    return f"ticket-{member.name}".lower().replace(" ", "-")


def looks_like_legacy_ticket(channel: discord.abc.GuildChannel) -> bool:
    """Version 0.1 tickets: named ticket-..., hidden from @everyone, no topic."""
    if not channel.name.startswith("ticket-") or ticket_owner_id(channel) is not None:
        return False
    return channel.overwrites_for(channel.guild.default_role).view_channel is False


def is_legacy_owner(channel: discord.abc.GuildChannel, member: discord.Member) -> bool:
    """In 0.1 only the owner, admins and the bot had a member overwrite: a non-admin who can view is the owner."""
    if channel.name == legacy_ticket_name(member):
        return True
    overwrite = channel.overwrites_for(member)
    return overwrite.view_channel is True and not member.guild_permissions.administrator and not member.bot


def find_open_ticket(guild: discord.Guild, member: discord.Member) -> discord.TextChannel | None:
    """A ticket the member owns, found from the channel itself (topic, or the 0.1 naming)."""
    for channel in guild.text_channels:
        if ticket_owner_id(channel) == member.id:
            return channel
        if looks_like_legacy_ticket(channel) and channel.name == legacy_ticket_name(member):
            return channel
    return None


def channel_owner_id(channel: discord.TextChannel, member: discord.Member) -> int | None:
    """Owner of a ticket without a database row; None when the channel is not a ticket."""
    owner_id = ticket_owner_id(channel)
    if owner_id is not None:
        return owner_id
    if looks_like_legacy_ticket(channel):
        return member.id if is_legacy_owner(channel, member) else UNKNOWN_OWNER
    return None


def ticket_channel_name(number: int) -> str:
    return f"ticket-{number:04d}"


def is_staff(member: discord.Member, channel: discord.abc.GuildChannel, settings: GuildSettings) -> bool:
    has_staff_role = settings.staff_role_id is not None and any(
        role.id == settings.staff_role_id for role in member.roles
    )
    return has_staff_role or channel.permissions_for(member).manage_channels


def can_close_ticket(
    member: discord.Member, channel: discord.abc.GuildChannel, settings: GuildSettings, owner_id: int | None
) -> bool:
    return owner_id == member.id or is_staff(member, channel, settings)


def utc_text(timestamp: float | datetime) -> str:
    moment = timestamp if isinstance(timestamp, datetime) else datetime.fromtimestamp(timestamp, UTC)
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def tickets_cog(client: discord.Client) -> "Tickets | None":
    cog = client.get_cog("Tickets") if isinstance(client, commands.Bot) else None
    return cog if isinstance(cog, Tickets) else None


# ── Views and forms ────────────────────────────────────────────────────
class TicketReasonModal(discord.ui.Modal, title="Ouvrir un ticket"):
    reason: discord.ui.TextInput = discord.ui.TextInput(
        label="Raison du ticket",
        style=discord.TextStyle.paragraph,
        placeholder="Décrivez votre demande en quelques mots.",
        max_length=REASON_MAX_LENGTH,
    )

    def __init__(self, cog: "Tickets"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await self.cog.create_ticket(interaction, str(self.reason.value).strip())


class TicketView(discord.ui.View):
    """Message posted by /tickets message. The custom_id is kept from 0.1, so old messages still work."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Créer un ticket", style=discord.ButtonStyle.primary, custom_id="create_ticket")
    async def create_ticket_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = tickets_cog(interaction.client)
        if cog is None or interaction.guild is None:
            await interaction.response.send_message("Le système de tickets est indisponible.", ephemeral=True)
            return
        await interaction.response.send_modal(TicketReasonModal(cog))


class ConfirmCloseView(discord.ui.View):
    def __init__(self, cog: "Tickets", channel: discord.TextChannel):
        super().__init__(timeout=60)
        self.cog = cog
        self.channel = channel

    @discord.ui.button(label="Fermer et supprimer le salon", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Fermeture du ticket…", view=None)
        await self.cog.close_ticket(self.channel, closed_by=interaction.user, reason="")

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Fermeture annulée.", view=None)


class TicketControlsView(discord.ui.View):
    """Buttons inside each ticket channel. Persistent: the ticket is found from the channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Prendre en charge", style=discord.ButtonStyle.secondary, custom_id="claim_ticket")
    async def claim_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = tickets_cog(interaction.client)
        if cog is not None:
            await cog.claim(interaction)

    @discord.ui.button(label="Fermer le ticket", style=discord.ButtonStyle.danger, custom_id="close_ticket")
    async def close_ticket_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = tickets_cog(interaction.client)
        if cog is not None:
            await cog.ask_close(interaction)


# ── The cog ────────────────────────────────────────────────────────────
class Tickets(commands.Cog):
    admin_group = app_commands.Group(
        name="tickets",
        description="Configurer le système de tickets",
        guild_only=True,
        default_permissions=discord.Permissions(administrator=True),
    )
    ticket_group = app_commands.Group(name="ticket", description="Gérer le ticket de ce salon", guild_only=True)

    def __init__(self, bot: commands.Bot, storage: Storage, transcripts_enabled: bool = False):
        self.bot = bot
        self.storage = storage
        self.transcripts_enabled = transcripts_enabled
        self.creation_locks: dict[tuple[int, int], asyncio.Lock] = {}
        self.closing_channel_ids: set[int] = set()

    async def cog_load(self) -> None:
        self.inactivity_check.start()

    async def cog_unload(self) -> None:
        self.inactivity_check.cancel()

    # ── Admin commands ─────────────────────────────────────────────────
    @admin_group.command(name="config", description="Équipe, catégorie, salon journal et fermeture automatique")
    @app_commands.describe(
        equipe="Rôle qui voit et traite tous les tickets",
        categorie="Catégorie où créer les salons de ticket",
        salon_journal="Salon où publier l'ouverture et la fermeture des tickets",
        jours_inactivite="Fermer un ticket sans message depuis ce nombre de jours (0 = jamais)",
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def configure(
        self,
        interaction: discord.Interaction,
        equipe: discord.Role | None = None,
        categorie: discord.CategoryChannel | None = None,
        salon_journal: discord.TextChannel | None = None,
        jours_inactivite: app_commands.Range[int, 0, 90] | None = None,
    ):
        if interaction.guild is None:  # the group is guild only: Discord never sends this from a DM
            return
        current = await self.storage.guild_settings(interaction.guild.id)
        updated = GuildSettings(
            guild_id=current.guild_id,
            staff_role_id=equipe.id if equipe else current.staff_role_id,
            category_id=categorie.id if categorie else current.category_id,
            log_channel_id=salon_journal.id if salon_journal else current.log_channel_id,
            inactivity_days=current.inactivity_days if jours_inactivite is None else jours_inactivite,
        )
        await self.storage.save_guild_settings(updated)
        await interaction.response.send_message(self._describe_settings(interaction.guild, updated), ephemeral=True)

    @staticmethod
    def _describe_settings(guild: discord.Guild, settings: GuildSettings) -> str:
        def named(item, fallback: str) -> str:
            return item.mention if item is not None else fallback

        role = guild.get_role(settings.staff_role_id) if settings.staff_role_id else None
        category = guild.get_channel(settings.category_id) if settings.category_id else None
        log_channel = guild.get_channel(settings.log_channel_id) if settings.log_channel_id else None
        inactivity = f"après {settings.inactivity_days} jour(s)" if settings.inactivity_days else "jamais"
        return (
            "Configuration des tickets :\n"
            f"- Équipe : {named(role, 'aucune (seuls les administrateurs voient les tickets)')}\n"
            f"- Catégorie : {category.name if category else 'aucune'}\n"
            f"- Salon journal : {named(log_channel, 'aucun')}\n"
            f"- Fermeture automatique : {inactivity}"
        )

    @admin_group.command(name="message", description="Publier ici le message pour ouvrir un ticket")
    @app_commands.checks.has_permissions(administrator=True)
    async def post_open_message(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        embed = discord.Embed(
            title="Ticket",
            description="Cliquez sur le bouton ci-dessous pour créer un ticket.",
            color=EMBED_COLOUR,
        )
        embed.set_footer(text="ZifBot - Ticket System")
        channel = interaction.channel
        if not isinstance(channel, discord.abc.Messageable):
            await interaction.followup.send("Impossible d'envoyer un message dans ce salon.", ephemeral=True)
            return
        try:
            await channel.send(embed=embed, view=TicketView())
        except discord.Forbidden:
            await interaction.followup.send("Le bot n'a pas le droit d'écrire dans ce salon.", ephemeral=True)
            return
        await interaction.delete_original_response()

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.MissingPermissions):
            await self._reply(interaction, "Il faut être administrateur pour utiliser cette commande.")
        else:
            raise error

    @staticmethod
    async def _reply(interaction: discord.Interaction, message: str) -> None:
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)

    # ── Opening ────────────────────────────────────────────────────────
    async def _open_ticket_channel(self, guild: discord.Guild, member: discord.Member) -> discord.TextChannel | None:
        for ticket in await self.storage.open_tickets_of(guild.id, member.id):
            channel = guild.get_channel(ticket.channel_id)
            if isinstance(channel, discord.TextChannel):
                return channel
            await self.storage.close_ticket(ticket.channel_id, None, "Salon supprimé")
        return find_open_ticket(guild, member)

    async def create_ticket(self, interaction: discord.Interaction, reason: str) -> None:
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            await interaction.response.send_message("Les tickets s'ouvrent sur un serveur.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)

        # One lock per member: a double submit must not create two tickets.
        lock = self.creation_locks.setdefault((guild.id, member.id), asyncio.Lock())
        async with lock:
            existing = await self._open_ticket_channel(guild, member)
            if existing is not None:
                await interaction.followup.send(f"Tu as déjà un ticket ouvert : {existing.mention}", ephemeral=True)
                return

            settings = await self.storage.guild_settings(guild.id)
            reading_and_writing = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True, attach_files=True
            )
            overwrites: dict = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                member: reading_and_writing,
                guild.me: discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True, manage_channels=True
                ),
            }
            staff_role = guild.get_role(settings.staff_role_id) if settings.staff_role_id else None
            if staff_role is not None:
                overwrites[staff_role] = reading_and_writing
            category = guild.get_channel(settings.category_id) if settings.category_id else None

            number = await self.storage.take_ticket_number(guild.id)
            try:
                channel = await guild.create_text_channel(
                    ticket_channel_name(number),
                    overwrites=overwrites,
                    category=category if isinstance(category, discord.CategoryChannel) else None,
                    topic=owner_topic(member),
                    reason=f"Ticket demandé par {member}",
                )
            except discord.Forbidden:
                await interaction.followup.send(
                    "Le bot n'a pas le droit de créer des salons. Prévenez un administrateur.", ephemeral=True
                )
                return
            except discord.HTTPException as error:
                logger.warning("Création du ticket n°%d impossible : %s", number, error)
                await interaction.followup.send(
                    "Discord a refusé de créer le salon du ticket (catégorie pleine ?). Prévenez un administrateur.",
                    ephemeral=True,
                )
                return
            await self.storage.add_ticket(guild.id, number, channel.id, member.id, reason)

        embed = discord.Embed(
            title=f"Ticket n°{number}", description=reason or "Sans raison donnée.", color=EMBED_COLOUR
        )
        embed.add_field(name="Demandé par", value=member.mention)
        try:
            await channel.send(
                content=staff_role.mention if staff_role else None,
                embed=embed,
                view=TicketControlsView(),
                allowed_mentions=discord.AllowedMentions(roles=True),
            )
        except discord.HTTPException as error:
            logger.warning("Message d'accueil du ticket n°%d impossible : %s", number, error)
        await interaction.followup.send(f"Ton ticket a été créé : {channel.mention}", ephemeral=True)
        await self._log(guild, settings, f"Ticket n°{number} ouvert par {member.mention} : {reason}")

    # ── In a ticket ────────────────────────────────────────────────────
    async def _ticket_context(
        self, interaction: discord.Interaction
    ) -> tuple[discord.TextChannel, discord.Member, GuildSettings, Ticket | None, int | None] | None:
        channel = interaction.channel
        member = interaction.user
        if not isinstance(channel, discord.TextChannel) or not isinstance(member, discord.Member):
            await self._reply(interaction, "Cette action ne marche que dans un ticket.")
            return None
        ticket = await self.storage.ticket_by_channel(channel.id)
        owner_id = ticket.owner_id if ticket else channel_owner_id(channel, member)
        if owner_id is None:
            await self._reply(interaction, "Ce salon n'est pas un ticket.")
            return None
        settings = await self.storage.guild_settings(channel.guild.id)
        return channel, member, settings, ticket, owner_id

    async def claim(self, interaction: discord.Interaction) -> None:
        context = await self._ticket_context(interaction)
        if context is None:
            return
        channel, member, settings, ticket, _owner_id = context
        if not is_staff(member, channel, settings):
            await self._reply(interaction, "Seule l'équipe du serveur peut prendre un ticket en charge.")
            return
        if ticket is not None and ticket.claimed_by == member.id:
            await self._reply(interaction, "Tu as déjà pris ce ticket en charge.")
            return
        await self.storage.claim(channel.id, member.id)
        await interaction.response.send_message(f"{member.mention} prend en charge ce ticket.")

    async def ask_close(self, interaction: discord.Interaction) -> None:
        context = await self._ticket_context(interaction)
        if context is None:
            return
        channel, member, settings, _ticket, owner_id = context
        if not can_close_ticket(member, channel, settings, owner_id):
            await self._reply(interaction, "Seuls l'auteur du ticket et l'équipe du serveur peuvent le fermer.")
            return
        await interaction.response.send_message(
            "Fermer ce ticket ? Le salon et ses messages seront supprimés.",
            view=ConfirmCloseView(self, channel),
            ephemeral=True,
        )

    @ticket_group.command(name="fermer", description="Fermer ce ticket")
    @app_commands.describe(raison="Pourquoi le ticket est fermé (visible dans le salon journal)")
    async def close_command(self, interaction: discord.Interaction, raison: str = ""):
        context = await self._ticket_context(interaction)
        if context is None:
            return
        channel, member, settings, _ticket, owner_id = context
        if not can_close_ticket(member, channel, settings, owner_id):
            await self._reply(interaction, "Seuls l'auteur du ticket et l'équipe du serveur peuvent le fermer.")
            return
        await interaction.response.send_message("Fermeture du ticket…", ephemeral=True)
        await self.close_ticket(channel, closed_by=member, reason=raison[:REASON_MAX_LENGTH])

    @ticket_group.command(name="ajouter", description="Donner accès à ce ticket à un membre")
    async def add_member(self, interaction: discord.Interaction, membre: discord.Member):
        context = await self._ticket_context(interaction)
        if context is None:
            return
        channel, member, settings, _ticket, _owner_id = context
        if not is_staff(member, channel, settings):
            await self._reply(interaction, "Seule l'équipe du serveur peut ajouter un membre.")
            return
        try:
            await channel.set_permissions(
                membre, view_channel=True, send_messages=True, read_message_history=True, attach_files=True
            )
        except discord.Forbidden:
            await self._reply(interaction, MISSING_MANAGE_ROLES)
            return
        await interaction.response.send_message(f"{membre.mention} a été ajouté au ticket.")

    @ticket_group.command(name="retirer", description="Retirer l'accès d'un membre à ce ticket")
    async def remove_member(self, interaction: discord.Interaction, membre: discord.Member):
        context = await self._ticket_context(interaction)
        if context is None:
            return
        channel, member, settings, _ticket, owner_id = context
        if not is_staff(member, channel, settings):
            await self._reply(interaction, "Seule l'équipe du serveur peut retirer un membre.")
            return
        if membre.id == owner_id:
            await self._reply(interaction, "L'auteur du ticket ne peut pas être retiré. Fermez le ticket à la place.")
            return
        if membre.id == channel.guild.me.id:
            await self._reply(interaction, "Le bot doit garder l'accès au ticket pour pouvoir le fermer.")
            return
        try:
            await channel.set_permissions(membre, overwrite=None)
        except discord.Forbidden:
            await self._reply(interaction, MISSING_MANAGE_ROLES)
            return
        await interaction.response.send_message(f"{membre.mention} a été retiré du ticket.")

    # ── Closing ────────────────────────────────────────────────────────
    async def close_ticket(self, channel: discord.TextChannel, closed_by: discord.abc.User | None, reason: str) -> None:
        if channel.id in self.closing_channel_ids:
            return  # the button, /ticket fermer and auto-close can race: the first one wins
        self.closing_channel_ids.add(channel.id)
        try:
            await self._close_ticket(channel, closed_by, reason)
        finally:
            self.closing_channel_ids.discard(channel.id)

    async def _close_ticket(
        self, channel: discord.TextChannel, closed_by: discord.abc.User | None, reason: str
    ) -> None:
        ticket = await self.storage.ticket_by_channel(channel.id)
        settings = await self.storage.guild_settings(channel.guild.id)
        owner_id = ticket.owner_id if ticket else ticket_owner_id(channel)
        if owner_id == UNKNOWN_OWNER:
            owner_id = None

        lines: list[str] = []
        message_count = 0
        async for message in channel.history(limit=TRANSCRIPT_MESSAGE_LIMIT, oldest_first=True):
            message_count += 1
            if self.transcripts_enabled:
                attachments = " ".join(attachment.url for attachment in message.attachments)
                content = " ".join(part for part in (message.content, attachments) if part)
                lines.append(f"[{utc_text(message.created_at)}] {message.author} : {content}")

        title = f"Ticket n°{ticket.number} fermé" if ticket else f"Ticket {channel.name} fermé"
        embed = discord.Embed(title=title, color=EMBED_COLOUR)
        embed.add_field(name="Auteur", value=f"<@{owner_id}>" if owner_id else "inconnu")
        embed.add_field(name="Fermé par", value=closed_by.mention if closed_by else "fermeture automatique")
        embed.add_field(name="Messages", value=str(message_count))
        if ticket is not None:
            embed.add_field(name="Ouvert le", value=utc_text(ticket.created_at))
            embed.add_field(name="Motif d'ouverture", value=ticket.reason or "aucun", inline=False)
        embed.add_field(name="Raison de fermeture", value=reason or "aucune", inline=False)
        transcript = (
            discord.File(io.BytesIO("\n".join(lines).encode("utf-8")), filename=f"{channel.name}.txt")
            if self.transcripts_enabled
            else None
        )
        await self._log(channel.guild, settings, embed=embed, file=transcript)

        await self.storage.close_ticket(channel.id, closed_by.id if closed_by else None, reason)
        await channel.delete(reason=f"Ticket fermé par {closed_by or 'fermeture automatique'}")

    async def _log(
        self,
        guild: discord.Guild,
        settings: GuildSettings,
        text: str | None = None,
        embed: discord.Embed | None = None,
        file: discord.File | None = None,
    ) -> None:
        channel = guild.get_channel(settings.log_channel_id) if settings.log_channel_id else None
        if not isinstance(channel, discord.TextChannel):
            return
        try:
            await channel.send(
                content=text,
                embed=embed or discord.utils.MISSING,
                file=file or discord.utils.MISSING,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except discord.HTTPException as error:
            logger.warning("Journal des tickets impossible sur « %s » : %s", guild.name, error)

    # ── Inactivity ─────────────────────────────────────────────────────
    @tasks.loop(minutes=INACTIVITY_CHECK_MINUTES)
    async def inactivity_check(self) -> None:
        now = time.time()
        for ticket in await self.storage.open_tickets():
            try:
                await self._check_ticket_activity(ticket, now)
            except discord.HTTPException as error:
                logger.warning("Vérification d'inactivité du ticket n°%d impossible : %s", ticket.number, error)

    @inactivity_check.before_loop
    async def before_inactivity_check(self) -> None:
        await self.bot.wait_until_ready()

    async def _check_ticket_activity(self, ticket: Ticket, now: float) -> None:
        guild = self.bot.get_guild(ticket.guild_id)
        if guild is None or guild.unavailable:
            return  # the bot left the server, or Discord has an outage: its channel list is empty, not deleted
        settings = await self.storage.guild_settings(guild.id)
        channel = guild.get_channel(ticket.channel_id)
        if not isinstance(channel, discord.TextChannel):
            await self.storage.close_ticket(ticket.channel_id, None, "Salon supprimé")
            return
        if settings.inactivity_days <= 0:
            return
        if ticket.warning_message_id is not None and ticket.warned_at is not None:
            # Any message after the warning, whatever the clocks say, means someone answered.
            if channel.last_message_id not in (None, ticket.warning_message_id):
                await self.storage.mark_warned(channel.id, None, None)
            elif now - ticket.warned_at >= INACTIVITY_WARNING_SECONDS:
                await self.close_ticket(channel, closed_by=None, reason="Inactivité")
            return
        last_activity = (
            discord.utils.snowflake_time(channel.last_message_id).timestamp()
            if channel.last_message_id
            else ticket.created_at
        )
        if now - last_activity >= settings.inactivity_days * 86400:
            warning = await channel.send(
                f"<@{ticket.owner_id}> Ce ticket n'a pas eu de message depuis {settings.inactivity_days} jour(s). "
                "Il sera fermé dans 24 h sans nouvelle réponse."
            )
            await self.storage.mark_warned(channel.id, warning.created_at.timestamp(), warning.id)


async def setup(bot: commands.Bot) -> None:
    storage = getattr(bot, "storage", None)
    if not isinstance(storage, Storage):
        raise RuntimeError("Le stockage doit être ouvert avant de charger les tickets.")
    await bot.add_cog(Tickets(bot, storage, transcripts_enabled=bool(getattr(bot, "transcripts_enabled", False))))
    # Registered at every start so buttons on older messages keep working.
    bot.add_view(TicketView())
    bot.add_view(TicketControlsView())
