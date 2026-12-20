# HyperMesh 2022 Tcl & GUI Automation Pitfalls

Verified behaviors observed on **Altair HyperMesh 2022.0.0.33** (`hwfepre.dat` classic client):

1. **Live Python bridge incompatibility**:
   - `CAE-Agent-Hub` `hyperworks_extension` requires HyperWorks `2025+` embedded Python APIs (`hm`/`hw`). On HyperMesh 2022, automate via `hmbatch.exe -tcl <script>` (batch) and `hw.exe /clientconfig hwfepre.dat -tcl <script>` (GUI capture).

2. **`*elementtest*` 3D flag is `4`, NOT `2`**:
   - Passing `2` silently tests **2D shell** elements and returns `0 failed` on a pure Hex8 mesh.
   - Always pass **`4`** for 3D solids:
     ```tcl
     *elementtestjacobian elements 1 0.5 2 4 0 ""
     *elementtestwarpage  elements 1 15  2 4 0 ""
     *elementtestskew     elements 1 70  2 4 0 ""
     ```

3. **Toolbar `By Element Quality` (QI mode = `9`) is 2D-shell-only**:
   - On pure Hex8 solids it paints everything grey **`No Result`**.
   - Use **`hm_getelemcheckvalues mark_id 3 <metric>`** (returns alternating `{eid val ...}` pairs) + **`*tablecreate` / `*tableupdatecolumn` / `*tablecontour`** to render genuine 3D color contours with HyperMesh's native Legend.
   - When switching between multiple `*tablecontour` tables in one session, the legend footer's `Max = ... / Min = ...` text may remain cached from a prior table—always verify against the **color bar tick marks** and logged values.

4. **`*createmark elems ... "by box" ... 0 inside` edge-row overlap**:
   - `0 inside 0 0 0` searches unmasked + masked elements (good), **but** includes adjacent faces touching the box plane (grabbing an extra row of neighbor faces at plane intersections).
   - For exact **all-4-nodes-on-plane** boundary classification at C speed:
     1. `*createmark nodes 1 "by box" $xmin $ymin $zmin $xmax $ymax $zmax 0 inside 0 0 0`
     2. `*findmark nodes 1 1 0 elems 0 2` → intersect with `^faces` → save `cand_ids`.
     3. `*findmark elems 2 1 0 nodes 0 2` → `*markdifference nodes 2 nodes 1` (`n_out`).
     4. If `$n_out > 0`: `*findmark nodes 2 1 0 elems 0 1` → restore `eval *createmark elems 2 $cand_ids` → `*markdifference elems 2 elems 1` (remember `*findmark` may overwrite `elems 2`!).
   - Avoid per-node `hm_getvalue nodes id=$nid dataname=x` loops over 80k+ faces (takes minutes).

5. **GUI screenshots & view orientation**:
   - `hm_windowtofile` inside headless `hmopengl.exe` yields solid black BMPs.
   - Use **`hw.exe /clientconfig hwfepre.dat -tcl`** + **`hwi OpenStack; hwi GetSessionHandle sess; sess CaptureScreen PNG $out 100; hwi CloseStack`**.
   - Flush twice (`*view`; `*window 0 0 0 0 0`; `*plot`; `after 1400; update`) so the OpenGL framebuffer reflects the latest view before capturing.
   - HyperMesh 2022 standard views: `*view "top"` looks along **Z** (X-Y plane), `*view "left"` looks along **X** (Y-Z plane), `*view "iso1"` is isometric.
   - Always call `*quit 1` after headless/capture scripts so hidden `hw.exe` processes do not linger and consume RAM/licenses.

6. **`*writefile` overwrite abort & `hm_getboundingbox` signature**:
   - In `hmbatch`, `*writefile "existing.hm" 1` prompts interactively and aborts with `FatalError`; delete target `.hm` first (never delete original user files).
   - `hm_getboundingbox` takes a **mark ID** (`hm_getboundingbox elems 1 0 0 0`), not an entity ID list.

7. **Classic GUI drag-and-drop & isolated desktops**:
   - Classic HyperMesh 2022 (`hwfepre.dat`) does **not** accept `.hm` drag-and-drop; use `File → Open → Model` (not `Session`) or Command Window: `*readfile "c:/path/model.hm"; *window 0 0 0 0 0`.
   - Processes launched by agent shells may run in an isolated desktop (`WinSta0\exebox-...`), invisible to the user's primary desktop.
