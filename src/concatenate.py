"""Concatenate split Prairie View (Bruker) T-series tif stacks.

Prairie View splits large T-series into multiple OME-TIFFs, e.g.
    TSeries-ReachingF-001_Cycle00001_Ch2_000001.ome.tif
    TSeries-ReachingF-001_Cycle00001_Ch2_000002.ome.tif
This script finds every session folder under a parent directory and writes
one ImageJ-compatible stack per cycle/channel, equivalent to
ImageJ > Image > Stacks > Tools > Concatenate:
    TSeries-ReachingF-001_Cycle00001_Ch2_concat.tif

A session folder is any directory whose name starts with "TSeries" and that
contains a Prairie XML file with the same name (TSeries-XXX/TSeries-XXX.xml). Only tifs directly inside
that folder are used, so copies in subfolders (e.g. "Green for suite2p") are
ignored.

Usage:
    python concat_prairie_tifs.py D:/GrC_NearFar/L6751
    python concat_prairie_tifs.py D:/GrC_NearFar --channel 2 --out-dir session
"""

import argparse
import re
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import tifffile

PART_RE = re.compile(r"^(?P<base>.+_Cycle\d+_Ch(?P<ch>\d+))_(?P<part>\d+)\.ome\.tif$")


def find_session_dirs(parent):
    """Yield TSeries* folders that contain <folder name>.xml (Prairie session folders)."""
    for xml in sorted(parent.rglob("TSeries*.xml")):
        if xml.stem == xml.parent.name and xml.parent.name.startswith("TSeries"):
            yield xml.parent


def group_parts(session_dir, channel):
    """Return {base_name: [part paths sorted by part number]} for one channel."""
    groups = defaultdict(list)
    for f in session_dir.glob("*.ome.tif"):
        m = PART_RE.match(f.name)
        if m and int(m["ch"]) == channel:
            groups[m["base"]].append((int(m["part"]), f))
    return {base: [f for _, f in sorted(parts)] for base, parts in groups.items()}


def iter_frames(paths, n_total, *, check_cancel=None):
    # is_ome=False: otherwise tifffile follows the companion OME metadata and
    # treats all files of the series as one dataset.
    done = 0
    step = max(1, n_total // 200)
    for p in paths:
        if check_cancel is not None:
            check_cancel()
        with tifffile.TiffFile(p, is_ome=False) as tif:
            for page in tif.pages:
                yield page.asarray()
                done += 1
                if done % step == 0 or done == n_total:
                    if check_cancel is not None:
                        check_cancel()
                    print_progress(done, n_total)


def print_progress(done, total, width=40):
    filled = int(width * done / total)
    bar = "#" * filled + "-" * (width - filled)
    print(f"\r         [{bar}] {100 * done / total:5.1f}% ({done}/{total} frames)", end="", flush=True)


def concat_stack(paths, out_path, *, check_cancel=None):
    shapes, dtypes, n_frames = set(), set(), 0
    for p in paths:
        if check_cancel is not None:
            check_cancel()
        with tifffile.TiffFile(p, is_ome=False) as tif:
            n_frames += len(tif.pages)
            shapes.add(tif.pages[0].shape)
            dtypes.add(tif.pages[0].dtype)
    if len(shapes) != 1 or len(dtypes) != 1:
        raise ValueError(f"Inconsistent frame shape/dtype across parts: {shapes}, {dtypes}")
    shape, dtype = shapes.pop(), dtypes.pop()

    # Write to a temp name first so an interrupted run never leaves a
    # truncated file that looks finished.
    with NamedTemporaryFile(dir=out_path.parent, prefix="concat-", suffix=".partial", delete=False) as temp_file:
        tmp_path = Path(temp_file.name)
    try:
        tifffile.imwrite(
            tmp_path,
            iter_frames(paths, n_frames, check_cancel=check_cancel),
            shape=(n_frames, *shape),
            dtype=dtype,
            imagej=True,
            metadata={"axes": "TYX"},
            bigtiff=n_frames * np.prod(shape) * np.dtype(dtype).itemsize > 2**32 - 2**25,
        )
        if check_cancel is not None:
            check_cancel()
        print()  # end the progress bar line
        tmp_path.replace(out_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return n_frames


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parent", type=Path, help="Parent directory to search for session folders")
    ap.add_argument("--channel", type=int, default=2, help="Channel number to concatenate (default: 2)")
    ap.add_argument(
        "--out-dir",
        default="parent",
        help="Where to save outputs: 'parent' (folder containing the session folder, default), "
        "'session' (inside the session folder), or an explicit directory path",
    )
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing concatenated files")
    ap.add_argument("--dry-run", action="store_true", help="List what would be done without writing")
    args = ap.parse_args()

    sessions = list(find_session_dirs(args.parent))
    if not sessions:
        print(f"No Prairie session folders found under {args.parent}")
        return

    for session in sessions:
        groups = group_parts(session, args.channel)
        if not groups:
            print(f"[skip] {session}: no Ch{args.channel} tifs")
            continue

        if args.out_dir == "parent":
            out_dir = session.parent
        elif args.out_dir == "session":
            out_dir = session
        else:
            out_dir = Path(args.out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)

        for base, parts in groups.items():
            out_path = out_dir / f"{base}_concat.tif"
            names = ", ".join(p.name for p in parts)
            if out_path.exists() and not args.overwrite:
                print(f"[exists] {out_path}")
                continue
            if args.dry_run:
                print(f"[dry-run] {names} -> {out_path}")
                continue
            print(f"[concat] {names} -> {out_path}", flush=True)
            n = concat_stack(parts, out_path)
            print(f"         wrote {n} frames")


if __name__ == "__main__":
    main()
