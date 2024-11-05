# CONUS modifications
The following custom modifications were made to the IMI standard code for application to CONUS:
- Time step for simulations was halved from 300 --> 150 seconds to prevent courant number issue
    - this issue caused december atmospheric concentrations to skyrocket
    - This fix required changing src/inversion_scripts/postproc_diags.py to postprocess file *0002z.nc4 instead of 0005z.nc4
- Custom shapefile was used to generate native state vector
- Clustering respects state lines
- Clustering used the annual mean of estimated averaging kernel sensitivities taking into account data for 5 years of observations (2019-2023) with water obs (but not for full inversion)
