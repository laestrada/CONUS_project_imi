#!/usr/bin/env python
# -*- coding: utf-8 -*-

#SBATCH -N 1
#SBATCH -c 8
#SBATCH -p test
#SBATCH -t 0-4:00
#SBATCH --mem=8000
#SBATCH -o "buglog.log"
"""
This script makes sure all jacobian output files are complete. All it does
is open each SpeciesConc netcdf file to check that it can be opened. If a file
cannot be opened it is added to the list of buggy files.
"""

import os
import glob
import re
import xarray as xr

path = "/n/home03/lestrada/imi_lfs/multi_year_CONUS/imi_output/CONUS2024_normal_2600_elements/jacobian_runs/"
name_prefix = "CONUS2024_normal_2600_elements_"

bug_list = []
for i in range(433, 585):
    dir_num = str(i).zfill(4)
    dir = name_prefix + dir_num
    print(f"Checking {dir}")
    file_path = os.path.join(path, dir, "OutputDir")
    # Define the pattern for matching files with the prefix
    pattern = "GEOSChem.SpeciesConc.2024*"
    # Use glob to find files matching the general pattern
    all_matching_files = glob.glob(os.path.join(file_path, pattern))

    # Filter files based on the next digits being 05 or larger
    filtered_files = [
        file for file in all_matching_files
        if re.match(r"GEOSChem\.SpeciesConc\.2024(1[0-2])01", file.split('/')[-1])
    ]
    filtered_files.sort()

    # Print the list of filtered files
    for file in filtered_files:
        print("File:", file)
        try:
            ds = xr.open_dataset(file)
            ds.close()
        except:
            bug_list.append(file.removeprefix(path))
            
with open("buggy_files.txt", "w") as file:
    for item in bug_list:
        file.write(f"{item}\n") 