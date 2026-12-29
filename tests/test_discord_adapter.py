"""Tests for the Discord adapter — chunking, config, and construction.

Does NOT import discord.py or test actual connectivity.
"""

import pytest

from probos.channels.discord_adapter import _chunk_message, DiscordAdapter
from probos.cognitive.llm_client import MockLLMClient
from probos.config import DiscordConfig, SystemConfig
from probos.runtime import ProbOSRuntime


# ---------------------------------------------------------------------------
# TestChunkMessage
# ---------------------------------------------------------------------------

class TestChunkMessage:
    def test_short_message(self):
        assert _chunk_message("hello") == ["hello"]

    def test_exact_limit(self):
        msg = "A" * 2000
        chunks = _chunk_message(msg)
        assert len(chunks) == 1
        assert chunks[0] == msg

    def test_long_message_splits_on_newline(self):
        # Build a message with a newline near the middle
        part1 = "A" * 1500
        part2 = "B" * 1000
        msg = part1 + "\n" + part2
        chunks = _chunk_message(msg)
        assert len(chunks) == 2
        # BF-802: this previously asserted `chunks[0] == part1`, i.e. that the
        # newline split on was DELETED. That pinned lossy behaviour as a
        # contract. The splitter is now shared with Telegram and carries
        # tool-failure disclosures, where dropping characters is not
        # acceptable, so the delimiter is kept with the preceding chunk.
        # Cosmetically identical in Discord (a trailing newline does not
        # render); the difference is that rejoining is now exact.
        assert chunks[0] == part1 + "\n"
        assert chunks[1] == part2
        assert "".join(chunks) == msg, "the split must be lossless"

    def test_very_long_hard_splits(self):
        msg = "X" * 5000  # No spaces or newlines
        chunks = _chunk_message(msg)
        assert all(len(c) <= 2000 for c in chunks)
        assert "".join(chunks) == msg


# ---------------------------------------------------------------------------
# TestDiscordAdapterInit
# ---------------------------------------------------------------------------

class TestDiscordAdapterInit:
    @pytest.mark.asyncio
    async def test_creates_with_config(self, tmp_path):
        config = SystemConfig()
        llm = MockLLMClient()
        rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=llm)
        await rt.start()
        try:
            dc = DiscordConfig(enabled=True, token="fake-token")
            adapter = DiscordAdapter(rt, dc)
            assert adapter.discord_config.token == "fake-token"
            assert adapter._started is False
        finally:
            await rt.stop()

    def test_config_defaults(self):
        dc = DiscordConfig()
        assert dc.enabled is False
        assert dc.token == ""
        assert dc.command_prefix == "!"
        assert dc.mention_required is False
        assert dc.allowed_channel_ids == []


# ---------------------------------------------------------------------------
# TestDiscordConfig
# ---------------------------------------------------------------------------

class TestDiscordConfig:
    def test_config_in_system_config(self):
        """SystemConfig with channels.discord section parses correctly."""
        sc = SystemConfig.model_validate({
            "channels": {
                "discord": {
                    "enabled": True,
                    "token": "test-token",
                    "command_prefix": "?",
                    "mention_required": True,
                    "allowed_channel_ids": [123, 456],
                }
            }
        })
        assert sc.channels.discord.enabled is True
        assert sc.channels.discord.token == "test-token"
        assert sc.channels.discord.command_prefix == "?"
        assert sc.channels.discord.mention_required is True
        assert sc.channels.discord.allowed_channel_ids == [123, 456]

    def test_config_defaults(self):
        sc = SystemConfig()
        assert sc.channels.discord.enabled is False
        assert sc.channels.discord.token == ""


# ---------------------------------------------------------------------------
# TestDiscordShutdownHang (BF-011)
# ---------------------------------------------------------------------------

class TestDiscordShutdownHang:
    """BF-011: stop() must return promptly even if bot.close() hangs."""

    @pytest.mark.asyncio
    async def test_stop_returns_despite_hanging_close(self):
        """Mock bot with a hanging close() — stop() must return while it still hangs."""
        import asyncio
        from unittest.mock import MagicMock, AsyncMock

        dc = DiscordConfig(enabled=True, token="fake-token")
        rt = MagicMock(spec=ProbOSRuntime)
        adapter = DiscordAdapter(rt, dc)

        # Mock a bot whose close() hangs forever
        mock_bot = MagicMock()
        mock_bot.is_closed.return_value = False
        mock_bot.http = MagicMock()
        mock_bot.http._HTTPClient__session = None

        async def _hang_forever():
            await asyncio.sleep(999)

        mock_bot.close = _hang_forever

        adapter._bot = mock_bot
        adapter._bot_task = MagicMock()
        adapter._bot_task.done.return_value = False
        adapter._started = True

        # AD-1136 (#1055): the property is that a close() that never returns does not hold stop(). The bound only ends a
        # stop() that would wait for it (999 s). It was 5 s against a nominal 2.1 s, and a busy CI runner took 6.9 s.
        await asyncio.wait_for(adapter.stop(), timeout=60)
        assert adapter._started is False
        assert adapter._bot is None
