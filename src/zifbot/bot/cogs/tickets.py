import discord
from discord import app_commands
from discord.ext import commands


class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Créer un ticket",
        style=discord.ButtonStyle.primary,
        custom_id="create_ticket",
    )
    async def create_ticket_button(
            self,
            interaction: discord.Interaction,
            button: discord.ui.Button,
    ):
        cog = interaction.client.get_cog("GererTicket")

        if cog is None:
            await interaction.response.send_message(
                "Le système de tickets est indisponible.",
                ephemeral=True,
            )
            return

        await cog.create_ticket(interaction)


class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Fermer le ticket",
        style=discord.ButtonStyle.danger,
        custom_id="close_ticket",
    )
    async def close_ticket_button(
            self,
            interaction: discord.Interaction,
            button: discord.ui.Button,
    ):
        salon = interaction.channel

        await interaction.response.send_message(
            "Ce ticket va être fermé.",
            ephemeral=True,
        )
        await salon.delete(reason=f"Ticket fermé par {interaction.user}")


class GererTicket(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="open_ticket_message",
        description="Envoyer le message pour ouvrir un ticket",
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def open_ticket_message(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="Ticket",
            description="Cliquez sur le bouton ci-dessous pour créer un ticket.",
            color=discord.Color.purple(),
        )
        embed.set_footer(text="ZifBot - Ticket System")

        await interaction.channel.send(embed=embed, view=TicketView())
        # [FIX] on accuse réception puis on supprime la réponse, sans message intermédiaire
        await interaction.response.defer(ephemeral=True)
        await interaction.delete_original_response()

    # [AJOUT] sans ça, un non-admin ne reçoit aucune réponse (« échec de l'interaction »)
    async def cog_app_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message(
                "Il faut être administrateur pour utiliser cette commande.",
                ephemeral=True,
            )
        else:
            raise error


    async def create_ticket(self, interaction: discord.Interaction):
        guild = interaction.guild
        membre = interaction.user

        if guild is None:
            await interaction.response.send_message(
                "Cette commande doit être utilisée sur un serveur.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)  # [FIX] après la vérification

        # Évite qu'un membre ouvre plusieurs tickets en même temps.
        nom = f"ticket-{membre.name}".lower().replace(" ", "-")
        existant = discord.utils.get(guild.text_channels, name=nom)

        if existant is not None:
            await interaction.followup.send(  # [FIX] la réponse a déjà été différée
                f"Tu as déjà un ticket ouvert : {existant.mention}",
                ephemeral=True,
            )
            return

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            membre: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
            ),
        }

        bot_member = guild.me
        if bot_member is not None:
            overwrites[bot_member] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True,
            )

        for admin in guild.members:
            if admin.guild_permissions.administrator:
                overwrites[admin] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                )

        salon = await guild.create_text_channel(
            nom,
            overwrites=overwrites,
            reason=f"Ticket demandé par {membre}",
        )

        embed = discord.Embed(
            title=nom,
            description=f"Ticket demandé par {membre.mention}",
            color=discord.Color.purple(),
        )

        await salon.send(embed=embed, view=CloseTicketView())
        await interaction.followup.send(
            f"Ton ticket a été créé : {salon.mention}",
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(GererTicket(bot))

    # À enregistrer à chaque démarrage pour les anciens messages aussi.
    bot.add_view(TicketView())
    bot.add_view(CloseTicketView())