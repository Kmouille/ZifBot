import discord
from discord.ext import commands

class Serveurs(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def get_serveurs(self) -> list[dict]:
        return [
            {
                "id": str(g.id),
                "nom": g.name,
                "icone": g.icon.url if g.icon else None,
                "membres": g.member_count,
            }
            for g in self.bot.guilds
        ]

    async def quitter_serveur(self, guild_id: int) -> bool:
        guild = self.bot.get_guild(guild_id)
        if guild is None:
            return False
        await guild.leave()
        return True

async def setup(bot: commands.Bot):
    await bot.add_cog(Serveurs(bot))