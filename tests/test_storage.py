import pytest

from zifbot.storage import GuildSettings, Storage


@pytest.fixture
async def storage(tmp_path):
    opened = await Storage.open(tmp_path / "test.db")
    yield opened
    await opened.close()


async def test_guild_settings_default_and_update(storage):
    assert await storage.guild_settings(1) == GuildSettings(1)
    await storage.save_guild_settings(GuildSettings(1, staff_role_id=10, log_channel_id=20, inactivity_days=3))
    await storage.save_guild_settings(GuildSettings(1, staff_role_id=11, log_channel_id=20, inactivity_days=3))
    assert await storage.guild_settings(1) == GuildSettings(1, staff_role_id=11, log_channel_id=20, inactivity_days=3)


async def test_ticket_numbers_count_per_server(storage):
    assert [await storage.take_ticket_number(1) for _ in range(3)] == [1, 2, 3]
    assert await storage.take_ticket_number(2) == 1


async def test_numbers_survive_settings_changes(storage):
    await storage.take_ticket_number(1)
    await storage.save_guild_settings(GuildSettings(1, staff_role_id=10))
    assert await storage.take_ticket_number(1) == 2


async def test_ticket_life_cycle(storage):
    await storage.add_ticket(guild_id=1, number=7, channel_id=100, owner_id=42, reason="aide")
    ticket = await storage.ticket_by_channel(100)
    assert ticket is not None and (ticket.number, ticket.owner_id, ticket.reason) == (7, 42, "aide")
    await storage.claim(100, 5)
    await storage.mark_warned(100, 123.0, 555)
    ticket = await storage.ticket_by_channel(100)
    assert ticket is not None and (ticket.claimed_by, ticket.warned_at, ticket.warning_message_id) == (5, 123.0, 555)
    assert [found.channel_id for found in await storage.open_tickets_of(1, 42)] == [100]
    await storage.close_ticket(100, closed_by=5, reason="résolu")
    assert await storage.ticket_by_channel(100) is None
    assert await storage.open_tickets_of(1, 42) == []
    assert await storage.open_tickets() == []
