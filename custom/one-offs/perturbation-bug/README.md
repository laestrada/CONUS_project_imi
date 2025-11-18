# Pertutbation bug fix scripts
The scripts in this directory fix an issue with the Jacobian calculation that was present prior to [this PR](https://github.com/geoschem/integrated_methane_inversion/pull/290). My inversions for 2019 and 2020 were affected by this bug. Running these scripts (first fix_buggyK.py and then fix_pert_sfs.py) fixed the issue. The errors had very small impacts on the results.

# August 5, 2025 -- update
The previous PR bugfix was in error. I have now reverted the change in [this PR](https://github.com/geoschem/integrated_methane_inversion/pull/353). I have updated fix_buggyK.py to revert the change in the Jacobian calculation for all years. I have also updated fix_pert_sfs.py to fix the perturbation SFs for all years by adding 1 to the effective perturbation SFs.