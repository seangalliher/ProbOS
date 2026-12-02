"""#1905 C1 (BF-1008 residual findings F4 and F11).

F4: the vision supervisor's frame hash reads pixels without Pillow's deprecated
``getdata()``. F11: the Discord adapter's install hint names the discord extra.
"""

from __future__ import annotations

import logging
import sys
import warnings
from io import BytesIO
from unittest.mock import MagicMock

from PIL import Image

from probos.channels.discord_adapter import DiscordAdapter
from probos.config import DiscordConfig
from probos.perception.supervisor import _ahash_jpeg_bytes
from probos.runtime import ProbOSRuntime


def _half_black_half_white_jpeg() -> bytes:
    # 64x64 greyscale: columns 0-31 black, 32-63 white. The edge lies on an 8x8 JPEG
    # block boundary, so every block is flat and decodes without ringing.
    img = Image.new("L", (64, 64), 0)
    img.paste(255, (32, 0, 64, 64))
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


# Bit i = row * 8 + column is set where the pixel is at least the mean of the 8x8
# thumbnail: columns 4-7 of every row, so each byte of the hash is 0xF0.
_EXPECTED_HASH = 0xF0F0F0F0F0F0F0F0


def test_c1_f4_ahash_is_pinned_and_raises_no_pillow_deprecation() -> None:
    jpeg = _half_black_half_white_jpeg()  # built outside the filter: only the hash is checked
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        value = _ahash_jpeg_bytes(jpeg)
    assert value == _EXPECTED_HASH


_ADAPTER_LOGGER = "probos.channels.discord_adapter"


async def test_c1_f11_missing_discord_names_the_discord_extra(monkeypatch, caplog) -> None:
    monkeypatch.setitem(sys.modules, "discord", None)  # `import discord` raises ImportError
    adapter = DiscordAdapter(
        MagicMock(spec=ProbOSRuntime), DiscordConfig(enabled=True, token="fake-token")
    )
    with caplog.at_level(logging.ERROR, logger=_ADAPTER_LOGGER):
        await adapter.start()
    messages = [r.getMessage() for r in caplog.records if r.name == _ADAPTER_LOGGER]
    assert len(messages) == 1
    assert "uv sync --extra discord" in messages[0]
    assert "uv add" not in messages[0]
