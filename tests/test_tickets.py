import asyncio
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from zifbot.bot.cogs import tickets


def fake_member(member_id: int, name: str = "alice", manage_channels: bool = False):
    member = MagicMock(spec=discord.Member)
    member.id = member_id
    member.name = name
    member.mention = f"<@{member_id}>"
    member.__str__.return_value = name  # type: ignore[attr-defined]
    member._manage_channels = manage_channels
    return member


def fake_channel(topic: str | None, name: str = "ticket"):
    channel = MagicMock(spec=discord.TextChannel)
    channel.topic = topic
    channel.name = name
    channel.mention = f"#{name}"
    channel.send = AsyncMock()
    channel.permissions_for = lambda member: MagicMock(manage_channels=member._manage_channels)
    return channel


def test_owner_round_trip():
    member = fake_member(42)
    assert tickets.ticket_owner_id(fake_channel(tickets.owner_topic(member))) == 42


def test_channels_without_owner():
    assert tickets.ticket_owner_id(fake_channel(None)) is None
    assert tickets.ticket_owner_id(fake_channel("Salon général")) is None


def test_find_open_ticket_uses_the_owner_id_not_the_name():
    guild = MagicMock(spec=discord.Guild)
    impostor = fake_channel("rien", name="ticket-alice")
    real = fake_channel(tickets.owner_topic(fake_member(42)), name="ticket-autre-nom")
    guild.text_channels = [impostor, real]
    assert tickets.find_open_ticket(guild, 42) is real
    assert tickets.find_open_ticket(guild, 7) is None


@pytest.mark.parametrize(
    ("member", "allowed"),
    [(fake_member(42), True), (fake_member(7), False), (fake_member(7, manage_channels=True), True)],
)
def test_who_can_close(member, allowed):
    channel = fake_channel(tickets.owner_topic(fake_member(42)))
    assert tickets.can_close_ticket(member, channel) is allowed


async def test_double_click_creates_one_ticket():
    guild = MagicMock(spec=discord.Guild)
    guild.id = 1
    guild.text_channels = []
    guild.default_role = MagicMock()
    guild.me = MagicMock()

    async def create_text_channel(name, overwrites, topic, reason):
        await asyncio.sleep(0.01)  # Discord takes time: the second click arrives meanwhile
        channel = fake_channel(topic, name)
        guild.text_channels.append(channel)
        return channel

    guild.create_text_channel = AsyncMock(side_effect=create_text_channel)
    member = fake_member(42)

    def interaction():
        created = MagicMock()
        created.guild = guild
        created.user = member
        created.response.defer = AsyncMock()
        created.followup.send = AsyncMock()
        return created

    cog = tickets.GererTicket(MagicMock())
    first, second = interaction(), interaction()
    await asyncio.gather(cog.create_ticket(first), cog.create_ticket(second))

    assert guild.create_text_channel.await_count == 1
    assert "déjà un ticket" in second.followup.send.await_args.args[0]
    assert guild.text_channels[0].topic == tickets.owner_topic(member)
