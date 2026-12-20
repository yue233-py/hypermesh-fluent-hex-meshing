# Genuine HyperMesh 2022 Desktop GUI native 3D quality contour screenshot script.
# Uses *tablecontour + hwi CaptureScreen (never 2D QI mode on 3D hexes).
#
# Env vars:
#   HM_MODEL_PATH (required): path to .hm model
#   HM_OUT_PNG    (required): output PNG path
#   HM_FLUID_COMP (optional): component name (default: fluid_water)
#   HM_METRIC     (optional): jacobian | warpage | skew | aspect | comp (default: jacobian)
#   HM_VIEW       (optional): top | left | right | front | iso1 (default: iso1)
#   HM_BOX        (optional): "xmin ymin zmin xmax ymax zmax" cutaway slice
#   HM_LOG_FILE   (optional): log file path

if {![info exists ::env(HM_MODEL_PATH)] || ![info exists ::env(HM_OUT_PNG)]} {
    puts "ERROR: HM_MODEL_PATH and HM_OUT_PNG environment variables are required."
    *quit 2
}

set model_path [string map {\\ /} $::env(HM_MODEL_PATH)]
set out_png    [string map {\\ /} $::env(HM_OUT_PNG)]
set fluid_comp [expr {[info exists ::env(HM_FLUID_COMP)] && $::env(HM_FLUID_COMP) ne "" ? $::env(HM_FLUID_COMP) : "fluid_water"}]
set metric     [expr {[info exists ::env(HM_METRIC)] && $::env(HM_METRIC) ne "" ? [string tolower $::env(HM_METRIC)] : "jacobian"}]
set view_name  [expr {[info exists ::env(HM_VIEW)] && $::env(HM_VIEW) ne "" ? $::env(HM_VIEW) : "iso1"}]
set box_spec   [expr {[info exists ::env(HM_BOX)] ? $::env(HM_BOX) : ""}]

set lf ""
if {[info exists ::env(HM_LOG_FILE)] && $::env(HM_LOG_FILE) ne ""} {
    set lf [open [string map {\\ /} $::env(HM_LOG_FILE)] w]
}
proc logmsg {m} {
    global lf
    puts $m
    if {$lf ne ""} { puts $lf $m; flush $lf }
}

logmsg "Loading $model_path..."
*readfile "$model_path"
after 1800
update

# Hide CAD geometry if present, show shaded elements with mesh lines
catch {*createmark comps 1 "geometry_cad"; *hideentitybymark 1 1 0}
catch {*displaycollectorwithfilter components "off" "geometry_cad" 1 0}
catch {*displaycollectorwithfilter components "off" "geometry_cad" 0 1}
catch {*setdisplayattributes 4 1}
catch {*elementdisplaymode 2}
catch {*setoption topology_display=0}
catch {*setoption shaded_transparency=0}

# Select target elements
catch {*unmaskall2}
catch {*createmark elems 1 "all"; *unmaskentitymark elems 1 0}

if {$box_spec ne ""} {
    set b [split [string trim $box_spec]]
    if {[llength $b] != 6} {
        logmsg "ERROR: HM_BOX must have 6 numbers: xmin ymin zmin xmax ymax zmax"
        if {$lf ne ""} { close $lf }
        *quit 2
    }
    eval *createmark elems 1 "by box" $b 0 inside 0 0 0
    *createmark elems 2 "by comp" $fluid_comp
    *markintersection elems 1 elems 2
} else {
    *createmark elems 1 "by comp" $fluid_comp
}
set keep [hm_getmark elems 1]
logmsg "Selected [llength $keep] elements in '$fluid_comp' (box='$box_spec')"

*createmark elems 1 "all"
if {[hm_marklength elems 1] > 0} { *maskentitymark elems 1 0 }
if {[llength $keep] > 0} {
    eval *createmark elems 1 $keep
    *unmaskentitymark elems 1 0
}

# Apply native *tablecontour if metric != comp
if {$metric ne "comp" && [llength $keep] > 0} {
    eval *createmark elems 1 $keep
    set pairs [hm_getelemcheckvalues 1 3 $metric]
    set eids {}; set vals {}
    set mn 1e30; set mx -1e30; set sm 0.0; set cnt 0
    foreach {eid v} $pairs {
        lappend eids $eid
        lappend vals [format "%.4f" $v]
        if {$v < $mn} {set mn $v}
        if {$v > $mx} {set mx $v}
        set sm [expr {$sm + $v}]
        incr cnt
    }
    set avg [expr {$cnt > 0 ? $sm / $cnt : 0.0}]
    logmsg [format "CONTOUR %s: n=%d min=%.4f max=%.4f avg=%.4f" $metric $cnt $mn $mx $avg]

    set tbl "tbl_qcap"
    set label "${metric}_3D"
    if {[hm_entityinfo exist tables $tbl] == 1} {
        catch {*createmark tables 1 $tbl; *deletemark tables 1}
    }
    eval *createstringarray 2 elements float
    *tablecreate $tbl 1 1 1 2 0
    eval *createstringarray $cnt $eids
    *tableupdatecolumn $tbl 1 elements 1 ElemId 1 $cnt 1
    eval *createstringarray $cnt $vals
    *tableupdatecolumn $tbl 1 float 1 $label 1 $cnt 2
    *tablecontour $tbl ElemId $label $label
}

# Double flush to ensure OpenGL framebuffer matches current view
catch {*view $view_name}
*window 0 0 0 0 0
*plot
after 1400
update
catch {*view $view_name}
*window 0 0 0 0 0
*plot
after 800
update

hwi OpenStack
hwi GetSessionHandle sess
sess CaptureScreen PNG $out_png 100
hwi CloseStack
logmsg "CAPTURED $out_png ([file size $out_png] bytes)"

if {$lf ne ""} { close $lf }
*quit 1
