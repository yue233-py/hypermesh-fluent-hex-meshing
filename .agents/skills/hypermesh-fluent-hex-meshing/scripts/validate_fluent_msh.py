from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path
import numpy as np


def validate_fluent_msh(msh_path: Path) -> int:
    t0 = time.time()
    if not msh_path.exists():
        print(f"ERROR: File not found: {msh_path}", file=sys.stderr)
        return 2

    print(f"=== INDEPENDENT FLUENT .MSH VALIDATION ===")
    print(f"File: {msh_path} ({msh_path.stat().st_size / 1e6:.2f} MB)")

    dim = None
    total_nodes_hdr = None
    total_cells_hdr = None
    total_faces_hdr = None
    cell_sections: list[tuple[int, int, int, int]] = []  # (zid, c0, c1, ctype)
    nodes = None
    face_zones: list[dict] = []
    zone_specs: dict[int, tuple[str, str]] = {}

    with msh_path.open("r", encoding="ascii", buffering=16 * 1024 * 1024) as f:
        while True:
            raw = f.readline()
            if not raw:
                break
            line = raw.strip()
            if not line or line.startswith("(0 "):
                continue
            if line == "(2 3)":
                dim = 3
                continue
            if line == "(2 2)":
                dim = 2
                continue
            m10h = re.match(r"^\(10\s+\(0\s+1\s+([0-9a-fA-F]+)\s+0(?:\s+([23]))?\)\)$", line)
            if m10h:
                total_nodes_hdr = int(m10h.group(1), 16)
                continue
            m10d = re.match(r"^\(10\s+\(1\s+1\s+([0-9a-fA-F]+)\s+1\s+([23])\)\($", line)
            if m10d:
                cnt = int(m10d.group(1), 16)
                nd = int(m10d.group(2))
                arr = np.empty((cnt, nd), dtype=np.float64)
                k = 0
                while True:
                    nl = f.readline().strip()
                    if not nl:
                        continue
                    end = nl.endswith("))")
                    if end:
                        nl = nl[:-2].strip()
                    if nl:
                        vals = nl.split()
                        arr[k, :nd] = [float(v) for v in vals[:nd]]
                        k += 1
                    if end:
                        break
                assert k == cnt, f"Node count mismatch: {k} != {cnt}"
                nodes = arr
                continue
            m12h = re.match(r"^\(12\s+\(0\s+1\s+([0-9a-fA-F]+)\s+0(?:\s+0)?\)\)$", line)
            if m12h:
                total_cells_hdr = int(m12h.group(1), 16)
                continue
            m12d = re.match(r"^\(12\s+\(([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+1\s+([0-9a-fA-F]+)\)\)$", line)
            if m12d:
                cell_sections.append((
                    int(m12d.group(1), 16),
                    int(m12d.group(2), 16),
                    int(m12d.group(3), 16),
                    int(m12d.group(4), 16),
                ))
                continue
            m13h = re.match(r"^\(13\s+\(0\s+1\s+([0-9a-fA-F]+)\s+0(?:\s+0)?\)\)$", line)
            if m13h:
                total_faces_hdr = int(m13h.group(1), 16)
                continue
            m13d = re.match(r"^\(13\s+\(([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\)\($", line)
            if m13d:
                zid = int(m13d.group(1), 16)
                f0 = int(m13d.group(2), 16)
                f1 = int(m13d.group(3), 16)
                bc = int(m13d.group(4), 16)
                ftype = int(m13d.group(5), 16)
                cnt = f1 - f0 + 1
                if ftype != 4:
                    raise ValueError(f"Only quad-face (type 4) meshes are supported by this fast validator; got type {ftype} in zone {zid}")
                fl = np.empty((cnt, 6), dtype=np.int64)
                k = 0
                while True:
                    nl = f.readline().strip()
                    if not nl:
                        continue
                    end = nl.endswith("))")
                    if end:
                        nl = nl[:-2].strip()
                    if nl:
                        p = nl.split()
                        fl[k, 0] = int(p[0], 16)
                        fl[k, 1] = int(p[1], 16)
                        fl[k, 2] = int(p[2], 16)
                        fl[k, 3] = int(p[3], 16)
                        fl[k, 4] = int(p[4], 16)
                        fl[k, 5] = int(p[5], 16)
                        k += 1
                    if end:
                        break
                assert k == cnt, f"Face zone {zid} count mismatch: {k} != {cnt}"
                face_zones.append({"zid": zid, "bc": bc, "ftype": ftype, "faces": fl})
                continue
            m45 = re.match(r"^\((?:45|39)\s+\((\d+)\s+([^\s]+)\s+([^\s\)]+)\)\(\)\)$", line)
            if m45:
                zone_specs[int(m45.group(1))] = (m45.group(2), m45.group(3))
                continue
            # Ignore other harmless sections

    assert dim == 3, f"Expected 3D mesh, got dim={dim}"
    assert nodes is not None and total_nodes_hdr == len(nodes), "Node header/count mismatch"
    n_cells = int(total_cells_hdr)
    all_hex8 = all(ct == 4 for _, _, _, ct in cell_sections) and len(cell_sections) > 0
    all_faces = np.vstack([z["faces"] for z in face_zones])
    assert total_faces_hdr == len(all_faces), f"Face count mismatch: {total_faces_hdr} != {len(all_faces)}"

    # Duplicate face check
    skeys = np.ascontiguousarray(np.sort(all_faces[:, :4], axis=1), dtype=np.uint32)
    rv = skeys.view(np.dtype((np.void, 16))).ravel()
    order = np.argsort(rv, kind="mergesort")
    dups = int(np.sum(rv[order[:-1]] == rv[order[1:]]))
    del skeys, rv, order

    # Cell face counts & watertightness
    c0 = all_faces[:, 4] - 1
    c1 = all_faces[:, 5] - 1
    has_c1 = c1 >= 0
    n_int = int(np.sum(has_c1))
    n_bnd = int(np.sum(~has_c1))

    cell_fc = np.zeros(n_cells, dtype=np.int64)
    np.add.at(cell_fc, c0, 1)
    np.add.at(cell_fc, c1[has_c1], 1)

    pts = nodes[all_faces[:, :4] - 1]
    fc = np.mean(pts, axis=1)
    avec = 0.5 * np.cross(pts[:, 2] - pts[:, 0], pts[:, 3] - pts[:, 1])
    areas = np.linalg.norm(avec, axis=1)
    fn = avec / np.maximum(areas[:, None], 1e-30)
    flux = np.einsum("ni,ni->n", fc, avec) / 3.0

    cell_vols = np.zeros(n_cells, dtype=np.float64)
    np.add.at(cell_vols, c0, flux)
    np.add.at(cell_vols, c1[has_c1], -flux[has_c1])

    cell_nsum = np.zeros((n_cells, 3), dtype=np.float64)
    cell_ncnt = np.zeros(n_cells, dtype=np.int64)
    psum = np.sum(pts, axis=1)
    np.add.at(cell_nsum, c0, psum)
    np.add.at(cell_ncnt, c0, 4)
    np.add.at(cell_nsum, c1[has_c1], psum[has_c1])
    np.add.at(cell_ncnt, c1[has_c1], 4)
    cell_centers = cell_nsum / np.maximum(cell_ncnt[:, None], 1)

    # Right-hand-rule face orientation checks & Fluent Orthogonal Quality
    df0 = fc - cell_centers[c0]
    dot0 = np.einsum("ni,ni->n", fn, df0)
    bad_rhr_bnd = int(np.sum(dot0[~has_c1] <= 0.0))

    c0i = c0[has_c1]
    c1i = c1[has_c1]
    fni = fn[has_c1]
    dc = cell_centers[c1i] - cell_centers[c0i]
    dot_dc = np.einsum("ni,ni->n", fni, dc)
    bad_rhr_int = int(np.sum(dot_dc <= 0.0))

    oq_cell = np.ones(n_cells, dtype=np.float64)
    d0 = dot0 / np.maximum(np.linalg.norm(df0, axis=1), 1e-30)
    np.minimum.at(oq_cell, c0, d0)

    d_nb = dot_dc / np.maximum(np.linalg.norm(dc, axis=1), 1e-30)
    np.minimum.at(oq_cell, c0i, d_nb)
    np.minimum.at(oq_cell, c1i, d_nb)

    df1 = fc[has_c1] - cell_centers[c1i]
    d1 = np.einsum("ni,ni->n", -fni, df1) / np.maximum(np.linalg.norm(df1, axis=1), 1e-30)
    np.minimum.at(oq_cell, c1i, d1)

    # Equiangle Skewness
    fskew = np.zeros(len(all_faces), dtype=np.float64)
    for idx in range(4):
        u = pts[:, (idx + 1) % 4] - pts[:, idx]
        v = pts[:, (idx - 1) % 4] - pts[:, idx]
        denom = np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-30)
        ct = np.clip(np.einsum("ni,ni->n", u, v) / denom, -1.0, 1.0)
        th = np.degrees(np.arccos(ct))
        fskew = np.maximum(fskew, np.abs(th - 90.0) / 90.0)

    max_skew_cell = np.zeros(n_cells, dtype=np.float64)
    np.maximum.at(max_skew_cell, c0, fskew)
    np.maximum.at(max_skew_cell, c1i, fskew[has_c1])

    mins = nodes.min(axis=0)
    maxs = nodes.max(axis=0)
    span = float(np.max(maxs - mins))
    neg_vols = int(np.sum(cell_vols <= 0.0))
    watertight_ok = (6 * n_cells == 2 * n_int + n_bnd) if all_hex8 else None

    print(f"Elapsed: {time.time()-t0:.1f}s | Dim: {dim}D | Nodes: {len(nodes):,} | Cells: {n_cells:,} (all_hex8={all_hex8})")
    print(f"Total Faces: {len(all_faces):,} (Interior: {n_int:,}, Boundary: {n_bnd:,}, Duplicates: {dups})")
    print(f"Cell Face Count: min={cell_fc.min()}, max={cell_fc.max()} | Watertight (6*N==2*I+B): {watertight_ok}")
    print(f"Node Bounds: X=[{mins[0]:.4f}, {maxs[0]:.4f}] Y=[{mins[1]:.5f}, {maxs[1]:.4f}] Z=[{mins[2]:.4f}, {maxs[2]:.6f}]")
    if span > 5000.0:
        print(f"WARNING: Max domain span is {span:.1f} — mesh may still be in mm! Scale by 0.001 in Fluent (mm -> m).")
    print(f"Face Orientation Errors: interior={bad_rhr_int}, boundary={bad_rhr_bnd}")
    print(f"Cell Volume: min={cell_vols.min():.4e}, max={cell_vols.max():.4e}, neg_vol={neg_vols}")
    print(f"Fluent Orthogonal Quality: min={oq_cell.min():.4f}, p0.1={np.percentile(oq_cell, 0.1):.4f}, avg={oq_cell.mean():.4f}")
    print(f"  <0.15: {int(np.sum(oq_cell < 0.15))}, <0.20: {int(np.sum(oq_cell < 0.20))} ({100*np.mean(oq_cell < 0.20):.3f}%), >=0.80: {int(np.sum(oq_cell >= 0.80)):,} ({100*np.mean(oq_cell >= 0.80):.2f}%)")
    print(f"Equiangle Skewness: max={max_skew_cell.max():.4f}, p99.9={np.percentile(max_skew_cell, 99.9):.4f}, avg={max_skew_cell.mean():.4f}")
    print(f"  >0.85: {int(np.sum(max_skew_cell > 0.85))} ({100*np.mean(max_skew_cell > 0.85):.3f}%), >0.95: {int(np.sum(max_skew_cell > 0.95))}")

    print("Zones:")
    for zid, c_start, c_end, ct in cell_sections:
        zt, zn = zone_specs.get(zid, ("?", "?"))
        print(f"  cell zone {zid:2d}: {zn:18s} ({zt:15s}), {c_end - c_start + 1:,} cells (ctype={ct})")
    offset = 0
    for z in face_zones:
        cnt = len(z["faces"])
        zt, zn = zone_specs.get(z["zid"], ("?", "?"))
        z_area = float(areas[offset:offset + cnt].sum())
        offset += cnt
        print(f"  face zone {z['zid']:2d}: {zn:18s} ({zt:15s}), {cnt:8,} faces, area={z_area:.4f}")

    failed = []
    if dups != 0:
        failed.append(f"duplicates={dups}")
    if bad_rhr_int != 0 or bad_rhr_bnd != 0:
        failed.append(f"rhr_errors=({bad_rhr_int},{bad_rhr_bnd})")
    if neg_vols != 0:
        failed.append(f"neg_vol={neg_vols}")
    if all_hex8 and not watertight_ok:
        failed.append("watertightness_failed")

    if failed:
        print(f"FAIL: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("PASS: All critical topology, orientation, and volume checks passed.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Independent validator for 3D quad-face Fluent ASCII .msh files.")
    parser.add_argument("msh_path", type=Path, help="Path to Fluent ASCII .msh file")
    args = parser.parse_args()
    raise SystemExit(validate_fluent_msh(args.msh_path))


if __name__ == "__main__":
    main()
