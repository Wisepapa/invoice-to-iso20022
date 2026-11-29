"""Cut a page image into overlapping horizontal strips, each enlarged, for a second reading.

Nothing here knows what is on the page: the cuts are even, so the same recipe serves any layout.
Needs the `images` extra (Pillow).
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image


@dataclass(frozen=True)
class StripConfig:
    count: int = 4
    overlap: float = 0.15  # each strip repeats this share of its own height from the strip above
    scale: float = 1.5
    quality: int = 92  # the strips are re-encoded; keep the loss well below the photo's own

    def as_dict(self) -> dict:
        return {"count": self.count, "overlap": self.overlap, "scale": self.scale}


def boxes(height: int, config: StripConfig) -> list[tuple[int, int]]:
    """(top, bottom) of each strip. They cover the page, and neighbours share `overlap` of a strip."""
    n = config.count
    if n < 1:
        raise ValueError("at least one strip")
    if not 0 <= config.overlap < 1:
        raise ValueError("overlap is a share of a strip, from 0 up to but not including 1")
    strip = height / (n - (n - 1) * config.overlap)
    step = strip * (1 - config.overlap)
    out = []
    for i in range(n):
        top = round(i * step)
        out.append((top, min(height, round(i * step + strip))))
    out[-1] = (out[-1][0], height)
    return out


def make_strips(jpeg: bytes, config: StripConfig | None = None) -> list[bytes]:
    """The page as JPEG strips, top to bottom, each scaled by `config.scale`."""
    config = config or StripConfig()
    page = Image.open(io.BytesIO(jpeg))
    page.load()
    result = []
    for top, bottom in boxes(page.height, config):
        part = page.crop((0, top, page.width, bottom))
        part = part.resize(
            (round(part.width * config.scale), round(part.height * config.scale)), Image.Resampling.LANCZOS
        )
        buf = io.BytesIO()
        part.save(buf, format="JPEG", quality=config.quality)
        result.append(buf.getvalue())
    return result
