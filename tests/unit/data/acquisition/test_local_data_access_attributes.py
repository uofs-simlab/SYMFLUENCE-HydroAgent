# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2024-2026 SYMFLUENCE Team <dev@symfluence.org>

"""Regression tests for DATA_ACCESS=local attribute acquisition."""

import logging
from unittest.mock import MagicMock, patch

import pytest

from symfluence.core.config.models import SymfluenceConfig
from symfluence.data.acquisition.acquisition_service import (
    AcquisitionService,
    _uses_maf_data_access,
)

pytestmark = [pytest.mark.unit, pytest.mark.quick]


def test_uses_maf_data_access_only_for_hpc_modes():
    assert _uses_maf_data_access("hpc") is True
    assert _uses_maf_data_access("MAF") is True
    assert _uses_maf_data_access("cloud") is False
    assert _uses_maf_data_access("local") is False
    assert _uses_maf_data_access(None) is False


def _service(tmp_path, **overrides):
    cfg = {
        "SYMFLUENCE_DATA_DIR": str(tmp_path),
        "SYMFLUENCE_CODE_DIR": str(tmp_path / "code"),
        "DOMAIN_NAME": "BowRiver",
        "EXPERIMENT_ID": "test",
        "EXPERIMENT_TIME_START": "2020-01-01 00:00",
        "EXPERIMENT_TIME_END": "2020-01-02 00:00",
        "FORCING_DATASET": "ERA5",
        "HYDROLOGICAL_MODEL": "SUMMA",
        "DOMAIN_DEFINITION_METHOD": "lumped",
        "SUB_GRID_DISCRETIZATION": "GRUs",
        "BOUNDING_BOX_COORDS": "51.1517861/-114.3676758/50.9099607/-113.8513184",
        "DATA_ACCESS": "local",
        "DEM_SOURCE": "copdem90",
    }
    cfg.update(overrides)
    return AcquisitionService(
        SymfluenceConfig(**cfg), logging.getLogger("local_attr_test")
    )


def test_local_attributes_do_not_invoke_gistool(tmp_path):
    """LOCAL must reuse/download via cloud handlers, never gistool."""
    svc = _service(tmp_path)
    mock_downloader = MagicMock()
    mock_downloader.download_copernicus_dem_90.return_value = (
        tmp_path / "domain_BowRiver" / "data" / "attributes" / "elevation" / "dem" / "domain_BowRiver_elv.tif"
    )
    mock_downloader.download_global_soilclasses.return_value = tmp_path / "soil.tif"
    mock_downloader.download_modis_landcover.return_value = tmp_path / "land.tif"

    with patch(
        "symfluence.data.acquisition.acquisition_service.CloudForcingDownloader",
        return_value=mock_downloader,
    ), patch(
        "symfluence.data.acquisition.acquisition_service.gistoolRunner"
    ) as gistool_cls, patch.object(
        AcquisitionService,
        "_run_parallel_tasks",
        side_effect=lambda tasks, desc="": {
            name: fn() for name, fn in tasks
        },
    ):
        svc.acquire_attributes()

    gistool_cls.assert_not_called()
    mock_downloader.download_copernicus_dem_90.assert_called_once()
