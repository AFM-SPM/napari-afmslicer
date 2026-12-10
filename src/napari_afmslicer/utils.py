"""Utilities for slicing images."""

import copy
import re

from napari import Viewer  # pylint: disable=no-name-in-module
from napari.layers import Image
from napari.utils import notifications


def update_metadata(image: Image, viewer: Viewer) -> None:
    """
    Update metadata, units and scale of `image` from its original.

    Parameters
    ----------
    image : Image
        An image to be updated.
    viewer : Viewer
        Napari `Viewer` which contains all layers.
    """
    source_image = re.split(r"\s+cropped", image.name)[0]
    # Combine the original images metadata with the cropped metadata (contains the bounding box)
    image.metadata = copy.deepcopy(viewer.layers[source_image].metadata) | image.metadata
    image.units = viewer.layers[source_image].units
    image.scale = viewer.layers[source_image].scale
    notifications.show_info(f"Metadata for {image.name} updated from {viewer.layers[source_image].name}")
