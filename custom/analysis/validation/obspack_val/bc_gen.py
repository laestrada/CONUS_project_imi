import xarray as xr
import os
import numpy as np
import pandas as pd

start_date = "20190101"
end_date = "20241231"

# location of the original BC creation directory
bc_path = "/n/holylfs05/LABS/jacob_lab/Users/nbalasus/v2024-06-IMI-BCs/" 
# location for new BCs
new_bc_path = "/n/home03/lestrada/imi_lfs/multi_year_CONUS/bcs-2024-06-sf/blended-boundary-conditions"

# Create a list of dates (as datetime objects)
dates = pd.date_range(start=start_date, end=end_date, freq='D').to_list()

for date in dates:
    date = date.strftime("%Y%m%d")
    print(f"Processing date: {date}")

    # choose subdirectory based on date
    if int(date) < 20240301:
        subdir = "apr2018-feb2024"
    elif int(date) >= 20240301 and int(date) < 20240601:
        subdir = "mar2024-may2024"
    else:
        subdir = "jun2024-dec2024"
    
    add_bc_path = f"{bc_path}/{subdir}/blended-boundary-conditions/"
    ds_sm = xr.open_dataset(os.path.join(bc_path, f"{subdir}/gc_run/OutputDir/GEOSChem.StateMet.{date}_0000z.nc4"))
    ds_bc = xr.open_dataset(os.path.join(bc_path, f"{subdir}/gc_run/OutputDir/GEOSChem.BoundaryConditions.{date}_0000z.nc4"))
    ds_bc_add = xr.open_dataset(os.path.join(add_bc_path, f"GEOSChem.BoundaryConditions.{date}_0000z.nc4"))

    # get the state met data for each saved hour and concatenate them
    times = ds_bc.time
    for time in times:
        hour = time.values.astype(str)[11:13].zfill(2)
        if hour == "00":
            ds_sm = xr.open_dataset(os.path.join(bc_path, f"{subdir}/gc_run/OutputDir/GEOSChem.StateMet.{date}_{hour}00z.nc4"))
        else:
            # concatenate the previous hour
            ds_sm = xr.concat([ds_sm, xr.open_dataset(os.path.join(bc_path, f"{subdir}/gc_run/OutputDir/GEOSChem.StateMet.{date}_{hour}00z.nc4"))], dim="time")
    
    # calculate moles of dry air
    dryair_mass_kg = (ds_sm["Met_AIRDEN"] * ds_sm["Met_AIRVOL"]) # calculate air mass [kg]
    dryair_mols = dryair_mass_kg / 28.9644e-3 # convert to moles [mol]

    # calc xch4 for each dataset
    # orig_xch4 is the dataset with the original BCs that are not bias corrected
    # add_xch4 is the dataset with the uniformly-adjusted BCs
    orig_xch4 = 1e9 * (ds_bc["SpeciesBC_CH4"] * dryair_mols).sum(dim="lev") / dryair_mols.sum(dim="lev")  # [ppb]
    add_xch4 = 1e9 * (ds_bc_add["SpeciesBC_CH4"] * dryair_mols).sum(dim="lev") / dryair_mols.sum(dim="lev")  # [ppb]

    # scale factor to scale the un-bias corrected bc files
    scale_factors = add_xch4 / orig_xch4
    new_methane = ds_bc.copy()

    new_methane["SpeciesBC_CH4"].values = (new_methane["SpeciesBC_CH4"] * scale_factors).values
    new_methane_xch4 = 1e9 * (new_methane["SpeciesBC_CH4"] * dryair_mols).sum(dim="lev") / dryair_mols.sum(dim="lev")  # [ppb]

    # save the new dataset
    new_methane.to_netcdf(os.path.join(new_bc_path, f"GEOSChem.BoundaryConditions.{date}_0000z.nc4"))
    # close the datasets
    ds_sm.close()
    ds_bc.close()
    ds_bc_add.close()
    new_methane.close()
