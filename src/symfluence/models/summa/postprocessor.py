# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2024-2026 SYMFLUENCE Team <dev@symfluence.org>

"""
SUMMA postprocessor module.

Handles both routed (mizuRoute) and non-routed (native SUMMA) output.
For lumped domains without routing, reads averageRoutedRunoff from SUMMA
output and converts from m/s to m³/s using HRU area.
"""

from pathlib import Path
from typing import Optional

import pandas as pd
import xarray as xr

from ..base import RoutedModelPostprocessor
from ..registry import ModelRegistry
from .runoff_utils import collapse_summa_runoff_to_discharge_cms


@ModelRegistry.register_postprocessor('SUMMA')
class SUMMAPostprocessor(RoutedModelPostprocessor):
    """
    Postprocessor for SUMMA model outputs.

    When mizuRoute routing output exists, extracts routed streamflow
    (IRFroutedRunoff).  Otherwise falls back to SUMMA's native
    averageRoutedRunoff, converting from m/s depth to m³/s discharge.
    """

    model_name = "SUMMA"

    def extract_streamflow(self) -> Optional[Path]:
        routing_file = self._get_output_file()

        if routing_file.exists():
            return super().extract_streamflow()

        self.logger.info(
            "No mizuRoute output found — extracting from SUMMA native output"
        )
        return self._extract_native_summa_streamflow()

    def _extract_native_summa_streamflow(self) -> Optional[Path]:
        summa_dir = (
            self.project_dir / 'simulations' / self.experiment_id / 'SUMMA'
        )
        candidates = sorted(summa_dir.glob(f"{self.experiment_id}*.nc"))
        candidates = [p for p in candidates if 'day' not in p.stem]

        if not candidates:
            self.logger.error(f"No SUMMA output files found in {summa_dir}")
            return None

        try:
            with xr.open_dataset(candidates[0]) as ds:
                if 'averageRoutedRunoff' in ds:
                    var_name = 'averageRoutedRunoff'
                elif 'scalarTotalRunoff' in ds:
                    var_name = 'scalarTotalRunoff'
                else:
                    self.logger.error(
                        f"No runoff variable in {candidates[0]}. "
                        f"Available: {list(ds.data_vars)}"
                    )
                    return None

                var = ds[var_name]
                streamflow = collapse_summa_runoff_to_discharge_cms(
                    var,
                    ds,
                    project_dir=self.project_dir,
                )

            # Resample to daily (same as routed path)
            if self.resample_frequency:
                streamflow = streamflow.resample(self.resample_frequency).mean()

            return self.save_streamflow_to_results(streamflow)

        except Exception as e:  # noqa: BLE001 — model execution resilience
            self.logger.error(f"Error extracting SUMMA native streamflow: {e}")
            return None
