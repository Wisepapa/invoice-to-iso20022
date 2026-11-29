import hashlib
import io
import json
from pathlib import Path

import pytest

pytest.importorskip("PIL")
pytest.importorskip("numpy")

from PIL import Image

from invoice2iso.generate import degrade, synth
from invoice2iso.generate.corpus import write_corpus


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    folder = tmp_path_factory.mktemp("corpus")
    write_corpus(synth.make_specs(n=2, seed=5), folder)
    return folder


def test_same_invoice_and_track_give_the_same_pixels(corpus):
    pdf = corpus / "inv-001.pdf"
    a = degrade.degrade_pdf(pdf, "inv-001", "scan")
    b = degrade.degrade_pdf(pdf, "inv-001", "scan")
    assert a == b


def test_tracks_and_invoices_differ(corpus):
    pdf = corpus / "inv-001.pdf"
    scan = degrade.degrade_pdf(pdf, "inv-001", "scan")
    photo = degrade.degrade_pdf(pdf, "inv-001", "photo")
    assert scan != photo
    assert degrade.degrade_pdf(pdf, "inv-002", "scan") != scan  # the seed comes from the invoice id too


def test_seed_is_fixed_by_sha256_not_by_the_per_process_hash():
    expected = int.from_bytes(hashlib.sha256(b"inv-001:scan").digest()[:8], "big")
    assert degrade.seed_for("inv-001", "scan") == expected
    assert degrade.seed_for("inv-001", "photo") != expected


def test_scan_is_grayscale_and_photo_is_colour(corpus):
    pdf = corpus / "inv-001.pdf"
    scan = Image.open(io.BytesIO(degrade.degrade_pdf(pdf, "inv-001", "scan")))
    photo = Image.open(io.BytesIO(degrade.degrade_pdf(pdf, "inv-001", "photo")))
    assert scan.format == "JPEG" and scan.mode == "L"
    assert photo.format == "JPEG" and photo.mode == "RGB"
    assert 1000 < scan.size[1] < 2000  # page-sized, not a thumbnail


def test_unknown_track_is_refused(corpus):
    with pytest.raises(ValueError, match="track"):
        degrade.degrade_pdf(corpus / "inv-001.pdf", "inv-001", "fax")


def test_write_track_leaves_the_labels_alone_and_returns_hashes(corpus, tmp_path):
    before = (corpus / "labels.jsonl").read_bytes()
    out = tmp_path / "eval-scan"
    hashes = degrade.write_track(corpus, "scan", out)
    assert (corpus / "labels.jsonl").read_bytes() == before
    assert sorted(hashes) == ["inv-001", "inv-002"]
    assert not (out / "labels.jsonl").exists()
    data = (out / "inv-001.jpg").read_bytes()
    assert hashes["inv-001"] == hashlib.sha256(data).hexdigest()
    assert json.loads(before.splitlines()[0])["id"] == "inv-001"


def test_track_settings_match_the_brief():
    scan, photo = degrade.TRACKS["scan"], degrade.TRACKS["photo"]
    assert (scan.dpi, scan.max_rotation, scan.grayscale) == (150, 2, True)
    assert (photo.dpi, photo.max_rotation, photo.grayscale) == (120, 4, False)
    assert photo.warp <= 0.04
    assert photo.jpeg_quality < scan.jpeg_quality
    assert degrade.image_dir(Path("data/eval"), "scan").name == "eval-scan"
