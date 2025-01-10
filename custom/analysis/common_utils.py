import numpy as np
import xarray as xr
import matplotlib.pyplot as plt
import matplotlib as mpl
import sys
import os
import yaml
import pickle as pickle
import pandas as pd
import xesmf as xe
import cartopy
import cartopy.crs as ccrs
import colorcet as cc
from shapely.geometry.polygon import Polygon
import shapely.ops as ops
from functools import partial
import pyproj
from datetime import datetime, timedelta
sys.path.append("../..")

from src.inversion_scripts.utils import plot_field, load_obj, sum_total_emissions, count_obs_in_mask, get_posterior_emissions, get_mean_emissions

def get_my_results(config_pth, num_sv_elements_ROI, custom_mask=None):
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
    if custom_mask:
        mask = custom_mask
    else:
        mask = (sv["StateVector"] <= num_sv_elements_ROI)

    # extract my posterior emissions
    prior_ds = get_mean_emissions(config["StartDate"], config["EndDate"], prior_path)

    prior = prior_ds["EmisCH4_Total_ExclSoilAbs"]
    areas = prior_ds["AREA"]

    # inversion results
    inv_result_ens = xr.open_dataset(f"{inversion_path}/inversion_result_ensemble.nc")
    scale_ds_ens = xr.open_dataset(f"{inversion_path}/gridded_posterior_ensemble.nc")

    # Filter ensemble members to only members with Ja between 0.5 and 1.5
    include_ens_members = [
        i for i, Ja in enumerate(inv_result_ens.Ja_normalized)
        if 0.5 < Ja < 1.5
    ]

    scale_ds_ens = scale_ds_ens.sel(ensemble=include_ens_members)
    scale_ds_ens_mean = scale_ds_ens.mean(dim="ensemble")

    # Posterior emissions
    sectors_dict = {var: [] for var in list(prior_ds.data_vars) if var.startswith("EmisCH4_")}

    posterior_ds_list = []

    for mem in scale_ds_ens.ensemble:
        posterior_ds = get_posterior_emissions(prior_ds, scale_ds_ens.sel(ensemble=mem))
        posterior = posterior_ds["EmisCH4_Total_ExclSoilAbs"]
        posterior_ds_list.append(posterior_ds)
        for sector in sectors_dict.keys():
            sectors_dict[sector].append(sum_total_emissions(posterior_ds[sector], areas, mask))

    combined = xr.concat(posterior_ds_list, dim="ensemble")
    posterior_ds_ens_mean = combined.mean(dim="ensemble")

    total_posterior_ens_mean = np.mean(sectors_dict["EmisCH4_Total_ExclSoilAbs"])
    total_prior = sum_total_emissions(prior, areas, mask)
    ens_std = np.std(sectors_dict["EmisCH4_Total_ExclSoilAbs"])

    result_dict = {
        "statevector": sv,
        "mask": mask,
        "scalefactors_ens_mean": scale_ds_ens_mean,
        "prior_ds": prior_ds,
        "posterior_ds_ens_mean": posterior_ds_ens_mean,
        "prior_total": total_prior,
        "posterior_total_ens_mean": total_posterior_ens_mean,
        "ens_std": ens_std,
        "ens_size": len(include_ens_members),
        "ens_sector_totals": sectors_dict,
    }
    return result_dict


def get_state_mask(shapefile_path, state_name, ds):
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
    points = np.array([Point(lon, lat) for lon, lat in zip(lon2d.ravel(), lat2d.ravel())])

    # Create a mask by checking if points are within the state geometry
    state_mask = np.array([state_geom.contains(point) for point in points])
    state_mask = state_mask.reshape(lon2d.shape)
    
    return state_mask
        