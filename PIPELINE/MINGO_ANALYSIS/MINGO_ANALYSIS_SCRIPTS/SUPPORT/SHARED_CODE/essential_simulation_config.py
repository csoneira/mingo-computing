"""Explicit simulation configuration; no archive or default-path lookup."""
import numpy as np
import pandas as pd


def simulation_geometry(registry,name,*,param_hash=None,dat_path=None):
    if registry is None:
        raise ValueError("Station 0 requires --simulation-registry")
    table=pd.read_csv(registry,dtype={"param_hash":str})
    columns=[f"z_plane_{p}" for p in range(1,5)]
    if not {"param_hash",*columns}.issubset(table.columns):
        raise ValueError("Incomplete simulation configuration")
    rows=table.loc[table["file_name"].eq(name+".dat")] if "file_name" in table else table.iloc[0:0]
    if len(rows)>1:
        raise ValueError("Ambiguous simulation file configuration")
    if len(rows)==1:
        row=rows.iloc[0]
        if pd.notna(row["param_hash"]):
            recorded=str(row["param_hash"]).strip()
            if param_hash and recorded!=param_hash:
                raise ValueError("Simulation configuration file/hash conflict")
            param_hash=recorded
    if dat_path is not None:
        # When present, a recorded DAT hash is independent identity evidence,
        # even if the registry already resolved the acquisition by filename.
        with dat_path.open("r",encoding="ascii") as stream:
            header=stream.readline().strip()
        if header.startswith("# param_hash="):
            recorded=header.split("=",1)[1].strip()
            if not recorded:
                raise ValueError("Empty simulation DAT parameter identity")
            if param_hash and recorded!=param_hash:
                raise ValueError("Simulation configuration DAT/hash conflict")
            param_hash=recorded
    if not param_hash:
        raise ValueError("Missing simulation parameter identity")
    matches=table.loc[table["param_hash"].eq(param_hash),columns].drop_duplicates()
    if len(matches)!=1:
        raise ValueError("Missing or conflicting configured simulation geometry")
    z=matches.iloc[0].to_numpy(dtype=float)
    if not np.isfinite(z).all() or len(np.unique(z))!=4:
        raise ValueError("Invalid configured simulation geometry")
    return z,param_hash
