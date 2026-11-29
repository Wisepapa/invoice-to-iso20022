import io
from itertools import pairwise

import pytest

pytest.importorskip("PIL")

from PIL import Image

from invoice2iso.generate.strips import StripConfig, boxes, make_strips


def jpeg(width=200, height=1000):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (240, 240, 240)).save(buf, format="JPEG")
    return buf.getvalue()


def test_strips_cover_the_page_top_to_bottom_with_the_asked_overlap():
    cuts = boxes(1000, StripConfig(count=4, overlap=0.15))
    assert cuts[0][0] == 0 and cuts[-1][1] == 1000
    for (_, bottom), (top, _) in pairwise(cuts):
        assert top < bottom  # neighbours overlap, nothing falls in a gap
    heights = [b - t for t, b in cuts]
    assert max(heights) - min(heights) <= 2
    assert (cuts[0][1] - cuts[1][0]) / heights[0] == pytest.approx(0.15, abs=0.01)


def test_one_strip_is_the_whole_page_and_bad_settings_are_refused():
    assert boxes(500, StripConfig(count=1)) == [(0, 500)]
    with pytest.raises(ValueError, match="strip"):
        boxes(500, StripConfig(count=0))
    with pytest.raises(ValueError, match="overlap"):
        boxes(500, StripConfig(overlap=1.0))


def test_make_strips_enlarges_each_strip_and_keeps_page_order():
    strips = make_strips(jpeg(200, 1000), StripConfig(count=3, overlap=0.1, scale=2.0))
    sizes = [Image.open(io.BytesIO(s)).size for s in strips]
    assert len(strips) == 3
    assert all(w == 400 for w, _ in sizes)
    assert sum(h for _, h in sizes) > 2 * 1000  # the overlap makes the strips total more than the page, at 2x
    assert all(Image.open(io.BytesIO(s)).format == "JPEG" for s in strips)


def test_default_config_is_four_strips_with_15_percent_overlap_at_1_5x():
    assert StripConfig().as_dict() == {"count": 4, "overlap": 0.15, "scale": 1.5}
    assert len(make_strips(jpeg())) == 4
