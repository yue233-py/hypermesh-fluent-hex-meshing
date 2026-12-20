# Fluent Mesh Quality Gates, Unit Traps & Diagnostics

## 1. Recommended Quality Gates (3D Pure Hex8)

| Metric | Source | Hard Limit | Target | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Negative Volume** | Fluent / `.msh` | `0` | `0` | Mandatory |
| **Face Orientation Errors** | `.msh` RHR | `0` | `0` | Interior `n·(c1-c0) > 0`, boundary `n·(fc-c0) > 0` |
| **Free Edges (`^edges`)** | HyperMesh | `0` | `0` | Ensures watertight domain |
| **Orthogonal Quality** | Fluent | `> 0.10` | `min ≥ 0.15`, `avg > 0.85` | Key FVM convergence metric |
| **Equiangle Skewness** | Fluent | `< 0.95` | `max < 0.90`, `avg < 0.20` | Near oblique CAD intersections, geometric floor applies |
| **Jacobian (3D)** | HyperMesh | `> 0.0` | `min ≥ 0.30`, `avg > 0.90` | Hex8 quality & mapping stability |
| **Warpage (3D)** | HyperMesh | `< 30°` | `max < 15°`, `avg < 0.1°` | Eliminates folded bend faces |

## 2. The `mm → m` Scale Trap (1,000,000× Force Error)

- Mesh files (`.cas` / `.msh`) store **unitless numbers**. Fluent defaults to **meters (`m`)** on import.
- If a mesh was built in `mm` (e.g., `X = [-1000, 1000]`) and NOT scaled:
  - Fluent treats `1000 mm` as `1000 m` (1 km).
  - Every surface area inflates by **`1000² = 1,000,000×`**, producing forces millions of times too large (while zero inlet velocity still gives ≈ 0 N, hiding the bug!).
- **Viewing Units ≠ Scaling**:
  - In Fluent `Domain → Mesh → Scale...`, **View Length Unit In** only changes display numbers.
  - **Scale / Convert Units (`Mesh Was Created In: mm` → click `Scale` ONCE)** actually multiplies coordinates by `0.001`.
- **Best practice**: Always ship final `.msh` files already converted to **meters (`m`)** and explicitly tell the user **NOT** to scale again.

## 3. HyperMesh CFD Fluent Export Gotchas

- `2D Model` vs `3D Model` radio button selects simulation dimensionality—NOT 2D boundary faces vs 3D volume cells. Always select **`3D Model`**, keeping **both** `fluid*` 3D cells AND all 2D boundary components displayed (`geometry_cad` hidden).
- `Problem found in closedness of external boundary (free edges)` means one or more boundary components covering `fluid*` are hidden or missing.
- Keep volume component names prefixed with `fluid*` (e.g., `fluid_water`).
- HyperMesh `.cas` exports use legacy `(39 ...)` zone tags; standard ASCII `.msh` uses `(45 ...)` decimal zone-ID tags and opens cleanly via `File → Read → Mesh...`.

## 4. Inspecting Fluent `.cas.h5` Without `h5py`

ANSYS ships `h5dump.exe` (e.g., `C:\Program Files\ANSYS Inc\v241\tp\hdf5\1.12.2\winx64\h5dump.exe`):

```powershell
$h5 = "C:\Program Files\ANSYS Inc\v241\tp\hdf5\1.12.2\winx64\h5dump.exe"
& $h5 -d "/meshes/1/nodes/coords/1" -s "0,0" -c "6,3" -y model.cas.h5
& $h5 -d "/meshes/1/faces/zoneTopology/id" -d "/meshes/1/faces/zoneTopology/name" -d "/meshes/1/faces/zoneTopology/zoneType" -y model.cas.h5
& $h5 -d "/settings/Thread Variables" -y model.cas.h5
& $h5 -d "/settings/Rampant Variables" -y model.cas.h5
```

## 5. Quick CFD Force / Pressure Sanity Check

Always verify computed wall forces against first principles:
- Dynamic pressure: $q = \frac{1}{2}\rho V^2$
- Projected area (cylinder): $A_{\text{proj}} \approx A_{\text{surf}} / \pi$
- Expected drag force: $F_D \approx C_d \cdot q \cdot A_{\text{proj}}$ (typical bluff cylinder/cable near seabed $C_d \approx 0.7 \text{–} 1.2$ at $\text{Re} \sim 10^5 \text{–} 10^6$).
- Note: Using `wall` (no-slip) on top free surface or far-field ends is conservative; switch those far-field faces to `symmetry` when physical realism requires zero shear.
