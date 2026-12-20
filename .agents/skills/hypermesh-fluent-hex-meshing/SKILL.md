---
name: hypermesh-fluent-hex-meshing
description: >-
  End-to-end HyperMesh 2022 + ANSYS Fluent all-hexahedral (Hex8) CFD meshing workflow:
  reading existing CAD/.hm/.cas/.cas.h5 boundary zones, choosing native solidmap vs
  parametric multi-block O-grid Hex8 generation, refining meshes while preserving user
  boundaries, dual-auditing watertightness and 3D quality (Fluent .msh + HyperMesh native
  hmbatch), capturing genuine HyperMesh 2022 3D quality contour screenshots (*tablecontour
  + hwi CaptureScreen), and diagnosing Fluent unit-scale or boundary-condition issues.
  Use this skill whenever the user asks to generate, refine, audit, visualize, screenshot,
  or troubleshoot HyperMesh 2022 hexahedral meshes for ANSYS Fluent.
---

# HyperMesh 2022 + ANSYS Fluent All-Hex CFD Meshing

Reusable 6-phase workflow for producing verified, high-quality, conformal all-Hex8 meshes
compatible with **HyperMesh 2022** and **ANSYS Fluent**.

## Directory Layout

- `./scripts/validate_fluent_msh.py` — Independent, vectorized Fluent 3D ASCII `.msh` validator (works on any `.msh`, zero geometry hardcoding).
- `./scripts/hm_audit_and_organize.tcl` — Read-only HyperMesh 2022 `hmbatch.exe` audit script (element configs, `^edges` free-edge check, native 3D Jacobian / Warpage / Skew / Aspect, component counts, bounding box).
- `./scripts/hm_capture_3d_quality.tcl` — Genuine HyperMesh 2022 Desktop GUI (`hw.exe`) native 3D contour + Legend screenshot script (`*tablecontour` + `hwi CaptureScreen`).
- `./references/hm2022_tcl_pitfalls.md` — Verified HyperMesh 2022 Tcl API quirks and fixes.
- `./references/fluent_mesh_quality_and_setup.md` — Fluent quality gates, `mm → m` scaling trap, `.cas` vs `.msh`, and `h5dump` `.cas.h5` inspection guide.

## Safety Rules

- **Never** overwrite the user's original CAD, `.hm`, `.cas`, `.cas.h5`, or `.msh` files. Always write new outputs to distinct filenames (e.g., `*_refined_4x.msh`, `*_refined_4x.hm`).
- **Never** fake HyperMesh GUI screenshots using matplotlib when the user requests real software screenshots. Always capture genuine views from `hw.exe` via `hwi CaptureScreen`.
- On Windows Python 3.10+ with NumPy/OpenBLAS, set `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, and `MKL_NUM_THREADS=1` if intermittent access violations occur.

---

## 6-Phase Workflow

### Phase 1 — Inspect Inputs, Units & Existing Boundaries
1. Check all files in the workspace (`.stp`/`.iges`, `.hm`, `.msh`, `.cas`, `.cas.h5`).
2. Read the user's finalized boundary names and types before meshing:
   - ASCII `.cas` / `.msh`: match `^\((39|45)\s`.
   - Binary `.cas.h5`: use ANSYS `h5dump.exe` on `/meshes/1/faces/zoneTopology/*`, `/meshes/1/nodes/coords/1`, `/settings/Thread Variables`, and `/settings/Rampant Variables` (see `./references/fluent_mesh_quality_and_setup.md`).
3. Confirm coordinate units (`mm` vs `m`) and check for extreme geometry features (tight gaps `< 1 mm`, high aspect ratio runs, shallow oblique surface intersections, multiple bends).

### Phase 2 — Choose Meshing Strategy & Refinement Parameters
- **Native HyperMesh `solidmap`**: suitable for simple, regular volumes without extreme gaps or tight bends.
- **Parametric multi-block conformal O-grid Hex8** (preferred for pipes, cables, channels, wakes, and extreme aspect/gap geometries):
  - Rebuild analytical $C^1$ centerline/cross-section from CAD.
  - Wrap circular/curved walls with a radial **O-grid collar** (≥ 20–30 circumferential facets, ≥ 5–9 graded radial layers, growth ratio `1.08–1.18`), conforming node-for-node to outer Cartesian blocks.
  - Handle tight bottom gaps (e.g., `0.01 mm`) smoothly so no zero/negative-volume slivers occur.
  - **Refinement scaling rule**: when increasing segment count from $n_{\text{old}}$ to $n_{\text{new}}$, preserve smooth geometric progression via $r_{\text{new}} = r_{\text{old}}^{n_{\text{old}}/n_{\text{new}}}$.
  - For 3-quad triangular transition blocks, ensure the sum of the 3 edge counts is **even** and all three splits $a,b,c > 0$.

### Phase 3 — Dual Export (Fluent `.msh` in `m` + HyperMesh `.hm` in `mm`)
1. Export **Fluent 3D ASCII `.msh` in meters (`m`)** using standard `(45 ...)` zone tags, right-hand-rule outward face normals (`c0 -> c1` for interior faces, `c0 -> face_center` for boundary faces), and the user's exact zone names/types.
2. Export Nastran long-format `.bdf` (`GRID*` + `CHEXA`, scaled to match CAD units, e.g., `mm`) and import into HyperMesh 2022 (`hmbatch.exe`) alongside the cleaned CAD (`geometry_cad`).
3. Organize outer `^faces` into exact boundary components matching the `.msh` **face-for-face**. Use C-speed `*findmark` + `*markdifference` set logic (never rely on `*createmark "by box"` alone—see `./references/hm2022_tcl_pitfalls.md`).

### Phase 4 — Dual Independent Verification (Quality Gates)
Run **both** independent audits before delivering any mesh:

1. **Independent Fluent `.msh` audit**:
   ```powershell
   $env:OMP_NUM_THREADS="1"; $env:OPENBLAS_NUM_THREADS="1"; $env:MKL_NUM_THREADS="1"
   python ./scripts/validate_fluent_msh.py "<path/to/output.msh>"
   ```
   (Use ANSYS CPython e.g. `C:\Program Files\ANSYS Inc\v241\commonfiles\CPython\3_10\winx64\Release\python\python.exe` if system Python lacks NumPy or exhibits instability.)

2. **Native HyperMesh 2022 `hmbatch.exe` audit** (read-only):
   ```powershell
   $env:HM_MODEL_PATH="c:/path/to/output.hm"
   $env:HM_FLUID_COMP="fluid_water"
   & "C:\Program Files\Altair\2022\hwdesktop\hm\bin\win64\hmbatch.exe" -tcl "./scripts/hm_audit_and_organize.tcl"
   ```

**Pass Gates**:
- Pure Hex8 (`tetra4/penta6/pyramid5 = 0`), watertight ($6 N_{\text{cell}} = 2 N_{\text{int}} + N_{\text{bnd}}$), `^edges = 0`, `Duplicates = 0`.
- `neg_vol = 0`, `interior` & `boundary` face orientation errors = `0`.
- Fluent **Orthogonal Quality**: `min >= 0.15` (target `avg > 0.85`).
- Fluent **Equiangle Skewness**: `max < 0.95` (target `< 0.90`, `avg < 0.20`).
- HyperMesh 3D **Jacobian**: `min >= 0.30` (target `>= 0.45`, `avg > 0.90`).
- HyperMesh 3D **Warpage**: `max < 30°` (target `< 15°`, `avg < 0.1°`).
- `.msh` and `.hm` face counts match **exactly** on every boundary zone.

### Phase 5 — Genuine HyperMesh 2022 3D Quality Contour Screenshots
Do **NOT** use toolbar `By Element Quality` (Quality Index mode) for 3D hexes—it is 2D-shell-only and renders grey `No Result`. Use `./scripts/hm_capture_3d_quality.tcl` (`*tablecontour` + `hwi CaptureScreen`):

```powershell
$env:HM_MODEL_PATH="c:/path/to/output.hm"
$env:HM_OUT_PNG="c:/path/to/ogrid_jacobian.png"
$env:HM_FLUID_COMP="fluid_water"
$env:HM_METRIC="jacobian"   # jacobian | warpage | skew | aspect | comp
$env:HM_VIEW="top"          # top | left | right | front | iso1
$env:HM_BOX="-550 -8115 -181200 550 -7500 -179200"
Start-Process -FilePath "C:\Program Files\Altair\2022\hwdesktop\hw\bin\win64\hw.exe" `
  -ArgumentList '/clientconfig','hwfepre.dat','-tcl','<abs/path/to/hm_capture_3d_quality.tcl>' -Wait
```

Always visually inspect every generated PNG before sharing. Note that `*tablecontour` may cache previous `Min/Max` text lines at the bottom of the legend; trust the **color bar tick marks** and the script log output.

### Phase 6 — Fluent Import & Physics Sanity Check
1. If delivering a meters-unit `.msh`, instruct the user: **`File → Read → Mesh...` and do NOT run `mm → m` Scale again**.
2. If inspecting a user `.cas.h5`, check unit bounds, surface areas, fluid density/viscosity, gravity, and boundary types via `h5dump`.
3. Cross-check computed forces/pressures against $q = \frac{1}{2}\rho V^2$ and $F_D \approx C_d \, q \, A_{\text{proj}}$ (see `./references/fluent_mesh_quality_and_setup.md`).
