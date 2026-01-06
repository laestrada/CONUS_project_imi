import numpy as np
import xarray as xr
import matplotlib.pyplot as plt
import matplotlib as mpl
import sys
import os
import yaml
import copy
import pickle as pickle
import pandas as pd
import xesmf as xe
import cartopy
import cartopy.crs as ccrs
import colorcet as cc
from shapely.geometry.polygon import Polygon
from shapely.geometry import Point
import shapely.ops as ops
from functools import partial
import pyproj
import geopandas as gpd
from datetime import datetime, timedelta
import statsmodels.api as sm

sys.path.append("../..")

from src.inversion_scripts.utils import (
    plot_field,
    load_obj,
    sum_total_emissions,
    count_obs_in_mask,
    get_posterior_emissions,
    get_mean_emissions,
)


def get_my_results(config_pth, num_sv_elements_ROI, custom_masks=[], lognormal=False, frac_ONG_da=None):
    """
    Return dictionary of results. If multiple masks are specified,
    then return list of dictionaries with results corresponding to the mask list
    """
    if not os.path.exists(config_pth):
        print(f"No data available for {config_pth}")
        return None
    config = yaml.load(open(config_pth), Loader=yaml.FullLoader)
    # path setup
    run_dir = os.path.join(config["OutputPath"], config["RunName"])
    sv_file = os.path.join(run_dir, "StateVector.nc")
    prior_path = os.path.join(run_dir, "hemco_prior_emis", "OutputDir")
    inversion_path = os.path.join(run_dir, "inversion")

    sv = xr.open_dataset(sv_file)
    # use a custom mask
    if len(custom_masks) > 0:
        masks = custom_masks
    else:
        masks = [sv["StateVector"] <= num_sv_elements_ROI]

    # extract my posterior emissions
    prior_ds = get_mean_emissions(config["StartDate"], config["EndDate"], prior_path)

    prior = prior_ds["EmisCH4_Total_ExclSoilAbs"]
    areas = prior_ds["AREA"]

    # inversion results
    try:
        inv_result_ens = xr.open_dataset(
            f"{inversion_path}/inversion_result_ensemble.nc"
        )
        scale_ds_ens = xr.open_dataset(
            f"{inversion_path}/gridded_posterior_ensemble.nc"
        )
    except:
        print("normal results not present. Trying lognormal.")
        inv_result_ens = xr.open_dataset(
            f"{inversion_path}/inversion_result_ln_ensemble.nc"
        )
        scale_ds_ens = xr.open_dataset(
            f"{inversion_path}/gridded_posterior_ln_ensemble.nc"
        )

    # get the averaging kernel sensitivity
    avkern_sens = scale_ds_ens["A"]

    Jas = inv_result_ens.Ja_normalized.values
    gammas = inv_result_ens.gamma.values
    # if lognormal is true, add the lognormal inversions to the ensemble
    if lognormal:
        ln_inv_pth = inversion_path.replace("normal", "lognormal")
        if os.path.exists(ln_inv_pth):
            ln_inv_result_ens = xr.open_dataset(
                f"{ln_inv_pth}/inversion_result_ln_ensemble.nc"
            ).copy()
            ln_scale_ds_ens = xr.open_dataset(
                f"{ln_inv_pth}/gridded_posterior_ln_ensemble.nc"
            ).copy()
            Jas = np.concatenate(
                [
                    inv_result_ens.Ja_normalized.values,
                    ln_inv_result_ens.Ja_normalized.values,
                ],
                axis=0,
            )
            gammas = np.concatenate(
                [inv_result_ens.gamma.values, ln_inv_result_ens.gamma.values], axis=0
            )
            # add ensemble coordinate to datasets
            if "ensemble" not in ln_scale_ds_ens.coords:
                scale_ds_ens = scale_ds_ens.assign_coords(
                    ensemble=("ensemble", range(scale_ds_ens.dims["ensemble"]))
                )
                ln_scale_ds_ens = ln_scale_ds_ens.assign_coords(
                    ensemble=("ensemble", range(ln_scale_ds_ens.dims["ensemble"]))
                )

            # Update the ensemble indices directly to avoid overlap
            # Concatenate them along the ensemble dimension
            ln_scale_ds_ens = ln_scale_ds_ens.assign_coords(
                ensemble=ln_scale_ds_ens["ensemble"]
                + scale_ds_ens["ensemble"].max().item()
                + 1
            )
            scale_ds_ens = xr.concat([scale_ds_ens, ln_scale_ds_ens], dim="ensemble")

    # Filter ensemble members to only members with Ja between 0.5 and 1.5
    # include_ens_members = [
    #     i for i, Ja in enumerate(Jas)
    #     if 0.4 < Ja < 1.6
    # ]
    include_ens_members = [i for i, gamma in enumerate(gammas) if gamma in [0.1, 0.2]]
    if lognormal:
        # calculate number of ln elements
        ln_elements = list(np.arange(len(Jas) - 6, len(Jas)))
        print(f"JAs of ln elements: {Jas[ln_elements]}")
        ln_elements = [i for i in ln_elements if i in include_ens_members]
        print(f"Number of ens members: {len(include_ens_members)}")
        print(f"Number of ln ens members: {len(ln_elements)}")
    else:
        ln_elements = []

    # weight the lognormal ensemble elements equally to the normal elements
    # when calculating the mean
    weights = np.ones(len(include_ens_members))
    if len(ln_elements) > 0:
        normal_weight = (1 / (len(include_ens_members) - len(ln_elements))) * 0.5
        ln_weight = (1 / len(ln_elements)) * 0.5
        weights[: -len(ln_elements)] *= normal_weight
        weights[-len(ln_elements) :] *= ln_weight
    else:
        weights *= 1 / len(include_ens_members)
    weights_da = xr.DataArray(weights, dims="ensemble")

    scale_ds_ens = scale_ds_ens.sel(ensemble=include_ens_members)
    scale_ds_ens_mean = scale_ds_ens.weighted(weights_da).mean(
        dim="ensemble", keep_attrs=True
    )

    # Posterior emissions
    sectors_dict = {
        var: [] for var in list(prior_ds.data_vars) if var.startswith("EmisCH4_")
    }
    if frac_ONG_da is not None:
        sectors_dict["EmisCH4_ONG_up_mid_stream"] = []
        prior_ds["EmisCH4_ONG_up_mid_stream"] = frac_ONG_da * (prior_ds["EmisCH4_Oil"] + prior_ds["EmisCH4_Gas"])
    sectors_dicts = [copy.deepcopy(sectors_dict) for mask in masks]
    posterior_ds_list = []

    for mem in scale_ds_ens.ensemble:
        posterior_ds = get_posterior_emissions(prior_ds, scale_ds_ens.sel(ensemble=mem))
        posterior = posterior_ds["EmisCH4_Total_ExclSoilAbs"]
        if frac_ONG_da is not None:
            posterior_ds["EmisCH4_ONG_up_mid_stream"] = frac_ONG_da * (posterior_ds["EmisCH4_Oil"] + posterior_ds["EmisCH4_Gas"])
        posterior_ds_list.append(posterior_ds)
        for i, mask in enumerate(masks):
            for sector in sectors_dict.keys():
                sectors_dicts[i][sector].append(
                    sum_total_emissions(posterior_ds[sector], areas, mask)
                )

    combined = xr.concat(posterior_ds_list, dim="ensemble")
    posterior_ds_ens_mean = combined.weighted(weights_da).mean(dim="ensemble")

    # Calculate the averaging kernel sensitivity mean for only the normal members
    normal_ens_members = [
        mem for mem in include_ens_members if mem < len(avkern_sens.ensemble)
    ]
    avkern_sens = avkern_sens.sel(ensemble=normal_ens_members)
    avkern_sens = avkern_sens.mean(dim="ensemble", keep_attrs=True)

    # calculate the mean DOFS for the ROI
    if custom_masks == []:
        avkern_matrix = (
            inv_result_ens["A"]
            .sel(ensemble=normal_ens_members)
            .mean(dim="ensemble", keep_attrs=True)
        )
        A_ROI = avkern_matrix.values[:num_sv_elements_ROI, :num_sv_elements_ROI]
        mean_DOFS = np.trace(A_ROI)
    else:
        mean_DOFS = None

    result_dicts = []
    for i, mask in enumerate(masks):
        result_dicts.append(
            {
                "statevector": sv,
                "mask": mask,
                "scalefactors_ens_mean": scale_ds_ens_mean,
                "avkern_sens_mean": avkern_sens,
                "DOFS_mean": mean_DOFS,
                "prior_ds": prior_ds.copy(),
                "posterior_ds_ens_mean": posterior_ds_ens_mean,
                "prior_total": sum_total_emissions(prior, areas, mask),
                "posterior_total_ens_mean": np.average(
                    sectors_dicts[i]["EmisCH4_Total_ExclSoilAbs"], weights=weights
                ),
                "ens_std": np.std(sectors_dicts[i]["EmisCH4_Total_ExclSoilAbs"]),
                "ens_min": np.min(sectors_dicts[i]["EmisCH4_Total_ExclSoilAbs"]),
                "ens_max": np.max(sectors_dicts[i]["EmisCH4_Total_ExclSoilAbs"]),
                "ens_weights": weights,
                "ens_size": len(include_ens_members),
                "ens_sector_totals": sectors_dicts[i],
            }
        )
    if len(masks) == 1:
        return result_dicts[0]
    else:
        return result_dicts


def get_state_mask(state_mask_nc_file, state_name):
    state_masks = xr.load_dataset(state_mask_nc_file)
    state_mask_dict = {
        v: int(k) for k, v in eval(state_masks["states"].state_id_mapping).items()
    }
    state_mask_id = state_mask_dict[state_name]

    state_mask = state_masks["states"] == state_mask_id

    return state_mask


def get_state_mask_old(shapefile_path, state_name, ds):
    gdf = gpd.read_file(shapefile_path)

    # Filter for the state of interest
    state_geom = gdf[gdf["NAME"] == state_name].geometry.iloc[0]

    # Ensure CRS matches between shapefile and xarray data
    # Assuming xarray dataset uses latitude/longitude (EPSG:4326)
    gdf = gdf.to_crs(epsg=4326)

    # Get lat/lon from the dataset
    lats = ds["lat"].values  # Adjust for your dataset's latitude variable
    lons = ds["lon"].values  # Adjust for your dataset's longitude variable

    # Create a 2D array of Points
    lon2d, lat2d = np.meshgrid(lons, lats)
    points = np.array(
        [Point(lon, lat) for lon, lat in zip(lon2d.ravel(), lat2d.ravel())]
    )

    # Create a mask by checking if points are within the state geometry
    state_mask = np.array([state_geom.contains(point) for point in points])
    state_mask = state_mask.reshape(lon2d.shape)

    return state_mask


def do_regression(
    df,
    reg_col,
    x_col="Year",
    group_col="State",
    percent_trend=False,
    cov_kwds=None,
    min_n=3,
):
    """
    Fit y = a + b * Year for each State with statsmodels OLS.

    Params
    ------
    df : DataFrame with columns eg. (["State", "Year", reg_col])
    reg_col : str, name of the dependent variable
    x_col : str, name of the independent variable (default: "Year")
    group_col : str, name of the grouping column (default: "State")
    percent_trend : bool, if True, scale slope and se by mean of y
    cov_kwds : dict, kwargs for robust covariance (e.g., {"maxlags": 1} for HAC)
    min_n : int, minimum # of observations required per state

    Returns

    -------
    df (original, with added columns):
      {reg_col}_trend       : slope (per year)
      {reg_col}_trend_se    : standard error of slope
      {reg_col}_trend_p     : two-sided p-value for slope
    """
    df = df.copy()

    records = []
    if group_col == None:
        df["_all_"] = "all"
        group_col = "_all_"

    for group_val, group in df.groupby(group_col):
        g = group.sort_values(x_col)
        x = g[x_col].to_numpy()
        y = g[reg_col].to_numpy()

        # keep finite pairs only
        mask = np.isfinite(x) & np.isfinite(y)
        x, y = x[mask], y[mask]
        n = len(y)

        if n >= min_n and np.unique(x).size >= 2:
            X = sm.add_constant(x)  # [1, Year]
            try:
                res = sm.OLS(y, X, missing="drop").fit()

                slope = res.params[1]  # coefficient on Year
                se = res.bse[1]
                p = res.pvalues[1]

                # Percent-of-mean scaling for *_posterior
                if percent_trend:
                    m = np.nanmean(y)
                    if m and np.isfinite(m) and m != 0:
                        slope = (slope / m) * 100
                        se = (se / m) * 100
            except Exception:
                slope = np.nan
                se = np.nan
                p = np.nan
        else:
            slope = np.nan
            se = np.nan
            p = np.nan

        records.append(
            {
                group_col: group_val,
                f"{reg_col}_trend": slope,
                f"{reg_col}_trend_se": se,
                f"{reg_col}_trend_p": p,
            }
        )

    trend_df = pd.DataFrame(records).set_index(group_col)

    # write back without merging (prevents *_x / *_y)
    for col in [
        f"{reg_col}_trend",
        f"{reg_col}_trend_se",
        f"{reg_col}_trend_p",
    ]:
        df[col] = df[group_col].map(trend_df[col])

    df = df.drop(columns=[group_col]) if group_col == "_all_" else df
    return df
