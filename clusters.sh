#!/bin/bash

#SBATCH -N 1
#SBATCH -c 8
#SBATCH -p "test,serial_requeue,sapphire,seas_compute,huce_cascade"
#SBATCH -t "0-10:00"
#SBATCH --mem=12000
#SBATCH -o "cluster.log"
set -e
# Define a list of numbers
numbers=(2900 3000 3100 3200 3300 3400 3500 3600)

# Loop through the list of numbers
for number in "${numbers[@]}"
do
    echo "starting ${number} preview"
    result=$((number + 300))
    sed -i "/^NumberOfElements/c\NumberOfElements: $result" config.yml

    sbatch -W run_imi.sh; wait;
    mv /n/home03/lestrada/imi_lfs/multi_year_CONUS/imi_output/CONUS_native_preview/preview /n/home03/lestrada/imi_lfs/multi_year_CONUS/imi_output/CONUS_native_preview/preview${number}
    echo "finished ${number} preview"
    # Add 300 to the current number
    
done
