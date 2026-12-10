"""Tests of the afmslicer_slicer_widget module."""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from napari import Viewer  # pylint: disable=no-name-in-module
from napari.layers import Image

# pylint: disable=too-many-arguments,too-many-locals,too-many-positional-arguments


def copy_px2nm(image: Image, viewer: Viewer) -> None:
    """Test side effect for copying scaling metadata."""
    source_image = viewer.layers["sample2.spm"]
    image.metadata["px2nm"] = source_image.metadata["px2nm"]
    image.metadata["image_path"] = source_image.metadata["image_path"]


@pytest.mark.parametrize(
    (
        "slices",
        "segment_method",
        "minimum_size",
        "plotting_format",
        "plotting_gif_duration",
        "metadata_present",
    ),
    [
        (20, "label", 20000, "png", 100, True),
        (75, "watershed", 50000, "svg", 250, False),
    ],
)
def test_slicing_widget_runs_pipeline(
    slicing_function: Any,
    slicing_mocks: dict[str, MagicMock],
    sample1_image: Image,
    sample2_image: Image,
    viewer: Viewer,
    tmp_path: Path,
    slices: int,
    segment_method: str,
    minimum_size: int,
    plotting_format: str,
    plotting_gif_duration: int,
    metadata_present: bool,
) -> None:
    """Test the `slicing_widget.py` using mocks."""
    image: Image = sample1_image
    output_dir: Path = tmp_path / "results"
    output_dir.mkdir()

    if not metadata_present:
        image.metadata.pop("px2nm", None)
        slicing_mocks["update_metadata"].side_effect = copy_px2nm
    viewer.add_image(
        sample2_image.data,
        name=sample2_image.name,
        metadata=sample2_image.metadata,
    )
    slicing_function(
        image=image,
        viewer=viewer,
        slices=slices,
        segment_method=segment_method,
        minimum_size=minimum_size,
        plotting_format=plotting_format,
        plotting_gif_duration=plotting_gif_duration,
        output_dir=output_dir,
    )
    slicing_mocks["AFMSlicer"].assert_called_once()
    slicer_kwargs: dict[str, Any] = slicing_mocks["AFMSlicer"].call_args.kwargs
    config: dict[str, Any] = slicer_kwargs["config"]

    assert slicer_kwargs["image"] is image.data
    assert slicer_kwargs["pixel_to_nm_scaling"] == image.metadata["px2nm"]
    assert slicer_kwargs["img_path"] == image.metadata["image_path"]
    assert slicer_kwargs["filename"] == image.name
    assert slicer_kwargs["slices"] == slices

    assert config["slicing"]["slices"] == slices
    assert config["slicing"]["segment_method"] == segment_method
    assert config["slicing"]["minimum_size"] == minimum_size
    assert config["plotting"]["format"] == plotting_format
    assert config["plotting"]["gif_duration"] == plotting_gif_duration
    assert config["output_dir"] == output_dir
    output_results = Path(output_dir) / image.name
    if metadata_present:
        slicing_mocks["update_metadata"].assert_not_called()
    else:
        slicing_mocks["update_metadata"].assert_called_once_with(
            image=image,
            viewer=viewer,
        )
    slicing_mocks["AFMSlicer"].return_value.slice_image.assert_called_once_with()
    slicing_mocks["classify_pore_size"].assert_called_once()
    slicing_mocks["summarise_pores"].assert_called_once()
    slicing_mocks["write_yaml"].assert_called_once_with(
        config,
        output_dir=output_dir,
    )
    slicing_mocks["show_info"].assert_called_once_with(f"🔪 Slicing complete results are in : {output_results}")
    assert (output_results / "statistics.csv").is_file()
    assert (output_results / "color_count.csv").is_file()
