"""Portable, opt-in host-budget policy for a separately qualified Tela engine.

Pure policy helpers only; the historical public R3/R4 launcher is not changed.
A caller must independently verify engine signature/identity, reserved-pool topology,
native command legality, original resource locks, and runtime guard.
"""
import os
import re
import stat
from pathlib import Path

MIB_KIB=1024
GIB_BYTES=1024**3
DEFAULT_HOST_MIN_KIB=2500*MIB_KIB
HOST_MARGIN_KIB=512*MIB_KIB
EXAMPLE_CAP_MIB=2917

def eligible_render(kind,size,frames,*,engine_qualified,reserved_pool_verified):
    geo=re.fullmatch(r"([0-9]+)x([0-9]+)",size or "") if isinstance(size,str) else None
    legal_geometry=bool(geo and all(int(x)>0 and int(x)%32==0 for x in geo.groups()))
    legal_frames=type(frames) is int and frames>=1
    return bool(kind=="render" and legal_geometry and legal_frames and engine_qualified is True and reserved_pool_verified is True)

def native_host_cap(info,minimum=DEFAULT_HOST_MIN_KIB,maximum=EXAMPLE_CAP_MIB):
    """Return native host budget in MiB. Inputs from procfs are KiB or page count."""
    keys=("MemTotal","HugePages_Total","Hugepagesize","MemAvailable","Hugetlb")
    if any(type(info.get(k)) is not int or info[k]<0 for k in keys):
        raise ValueError("Unknown or malformed memory accounting")
    if type(minimum) is not int or minimum<DEFAULT_HOST_MIN_KIB or type(maximum) is not int or maximum<512:
        raise ValueError("Invalid protected host policy")
    reserved=info["HugePages_Total"]*info["Hugepagesize"]
    if reserved!=info["Hugetlb"] or not 0<reserved<info["MemTotal"]:
        raise RuntimeError("Reserved pool topology mismatch")
    physical=info["MemTotal"]-reserved
    cap=min(maximum,min(physical,info["MemAvailable"]-minimum-HOST_MARGIN_KIB)//MIB_KIB)
    if cap<512:raise RuntimeError("Render host admission: insufficient protected RAM")
    return cap

def validate_spill_directory(spill,volume_root):
    """Explicit existing absolute staging directory on verified volume, owned by caller, 0700."""
    p=Path(spill);root=Path(volume_root)
    if not p.is_absolute() or not root.is_absolute() or p.is_symlink() or p.resolve()!=p or not p.is_dir() or root.resolve()!=root or not root.is_dir() or not p.is_relative_to(root) or p==root:
        raise RuntimeError("Protected staging directory unavailable")
    st=p.stat()
    if st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700 or st.st_dev!=root.stat().st_dev:
        raise RuntimeError("Protected staging identity mismatch")
    return p

def reserve_ok(data_free_bytes,output_free_bytes,*,data_floor_gib=8,output_floor_gib=8):
    """Check both volumes on admission and during execution. Output 6 GiB requires explicit choice."""
    if type(data_floor_gib) is not int or data_floor_gib<8 or type(output_floor_gib) is not int or output_floor_gib<6:
        raise ValueError("Invalid protected disk reserve")
    return (type(data_free_bytes) is int and type(output_free_bytes) is int and
            data_free_bytes>=data_floor_gib*GIB_BYTES and output_free_bytes>=output_floor_gib*GIB_BYTES)
