#!/bin/bash

#SBATCH -N 1
#SBATCH -c 32
#SBATCH -p "sapphire,seas_compute,huce_cascade"
#SBATCH -t "3-0:00"
#SBATCH --mem=32000
#SBATCH -o "move1.log"

# Source and destination directories
SOURCE_DIR="/n/holylfs06/LABS/jacob_imi_lab/Users/lestrada/multi_year_CONUS/imi_output/CONUS2019_normal_2600_elements/jacobian_runs"
DEST_DIR="/n/holylfs05/LABS/jacob_lab/Users/lestrada/jacobian_runs_CONUS2019_normal_2600_elements_part2"

# Pattern to match directories
PATTERN="CONUS2019_normal_2600_elements_01*"

# Check if source and destination directories exist
if [ ! -d "$SOURCE_DIR" ]; then
  echo "Source directory does not exist: $SOURCE_DIR"
  exit 1
fi

if [ ! -d "$DEST_DIR" ]; then
  echo "Destination directory does not exist: $DEST_DIR"
  exit 1
fi

# Loop through directories matching the pattern in the source directory
for dir in "$SOURCE_DIR"/$PATTERN; do
  if [ -d "$dir" ]; then
    # Get the directory name
    dir_name=$(basename "$dir")
    
    # Rsync the directory to the destination partition
    rsync -av --remove-source-files "$dir" "$DEST_DIR/"
    
    if [ $? -eq 0 ]; then
      # Create symbolic link from old location to new location
      ln -s "$DEST_DIR/$dir_name" "$SOURCE_DIR/$dir_name"
      
      echo "Moved $dir_name and created symlink."
    else
      echo "Failed to move $dir_name."
    fi
  fi
done
