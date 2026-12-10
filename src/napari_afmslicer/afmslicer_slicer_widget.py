"""Widgets for running AFMSlicer slicing."""

from pathlib import Path
from pkgutil import get_data
from typing import TYPE_CHECKING

import afmslicer
import yaml
from afmslicer import statistics
from afmslicer.classes import AFMSlicer
from magicgui import magic_factory
from napari.layers import Image
from napari.utils import notifications
from topostats.io import write_yaml

from napari_afmslicer import utils

if TYPE_CHECKING:
    pass


@magic_factory(
    image={"label": "Image"},
    source_image={"label": "Original image (uncropped)"},
    slices={"label": "Slices", "widget_type": "Slider", "min": 2, "max": 255, "step": 1},
    segment_method={
        "label": "Segmentation method",
        "choices": ["label", "watershed"],
    },
    minimum_size={"label": "Minimum Size", "min": 200, "max": 20000000, "step": 100},
    plotting_format={"label": "Save image format", "choices": ["png", "svg"]},
    plot_gif={"label": "Create GIF"},
    plotting_gif_duration={
        "label": "    Gif duration",
        "widget_type": "Slider",
        "min": 10,
        "max": 1000,
        "step": 1,
        "enabled": True,
    },
    output_dir={"label": "Output directory", "widget_type": "LineEdit", "value": "output"},
    call_button="Slice Image and Summarise",
)
def _slicing_widget(  # pylint: disable=too-many-positional-arguments,too-many-arguments
    image: Image,
    source_image: Image,
    slices: int = 50,
    segment_method: str = "label",
    minimum_size: int = 20000,
    plotting_format: str = "png",
    plot_gif: bool = True,
    plotting_gif_duration: int = 100,
    output_dir: str | Path = Path("output"),
) -> None:
    """
    Wrapper for updating configuration and slicing the image.

    Parameters
    ----------
    image : Image
        Napari Image to be sliced.
    source_image : Image
        Original source image, typically the uncropped image.
    slices : int
        Number of slices to create through the image between the min and max height.
    segment_method : str
        Method for segmenting images.
    minimum_size : int
        Minimum size in nanometres squared of objects to retain, <= ``minimum_size`` are masked & excluded.
    plotting_format : str
        Format to save images, default ``png``, other options are those supported by Matplotlib.
    plot_gif : bool
        Whether to create a ``.gif`` animation of slices.
    plotting_gif_duration : int
        Microseconds pause between images in ``gif`` file.
    output_dir : str | Path
        Path to output directory where images and ``.csv`` files are saved.
    """
    # Load configuration and update with parameters from Napari
    config = get_data(package=afmslicer.__package__, resource="default_config.yaml")
    config = yaml.full_load(config)
    config["slicing"]["slices"] = slices
    config["slicing"]["segment_method"] = segment_method
    config["slicing"]["area"] = True
    config["slicing"]["minimum_size"] = minimum_size
    config["plotting"]["format"] = plotting_format
    config["plotting"]["plot_gif"] = plot_gif
    config["plotting"]["gif_duration"] = plotting_gif_duration
    config["output_dir"] = Path(output_dir)
    # napari-crops are plain numpy arrays and don't inherit px2nm so we need to use source_image if we have such a
    # cropped layer
    if "px2nm" not in image.metadata:
        utils.update_metadata(image=image, source_image=source_image)
    # Make AFMSlicer
    afmslicer_object = AFMSlicer(
        image=image.data,
        pixel_to_nm_scaling=image.metadata["px2nm"],
        img_path=image.metadata["image_path"],
        filename=image.name,
        slices=slices,
        config=config,
    )
    afmslicer_object.slice_image()
    # Extract statistics and write to disk along with configuration file
    # Need to add in image name and reset the index (normally added by `pd.concat()` when running at the command line
    # but here we only ever have a single image so have to manually add it.)
    afmslicer_object.statistics["image"] = image.name
    afmslicer_object.statistics = afmslicer_object.statistics.reset_index().set_index(["image", "layer", "pore"])
    afmslicer_object.statistics = statistics.classify_pore_size(
        df=afmslicer_object.statistics,
        area_thresholds=config["slicing"]["area_thresholds"],
        pore_colors=config["slicing"]["pore_colors"],
        area_val="area",
    )
    afmslicer_object.statistics.to_csv(Path(config["output_dir"]) / f"{image.name}_statistics.csv", index=False)
    color_count_df = statistics.summarise_pores(
        df=afmslicer_object.statistics, pore_colors=config["slicing"]["pore_colors"]
    )
    color_count_df.to_csv(Path(config["output_dir"]) / f"{image.name}_color_count.csv")
    write_yaml(config, output_dir=config["output_dir"])
    notifications.show_info(f"🔪 Slicing complete results are in  : {config['output_dir']} 🔪")


def slicing_widget():  # numpydoc ignore=RT01
    """Wrapper around ``_slicing_widget()`` to make it reactive."""
    widget = _slicing_widget()  # pylint: disable=no-value-for-parameter

    def update_gif_options(plot_gif: bool) -> None:
        """
        Update scar removal options based on ``plot_gif`` value.

        Parameters
        ----------
        plot_gif : bool
            The state of the ``plot_gif`` option.
        """
        option_names = {
            "plotting_gif_duration",
        }
        for name in option_names:
            getattr(widget, name).enabled = plot_gif

    widget.plot_gif.changed.connect(update_gif_options)  # pylint: disable=no-member
    update_gif_options(plot_gif=widget.plot_gif.value)  # pylint: disable=no-member
    return widget
