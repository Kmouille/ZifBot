import asyncio
import re

import discord
from discord import app_commands
from discord.ext import commands

# The ticket owner is stored in the channel topic. Only members who can manage channels can edit a topic.
OWNER_TOPIC_PATTERN = re.compile(r"owner:(\d+)")


def owner_topic(member: discord.abc.User) -> str:
    return f"Ticket ouvert par {member} · owner:{member.id}"


def ticket_owner_id(channel: discord.abc.GuildChannel) -> int | None:
    topic = getattr(channel, "topic", None) or ""
    match = OWNER_TOPIC_PATTERN.search(topic)
    return int(match.group(1)) if match else None


def find_open_ticket(guild: discord.Guild, member_id: int) -> discord.TextChannel | None:
    return next((channel for channel in guild.text_channels if ticket_owner_id(channel) == member_id), None)


def can_close_ticket(member: discord.Member, channel: discord.abc.GuildChannel) -> bool:
    return ticket_owner_id(channel) == member.id or channel.permissions_for(member).manage_channels


class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Créer un ticket", style=discord.ButtonStyle.primary, custom_id="create_ticket")
    async def create_ticket_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = interaction.client.get_cog("GererTicket")  # type: ignore[attr-defined]
        if not isinstance(cog, GererTicket):
            await interaction.response.send_message("Le système de tickets est indisponible.", ephemeral=True)
            return
        await cog.create_ticket(interaction)


class ConfirmCloseView(discord.ui.View):
    def __init__(self, channel: discord.TextChannel):
        super().__init__(timeout=60)
        self.channel = channel

    @discord.ui.button(label="Fermer et supprimer le salon", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Fermeture du ticket…", view=None)
        await self.channel.delete(reason=f"Ticket fermé par {interaction.user}")

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Fermeture annulée.", view=None)


class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Fermer le ticket", style=discord.ButtonStyle.danger, custom_id="close_ticket")
    async def close_ticket_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        member = interaction.user
        if not isinstance(channel, discord.TextChannel) or not isinstance(member, discord.Member):
            await interaction.response.send_message("Ce bouton ne marche que dans un ticket.", ephemeral=True)
            return
        if not can_close_ticket(member, channel):
            await interaction.response.send_message(
                "Seuls l'auteur du ticket et l'équipe du serveur peuvent le fermer.", ephemeral=True
            )
            return
        await interaction.response.send_message(
            "Fermer ce ticket ? Le salon et ses messages seront supprimés.",
            view=ConfirmCloseView(channel),
            ephemeral=True,
        )


class GererTicket(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.creation_locks: dict[tuple[int, int], asyncio.Lock] = {}

    @app_commands.command(name="open_ticket_message", description="Envoyer le message pour ouvrir un ticket")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    async def open_ticket_message(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        embed = discord.Embed(
            title="Ticket",
            description="Cliquez sur le bouton ci-dessous pour créer un ticket.",
            color=discord.Color.purple(),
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
            message = "Il faut être administrateur pour utiliser cette commande."
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        else:
            raise error

    async def create_ticket(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            await interaction.response.send_message(
                "Cette commande doit être utilisée sur un serveur.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)

        # One lock per member: a double click must not create two tickets.
        lock = self.creation_locks.setdefault((guild.id, member.id), asyncio.Lock())
        async with lock:
            existing = find_open_ticket(guild, member.id)
            if existing is not None:
                await interaction.followup.send(f"Tu as déjà un ticket ouvert : {existing.mention}", ephemeral=True)
                return

            overwrites: dict = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                member: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                guild.me: discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True, manage_channels=True
                ),
            }
            name = f"ticket-{member.name}"
            try:
                channel = await guild.create_text_channel(
                    name, overwrites=overwrites, topic=owner_topic(member), reason=f"Ticket demandé par {member}"
                )
            except discord.Forbidden:
                await interaction.followup.send(
                    "Le bot n'a pas le droit de créer des salons. Prévenez un administrateur.", ephemeral=True
                )
                return

        embed = discord.Embed(
            title=channel.name, description=f"Ticket demandé par {member.mention}", color=discord.Color.purple()
        )
        await channel.send(embed=embed, view=CloseTicketView())
        await interaction.followup.send(f"Ton ticket a été créé : {channel.mention}", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(GererTicket(bot))
    # Registered at every start so buttons on older messages keep working.
    bot.add_view(TicketView())
    bot.add_view(CloseTicketView())
