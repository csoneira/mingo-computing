"""Explicit essential event column ownership and lifetime.

The numerical kernels retain their existing private mask names. Only the
file boundary translates them to one public activity family, without aliases.
"""
from .reconstruction_activity import MEASUREMENT_COLUMNS
from .raw_activation import WIDTHS, LEVELS

IDENTITY = ("event_id","datetime","acquisition_type","param_hash")
Z = ("z1","z2","z3","z4")
STRIPS = tuple(f"p{p}_s{s}_{k}_cal" for p in range(1,5) for s in range(1,5)
               for k in ("qsum","qdif","tsum","tdif"))
PLANES = tuple(f"p{p}_{k}" for p in range(1,5)
               for k in ("qsum","qdif","tsum","tdif","xpos","ypos"))
TRACK_INPUT = tuple(f"p{p}_{k}" for p in range(1,5)
                    for k in ("qsum","tsum","xpos","ypos"))
TRACK = ("x0","y0","t0","s","xp","yp")
TRACK_STATES = ("track_fit_eligible","track_fit_attempted","track_fit_successful","track_fit_accepted")
RESIDUALS = tuple(f"tim_{k}_{p}" for k in (
    "res_ystr","res_tsum","res_tdif","ext_res_ystr","ext_res_tsum","ext_res_tdif")
    for p in range(1,5))
DIAGNOSTICS = ("timtrack_iterations","timtrack_conv_distance","timtrack_converged")


def activity_name_map(task):
    """Old kernel names -> one consistent public activity family."""
    width=WIDTHS[task]
    level=LEVELS[task]
    prefix=f"activity_{width}bit"
    names={f"pre_{level}_activity":f"{prefix}_pre",
           f"passes_task_{task}":f"{prefix}_filter",
           f"pos_{level}_activity":f"{prefix}_pos"}
    names.update({f"{prefix}_{WIDTHS[target]}bit":f"{prefix}_pre_to_{WIDTHS[target]}bit"
                  for target in range(task+1,5)})
    return names


ACTIVITY_MAP={key:value for task in range(5) for key,value in activity_name_map(task).items()}
INTERNAL_ACTIVITY={value:key for key,value in ACTIVITY_MAP.items()}
ACTIVITY_OWNED=tuple(tuple(activity_name_map(task).values()) for task in range(5))
GENERATED=(
    (*IDENTITY,*MEASUREMENT_COLUMNS,*ACTIVITY_OWNED[0]),
    ACTIVITY_OWNED[1],
    (*ACTIVITY_OWNED[2],*Z,*STRIPS),
    (*ACTIVITY_OWNED[3],*PLANES),
    (*ACTIVITY_OWNED[4],*TRACK_STATES,*TRACK,*RESIDUALS,*DIAGNOSTICS),
)


def column_roles(task):
    """Disjoint roles for this stage, including still-live inherited fields.

    All agreed activity masks remain scientific data, even after their local
    numerical use. PREVIOUS means expired magnitudes, not identity or masks.
    """
    if task not in range(5):
        raise ValueError("Require task 0..4")
    masks=tuple(name for block in ACTIVITY_OWNED[:task+1] for name in block)
    live=(*IDENTITY,*(
        MEASUREMENT_COLUMNS if task<2 else
        (*Z,*STRIPS) if task==2 else
        (*Z,*TRACK_INPUT) if task==3 else
        (*Z,*TRACK_INPUT,*TRACK,"track_fit_accepted")
    ),ACTIVITY_OWNED[task][2])
    if task==4:
        live+=("activity_16bit_pos","activity_4bit_pos")
    science=tuple(name for name in masks if name not in live)
    if task==3:
        science+=tuple(name for name in PLANES if name not in TRACK_INPUT)
    if task==4:
        science+=(*TRACK_STATES[:3],*RESIDUALS)
    previous=(() if task<2 else MEASUREMENT_COLUMNS if task==2 else
              (*MEASUREMENT_COLUMNS,*STRIPS) if task==3 else
              (*MEASUREMENT_COLUMNS,*STRIPS,*(name for name in PLANES if name not in TRACK_INPUT)))
    return {"NEXT":live,"SCIENCE":science,"PREVIOUS":previous,
            "ANCILLARY":DIAGNOSTICS if task==4 else ()}


def output_columns(task,keep_previous=False,keep_ancillary=False):
    """Exact ordered schema; no transient or duplicated fields."""
    roles=column_roles(task)
    allowed=set(roles["NEXT"])|set(roles["SCIENCE"])
    if keep_previous:
        allowed.update(roles["PREVIOUS"])
    if keep_ancillary:
        allowed.update(roles["ANCILLARY"])
    return tuple(name for block in GENERATED[:task+1] for name in block if name in allowed)


def schema_matches(columns,task):
    """Accept only the default or explicitly optional retention schemas."""
    actual=tuple(columns)
    return any(actual==output_columns(task,p,a) for p in (False,True) for a in (False,True))
