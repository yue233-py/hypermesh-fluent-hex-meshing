# Read-only HyperMesh 2022 hmbatch audit script for 3D fluid meshes.
# Env vars:
#   HM_MODEL_PATH (required): path to .hm model (forward slashes recommended)
#   HM_FLUID_COMP (optional): fluid component name (default: fluid_water)
#   HM_REPORT_LOG (optional): path to write report log

if {![info exists ::env(HM_MODEL_PATH)] || $::env(HM_MODEL_PATH) eq ""} {
    puts "ERROR: Set HM_MODEL_PATH environment variable."
    *quit 2
}
set model_path [string map {\\ /} $::env(HM_MODEL_PATH)]
set fluid_comp [expr {[info exists ::env(HM_FLUID_COMP)] && $::env(HM_FLUID_COMP) ne "" ? $::env(HM_FLUID_COMP) : "fluid_water"}]
set log_fh ""
if {[info exists ::env(HM_REPORT_LOG)] && $::env(HM_REPORT_LOG) ne ""} {
    set log_fh [open [string map {\\ /} $::env(HM_REPORT_LOG)] w]
}

proc outmsg {m} {
    global log_fh
    puts $m
    if {$log_fh ne ""} {
        puts $log_fh $m
        flush $log_fh
    }
}

outmsg "=== HYPERMESH 2022 NATIVE 3D MESH AUDIT ==="
outmsg "Model: $model_path"
*readfile "$model_path"

set comps [hm_entitylist comps name]
outmsg "Components: $comps"
foreach c $comps {
    *createmark elems 1 "by comp" $c
    outmsg [format "  comp %-18s: %d elems" $c [hm_marklength elems 1]]
}

outmsg "--- Element Config Breakdown (all) ---"
foreach cfg {hex8 tetra4 penta6 pyramid5 quad4 tria3} {
    *createmark elems 1 "by config" $cfg
    set cnt [hm_marklength elems 1]
    if {$cnt > 0 || $cfg in {hex8 tetra4 penta6 pyramid5}} {
        outmsg [format "  %-10s: %d" $cfg $cnt]
    }
}

if {[lsearch -exact $comps $fluid_comp] < 0} {
    outmsg "ERROR: Fluid component '$fluid_comp' not found."
    if {$log_fh ne ""} { close $log_fh }
    *quit 2
}

# Bounding box check
*createmark elems 1 "by comp" $fluid_comp
outmsg "FLUID BBOX ($fluid_comp): [hm_getboundingbox elems 1 0 0 0]"

# Free-edge watertightness check (uses temporary ^faces/^edges in memory only; never saves over user model)
*createmark elems 1 "by comp" $fluid_comp
*findfaces elems 1
*createmark elems 2 "by comp" "^faces"
set nfaces [hm_marklength elems 2]
outmsg "OUTER ^FACES COUNT: $nfaces"
*findedges1 elems 2 0 0 0 30
*createmark elems 2 "by comp" "^edges"
set nedges [hm_marklength elems 2]
outmsg "FREE EDGES ON ^FACES: $nedges"

# Native 3D element quality checks via hm_getelemcheckvalues (dim = 3)
outmsg "--- Native 3D Quality Metrics on $fluid_comp ---"
foreach metric {jacobian warpage skew aspect} {
    *createmark elems 1 "by comp" $fluid_comp
    set vals [hm_getelemcheckvalues 1 3 $metric]
    set vmin 1e30; set vmax -1e30; set sum 0.0; set cnt 0
    set b_j5 0; set b_j3 0; set b_j0 0
    set b_w15 0; set b_w30 0
    set b_s70 0; set b_s80 0
    foreach {eid v} $vals {
        incr cnt
        if {$v < $vmin} {set vmin $v}
        if {$v > $vmax} {set vmax $v}
        set sum [expr {$sum + $v}]
        if {$metric eq "jacobian"} {
            if {$v < 0.5} {incr b_j5}
            if {$v < 0.3} {incr b_j3}
            if {$v <= 0.0} {incr b_j0}
        } elseif {$metric eq "warpage"} {
            if {$v > 15.0} {incr b_w15}
            if {$v > 30.0} {incr b_w30}
        } elseif {$metric eq "skew"} {
            if {$v > 70.0} {incr b_s70}
            if {$v > 80.0} {incr b_s80}
        }
    }
    set avg [expr {$cnt > 0 ? $sum / $cnt : 0.0}]
    outmsg [format "  HM %-8s: min=%.6f max=%.6f avg=%.6f (n=%d)" $metric $vmin $vmax $avg $cnt]
    if {$metric eq "jacobian"} { outmsg "    jac<0.5: $b_j5, jac<0.3: $b_j3, jac<=0: $b_j0" }
    if {$metric eq "warpage"}  { outmsg "    warp>15: $b_w15, warp>30: $b_w30" }
    if {$metric eq "skew"}     { outmsg "    skew>70: $b_s70, skew>80: $b_s80" }
}

if {$nedges != 0} {
    outmsg "FAIL: Found $nedges free edges on outer boundary!"
    if {$log_fh ne ""} { close $log_fh }
    *quit 1
}

outmsg "PASS: Read-only HyperMesh 2022 audit complete."
if {$log_fh ne ""} { close $log_fh }
*quit 1
