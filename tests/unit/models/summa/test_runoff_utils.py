"""Tests for semi-distributed SUMMA runoff collapse (GRU dimension)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from symfluence.models.summa.runoff_utils import collapse_summa_runoff_to_discharge_cms


def test_collapse_gru_runoff_returns_series(tmp_path: Path) -> None:
    """Multi-GRU averageRoutedRunoff must collapse to one discharge series."""
    n_time, n_gru = 5, 3
    times = pd.date_range("2023-06-03", periods=n_time, freq="h")
    runoff = xr.DataArray(
        np.full((n_time, n_gru), 1e-5, dtype=float),
        dims=("time", "gru"),
        coords={"time": times},
        name="averageRoutedRunoff",
    )
    ds = xr.Dataset({"averageRoutedRunoff": runoff})

    attrs_dir = tmp_path / "settings" / "SUMMA"
    attrs_dir.mkdir(parents=True)
    areas = np.array([1.0e7, 2.0e7, 1.5e7])
    attrs = xr.Dataset(
        {
            "HRUarea": ("hru", areas),
            "gruId": ("hru", np.array([0, 1, 2])),
        }
    )
    attrs_path = attrs_dir / "attributes.nc"
    attrs.to_netcdf(attrs_path)
    attrs.close()

    series = collapse_summa_runoff_to_discharge_cms(
        runoff,
        ds,
        project_dir=tmp_path,
    )

    assert isinstance(series, pd.Series)
    assert len(series) == n_time
    expected_rate = 1e-5
    expected_cms = expected_rate * areas.sum()
    assert series.iloc[0] == pytest.approx(expected_cms)


def test_experiment03_native_file_if_present() -> None:
    """Regression against real Experiment03 SUMMA output when available."""
    nc = Path(
        "/Users/hivagheisari/Desktop/SYMFLUENCE_data/domain_Experiment03/"
        "simulations/exp_001/SUMMA/exp_001_timestep.nc"
    )
    project = Path("/Users/hivagheisari/Desktop/SYMFLUENCE_data/domain_Experiment03")
    if not nc.is_file():
        pytest.skip("Experiment03 output not on disk")

    with xr.open_dataset(nc) as ds:
        series = collapse_summa_runoff_to_discharge_cms(
            ds["averageRoutedRunoff"],
            ds,
            project_dir=project,
        )
    assert isinstance(series, pd.Series)
    assert series.ndim == 1
    assert len(series) == ds.sizes["time"]
