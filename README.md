# HyperMesh 2022 + ANSYS Fluent All-Hex8 CFD Meshing

Reusable Agent Skill (`hypermesh-fluent-hex-meshing`), conformal all-hexahedral (Hex8) CFD meshes, and ANSYS Fluent case files for the `FFF-2` subsea cable/pipe fluid domain (`WATER`).

## Repository Contents

### Reusable Agent Skill
- [`.agents/skills/hypermesh-fluent-hex-meshing/`](.agents/skills/hypermesh-fluent-hex-meshing/SKILL.md)
  - `SKILL.md` — 6-phase workflow (CAD/BC inspection → parametric multi-block O-grid Hex8 → dual export → dual independent audit → genuine HyperMesh 2022 3D contour screenshots → Fluent import & physics sanity check)
  - `scripts/validate_fluent_msh.py` — Independent vectorized validator for 3D quad-face Fluent ASCII `.msh`
  - `scripts/hm_audit_and_organize.tcl` — Read-only HyperMesh 2022 `hmbatch.exe` mesh audit script
  - `scripts/hm_capture_3d_quality.tcl` — Genuine HyperMesh 2022 native 3D `*tablecontour` + `hwi CaptureScreen` screenshot script
  - `references/hm2022_tcl_pitfalls.md` — Verified HyperMesh 2022 Tcl API quirks & fixes
  - `references/fluent_mesh_quality_and_setup.md` — Fluent quality gates, `mm → m` scale trap, `h5dump` `.cas.h5` guide & drag sanity check

### Mesh, CAD & Fluent Case Files
| File | Units | Description |
| :--- | :---: | :--- |
| `1_refined_4x.msh` | **`m`** | Refined ~4.1× pure Hex8 Fluent mesh (`629,910` cells), boundaries matched to `1.cas`/`1.cas.h5` (`INLET`, `OUTLET`, `FSI_WALL`, `WALL`) |
| `1_refined_4x.hm` | `mm` | HyperMesh 2022 model matching `1_refined_4x.msh` face-for-face (includes `geometry_cad`) |
| `FFF-2_WATER_FLUENT_HEX.msh` | **`m`** | Baseline 1× pure Hex8 Fluent mesh (`153,850` cells, 7 boundary zones) |
| `FFF-2_WATER_FLUENT_HEX.hm` | `mm` | Baseline 1× HyperMesh 2022 model |
| `1.cas` | `mm` | User-customized Fluent ASCII case exported from HyperMesh (`INLET`, `OUTLET`, `FSI_WALL`, `WALL`) |
| `1.cas.h5` | `mm` | User Fluent HDF5 case (remember to scale `mm → m` by `0.001` in Fluent!) |
| `FFF-2.stp` | `mm` | Original CAD geometry |
| `FFF-2_WATER_clean.hm` | `mm` | Cleaned fluid-domain CAD in HyperMesh 2022 |
| `FFF-2_WATER_HEX.hm` | `mm` | Earlier HyperMesh `solidmap` baseline for comparison |

## Mesh Quality Summary (1× vs 4× Refined)

| Metric | Baseline (`153,850` Hex8) | Refined 4× (`629,910` Hex8) |
| :--- | :---: | :---: |
| Pipe circumferential facets | 20 | **30** |
| O-grid radial layers | 5 | **9** |
| Axial slices | 312 | **478** |
| Free edges (`^edges`) / Neg. volume | 0 / 0 | **0 / 0** |
| Face orientation errors (int / bnd) | 0 / 0 | **0 / 0** |
| Fluent Orthogonal Quality | min `0.1739` / avg `0.9159` | min **`0.1549`** / avg **`0.9238`** (`< 0.15`: 0) |
| Fluent Equiangle Skewness | max `0.8754` / avg `0.1459` | max `0.9017` / avg **`0.1342`** (`> 0.95`: 0) |
| HyperMesh 3D Jacobian | min `0.4506` / avg `0.9586` | min **`0.4592`** / avg **`0.9740`** (`< 0.3`: 0) |
| HyperMesh 3D Warpage | max `19.35°` / avg `0.0369°` | max **`12.71°`** / avg **`0.0219°`** (`> 15°`: 0) |
| `FSI_WALL` CAD radial error (max) | `0.0103 mm` | **`0.0104 mm`** |

## Quick Usage

### 1. Import into ANSYS Fluent
- **`1_refined_4x.msh` is already in meters (`m`)** (`X: -1 ~ 1 m`, `Y: -8.103 ~ -3 m`, `Z: -364 ~ -5.495 m`).
- Open Fluent 3D → **`File → Read → Mesh...`** → select `1_refined_4x.msh` (**do NOT scale by `0.001`**).
- Set fluid material (`seawater`: `ρ = 1025 kg/m³`, `μ = 0.001 Pa·s`), inlet velocity on `INLET`, initialize, and run.

### 2. Reuse the Skill in Other Agents
- **Antigravity**: Copy `.agents/skills/hypermesh-fluent-hex-meshing/` to `~/.gemini/config/skills/` (global) or keep it in `.agents/skills/` (workspace).
- **Claude Code / Codex / Cursor**: Copy `.agents/skills/hypermesh-fluent-hex-meshing/` into `.claude/skills/`, `.codex/skills/`, or `.cursor/skills/`.
