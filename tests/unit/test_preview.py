from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from manipdf.core.utils import preview_window


def test_preview_bounds(sample_pdf: Path) -> None:
    total, frames = preview_window(sample_pdf, 1, 1)
    assert total == 3 and len(frames) == 1
    with Image.open(BytesIO(frames[0])) as frame:
        assert 0 < frame.width <= 150 and 0 < frame.height <= 200
    assert preview_window(sample_pdf, 2, 10)[1] != frames
    assert preview_window(sample_pdf, 3, 1) == (3, [])
    with pytest.raises(ValueError):
        preview_window(sample_pdf, -1, 1)
