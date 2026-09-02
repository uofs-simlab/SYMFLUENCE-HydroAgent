# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2024-2026 SYMFLUENCE Team <dev@symfluence.org>

"""Helpers for collapsing multi-HRU / multi-GRU SUMMA runoff to basin discharge."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import xarray as xr


def summa_attributes_path(project_dir: Path) -> Path:
    return project_dir / "settings" / "SUMMA" / "attributes.nc"


def load_summa_attributes(project_dir: Path) -> Optional[xr.Dataset]:
    path = summa_attributes_path(project_dir)
    if not path.is_file():
        return None
    return xr.open_dataset(path)


def _areas_for_gru_dimension(attrs: xr.Dataset, n_gru: int) -> Optional[np.ndarray]:
    """Return m² area aligned to the ``gru`` dimension index (length n_gru)."""
    if "HRUarea" not in attrs:
        return None

    hru_area = attrs["HRUarea"]
    areas = np.asarray(hru_area.values, dtype=float).reshape(-1)
    if areas.size == 0:
        return None

    if n_gru == 1:
        return np.array([float(areas.sum())])

    # Common semi-distributed case: one HRU per GRU, same ordering.
    if areas.size == n_gru:
        return areas

    # Map each HRU area onto a GRU index when hru2gruId / gruId is available.
    index_var = None
    for candidate in ("hru2gruId", "gruId"):
        if candidate in attrs:
            index_var = attrs[candidate]
            break
    if index_var is None:
        return None

    gru_index = np.asarray(index_var.values, dtype=int).reshape(-1)
    if gru_index.size != areas.size:
        return None

    gru_areas = np.zeros(n_gru, dtype=float)
    mapped = False
    for area, gid in zip(areas, gru_index):
        pos = int(gid)
        if 0 <= pos < n_gru:
            gru_areas[pos] += float(area)
            mapped = True

    if mapped and gru_areas.sum() > 0:
        return gru_areas

    # Positional fallback when GRU IDs are not 0..n-1 but counts match.
    if areas.size >= n_gru:
        return areas[:n_gru]
    return None


def _areas_for_hru_dimension(attrs: xr.Dataset, n_hru: int) -> Optional[np.ndarray]:
    if "HRUarea" not in attrs:
        return None
    areas = np.asarray(attrs["HRUarea"].values, dtype=float).reshape(-1)
    if areas.size == n_hru:
        return areas
    if areas.size > n_hru:
        return areas[:n_hru]
    return None


def collapse_summa_runoff_to_discharge_cms(
    var: xr.DataArray,
    ds: xr.Dataset,
    *,
    project_dir: Path,
    attrs: Optional[xr.Dataset] = None,
) -> pd.Series:
    """
    Convert SUMMA native runoff (m/s over HRU/GRU) to a single basin discharge series (m³/s).

    Semi-distributed outputs often store ``averageRoutedRunoff`` on ``gru`` rather than
    ``hru``. Older post-processing only collapsed ``hru``, which left a multi-column
    DataFrame and broke CSV/plot export.
    """
    attrs_ds = attrs
    attrs_path = summa_attributes_path(project_dir)
    own_attrs = False
    if attrs_ds is None and attrs_path.is_file():
        attrs_ds = xr.open_dataset(attrs_path)
        own_attrs = True

    try:
        work = var
        if "hru" in work.dims and work.sizes.get("hru", 0) > 1:
            if attrs_ds is not None and "HRUarea" in ds:
                weights = ds["HRUarea"] / ds["HRUarea"].sum()
                work = (work * weights).sum(dim="hru")
            elif attrs_ds is not None:
                areas = _areas_for_hru_dimension(attrs_ds, work.sizes["hru"])
                if areas is not None:
                    weights = xr.DataArray(areas, dims=["hru"]) / areas.sum()
                    work = (work * weights).sum(dim="hru")
                else:
                    work = work.mean(dim="hru")
            else:
                work = work.mean(dim="hru")

        if "gru" in work.dims and work.sizes.get("gru", 0) > 1:
            n_gru = work.sizes["gru"]
            areas = _areas_for_gru_dimension(attrs_ds, n_gru) if attrs_ds is not None else None
            if areas is not None and areas.sum() > 0:
                area_da = xr.DataArray(areas, dims=["gru"])
                discharge = (work * area_da).sum(dim="gru")
            else:
                discharge = work.mean(dim="gru")
        else:
            work = work.squeeze()
            if attrs_ds is not None and "HRUarea" in attrs_ds:
                basin_area_m2 = float(np.asarray(attrs_ds["HRUarea"].values, dtype=float).sum())
            elif "HRUarea" in ds:
                basin_area_m2 = float(ds["HRUarea"].sum())
            else:
                basin_area_m2 = None

            if basin_area_m2 is not None:
                discharge = work * basin_area_m2
            else:
                discharge = work

        series = discharge.to_pandas()
        if isinstance(series, pd.DataFrame):
            # Last-resort guard: never write multi-column output to results CSV.
            series = series.sum(axis=1)
        if not isinstance(series, pd.Series):
            series = pd.Series(series)

        series.index = pd.to_datetime(series.index).round(freq="h")
        return series
    finally:
        if own_attrs and attrs_ds is not None:
            attrs_ds.close()
