"""Turn the clean eval PDFs into degraded images: a "scan" track and a harder "photo" track.

Every transform is seeded from the invoice id and the track, so the same invoice always gives the
same pixels. The images are generated, not committed; each recorded output keeps the sha256 of the
image it was read from. Needs the `images` extra (Pillow and numpy).
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageFilter


@dataclass(frozen=True)
class Track:
    dpi: int
    grayscale: bool
    max_rotation: float  # degrees, either way
    blur: tuple[float, float]  # gaussian radius range
    speckle: float  # sigma of the grey noise, on a 0-255 scale
    jpeg_quality: int
    warp: float = 0.0  # perspective: each corner moves by up to this fraction of the page
    shading: float = 0.0  # how much darker the dim side of the page is
    desk: tuple[int, int, int] = (255, 255, 255)  # what shows round the page after rotation or warp


TRACKS = {
    "scan": Track(dpi=150, grayscale=True, max_rotation=2, blur=(0.5, 0.9), speckle=9, jpeg_quality=55),
    "photo": Track(
        dpi=120,
        grayscale=False,
        max_rotation=4,
        blur=(0.7, 1.1),
        speckle=7,
        jpeg_quality=45,
        warp=0.04,
        shading=0.28,
        desk=(88, 80, 72),
    ),
}


def seed_for(invoice_id: str, track: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{invoice_id}:{track}".encode()).digest()[:8], "big")


def image_dir(corpus: Path, track: str) -> Path:
    """data/eval -> data/eval-scan: the folder the images go to, and the name their recordings use."""
    corpus = Path(corpus)
    return corpus.parent / f"{corpus.name}-{track}"


def _render(pdf: Path, dpi: int) -> Image.Image:
    with pymupdf.open(pdf) as doc:
        pix = doc[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _perspective_coeffs(src: list[tuple[float, float]], dst: list[tuple[float, float]]) -> list[float]:
    """Pillow wants the map from output points back to input points."""
    rows, rhs = [], []
    for (x, y), (u, v) in zip(dst, src, strict=True):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        rhs += [u, v]
    return [float(c) for c in np.linalg.solve(np.array(rows, dtype=float), np.array(rhs, dtype=float))]


def _warp(img: Image.Image, rng: np.random.Generator, amount: float, desk) -> Image.Image:
    w, h = img.size
    corners = [(0, 0), (w, 0), (w, h), (0, h)]
    moved = [(x + rng.uniform(-amount, amount) * w, y + rng.uniform(-amount, amount) * h) for x, y in corners]
    coeffs = _perspective_coeffs(corners, moved)
    return img.transform(
        img.size, Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC, fillcolor=desk
    )


def _shade(arr: np.ndarray, rng: np.random.Generator, strength: float) -> np.ndarray:
    """A smooth ramp from full light to (1 - strength), in a random direction."""
    h, w = arr.shape[:2]
    angle = rng.uniform(0, 2 * np.pi)
    ys, xs = np.mgrid[0:h, 0:w]
    ramp = (xs / w - 0.5) * np.cos(angle) + (ys / h - 0.5) * np.sin(angle)
    ramp = (ramp - ramp.min()) / (ramp.max() - ramp.min())
    light = 1.0 - strength * ramp
    return arr * (light[..., None] if arr.ndim == 3 else light)


def degrade_pdf(pdf: Path, invoice_id: str, track: str) -> bytes:
    """The first page of the PDF as the track's JPEG bytes."""
    if track not in TRACKS:
        raise ValueError(f"unknown track {track!r}: {', '.join(TRACKS)}")
    spec = TRACKS[track]
    rng = np.random.default_rng(seed_for(invoice_id, track))
    img = _render(pdf, spec.dpi)
    if spec.grayscale:
        img = img.convert("L")
    desk = spec.desk[0] if spec.grayscale else spec.desk
    angle = float(rng.uniform(-spec.max_rotation, spec.max_rotation))
    img = img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=desk)
    if spec.warp:
        img = _warp(img, rng, spec.warp, desk)
    img = img.filter(ImageFilter.GaussianBlur(float(rng.uniform(*spec.blur))))
    arr = np.asarray(img, dtype=np.float64)
    if spec.shading:
        arr = _shade(arr, rng, spec.shading)
    arr = arr + rng.normal(0, spec.speckle, arr.shape)
    # a few dark and light dots, as dust on a scanner glass or fibres in the paper
    dots = rng.random(arr.shape[:2]) < 0.0015
    tone = np.where(rng.random(int(dots.sum())) < 0.7, 40.0, 235.0)
    arr[dots] = tone[:, None] if arr.ndim == 3 else tone
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=spec.jpeg_quality)
    return buf.getvalue()


def write_track(corpus: Path, track: str, out_dir: Path | None = None) -> dict[str, str]:
    """Write <id>.jpg for every invoice of the corpus and return each image's sha256. Labels stay put."""
    from invoice2iso.generate.corpus import read_labels

    out = Path(out_dir) if out_dir else image_dir(corpus, track)
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for label in read_labels(corpus):
        data = degrade_pdf(Path(corpus) / label["file"], label["id"], track)
        (out / f"{label['id']}.jpg").write_bytes(data)
        hashes[label["id"]] = hashlib.sha256(data).hexdigest()
    return hashes
