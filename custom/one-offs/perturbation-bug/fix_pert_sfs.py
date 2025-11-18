import os
import sys
import yaml
import numpy as np
import pickle

def fix_pert_sfs(config_path):
    
    config = yaml.load(open(config_path), Loader=yaml.FullLoader)
    pert_sfs_path = os.path.join(
        config["OutputPath"],
        config["RunName"],
        "archive_perturbation_sfs",
        "pert_sf_1.npz",
    )
    perts = np.load(pert_sfs_path)
    perts = dict(perts)
    perts["effective_pert_sf"] = perts["effective_pert_sf"] + 1.0
    np.savez(pert_sfs_path, **perts)
    
    

if __name__ == "__main__":
    try:
        config_path = sys.argv[1]
    except:
        raise ValueError(
            "Please provide a configuration file path. eg. python fix_pert_sfs.py config.yml"
        )

    # fix the bug
    fix_pert_sfs(config_path)
