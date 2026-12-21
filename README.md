# FOAM+

FOAM+ is a fork of [CfdOF](https://github.com/jaheyns/CfdOF), a FreeCAD
workbench for setting up and running OpenFOAM simulations. The default branch
is `experimental`.

## Parallel defaults

New solvers, snappyHexMesh and cfMesh use one process per logical CPU
available to FreeCAD. On a single CPU, the solver runs in serial. Gmsh
uses automatic threading. Saved process and thread counts are preserved.

If a small cfMesh case fails with many processes, set **Number of processes**
to 1 and leave threads on **Automatic** to use all CPUs in a single process.

## Refining a snappyHexMesh mesh

Choose **snappyHexMesh**, create a **Mesh refinement**, and select **Surface refinement**
and the faces to refine. You can combine four settings on the same selection.

| Tab | How to use it |
| --- | --- |
| Gap | Select opposing faces and set **Extra levels** to refine narrow clearances. Zero turns it off. |
| Distance | Add bands in order of increasing distance from the faces. For example, use level 3 within 2 mm and level 1 out to 8 mm. Levels must stay constant or decrease outwards. Remove all bands to use **Refinement thickness** again. |
| Wake | Enable **Refine wake cylinder** and enter a global downstream direction, length, radius and level. The cylinder starts at the centre of the selected faces’ bounding box. Select the trailing face to start there, or create separate refinements for separate wakes. |
| Curvature | Set **Extra levels** to allow finer cells where nearby surface normals differ by more than the mesh’s **Curvature angle**. Zero leaves the existing surface and edge levels unchanged. |

Set **Curvature angle** in the main snappyHexMesh panel. The angle applies
to the whole mesh and defaults to 30°. Smaller angles capture more gradual
curves. Start with one extra level and check the cell count. In a test with
a spherical obstacle, an 8° threshold and two extra levels increased the mesh
from 3,239 cells to about 29,000. The result depends on the geometry, surface
tessellation and background cell size.

Distance and wake levels are relative to the background mesh. Level 1 halves
the cell width and level 2 quarters it. Gap levels are additional to the
surface refinement. The wake is a fixed region, so choose the direction from
the expected flow. Rewrite and rerun the mesh after changing these settings.

## Pausing and resuming a simulation

In **Solver Job Control**, select **Pause** and keep the panel open until it
reports the saved time. OpenFOAM finishes a step, writes the fields and exits.
**Stop** terminates immediately and may leave an incomplete write.

Use **Resume** to continue the existing case, even after reopening FreeCAD.
It uses the settings on disk, including the original end time and processor
count. Keep the case directory and all processor folders together. **Write
Case** replaces the case and deletes results. Older launch scripts cannot
resume safely, so back up existing results before writing a new case.

**Reset** asks for confirmation before removing saved times, processor
directories, logs and post-processing results. It keeps the initial fields
and mesh. Select **Run** to start again from zero.

## Checking wall y+

For single-phase or multi-region RANS, LES and DES simulations, enable
**Solver Job Control → Results → Write y+** before writing the case. OpenFOAM
calculates y+ from the flow solution at each output time. Only fluid regions
are included in multi-region cases.

Use **ParaView** for all y+ analysis and visualization. Select the OpenFOAM
reader, enable the `yPlus` cell array and select the wall patches under
**Mesh Regions**. Deselect `internalMesh`, click **Apply**, then show the
reader as a surface and color it by cell `yPlus` at the desired time.

## Choosing a solver

In **FOAM+ preferences**, enter your OpenCFD directory, your Foundation
directory, or both. **Physics Model → Solver** automatically uses the matching
installation for distribution-specific solvers. Shared solvers use your
selected default. Rewrite the mesh and case scripts after switching installations.

### Drift flux

Use `driftFluxFoam` (OpenCFD) for transient suspensions or
`incompressibleDriftFlux` (Foundation) for steady or transient suspensions.
Add two **Fluid Properties** objects in either order, then open **Drift flux**
and select **Suspension fluid** or **Carrier fluid**. The other dropdown fills
automatically. OpenCFD offers simple or general settling, slurry, plastic or
Bingham plastic viscosity, and MULES controls. Foundation offers
Michaels–Bolger settling and Green packing dispersion. The maximum solids
fraction triggers a warning, but local concentrations can still exceed it.

### Initial settling

In **Drift flux setup**, choose **Initial distribution**
and enter the overall suspension fraction. A mean of 0.20 with a bed solids
fraction of 0.60 fills one third of the volume. Automatic uses the configured
maximum, or 0.60 when the maximum is 1 to leave room for carrier fluid.

For MPPIC choose **Fluid volume → Initial distribution** in the particle panel.
Number density applies to the whole mesh. FOAM+ rounds to whole parcels
and fills cells from the selected side up to their packing capacity. Parcels
in the same cell start at its centre. Choose fewer particles per parcel if
the mesh cannot accommodate the requested number.

### Outlet filters

For OpenCFD `driftFluxFoam` and two-fluid `interFoam` on static meshes, enable **Filter outlet** on an explicit outlet and
check the fluids allowed to leave. Select only water to retain sand, or both
fluids for unrestricted flow. **Backflow volume fraction** applies when flow
reverses. Selective flow requires semi-implicit MULES with previous correction
reuse off. On POSIX, Allrun builds a local solver with Python 3, OpenCFD sources
and wmake. The filter imposes phase fluxes without modelling pressure losses or
clogging. Ensure enough of the selected fluid reaches the outlet.

For `MPPICFoam`, enable **Filter outlet** and uncheck **MPPIC particles** to
rebound parcels while the carrier fluid exits. This uses OpenCFD's built-in
patch interaction model and requires no compilation.

### MPPICFoam

Use `MPPICFoam` (OpenCFD) to track particle parcels in a transient, laminar,
single-phase flow on a static mesh. Double-click **MPPICFoam** in the analysis
tree to set particle properties and choose manual injection points or a
uniform or settled distribution. Click **Open ParaView** to view the particles.

### Reacting flow

Select **Reacting flow (reactingFoam)** for transient combustion with OpenCFD.
Choose **Fluid property** at each inlet and set a timed spark under
**Solver Job Control → Ignition**. Start with the built-in single-step
[methane–air example](Demos/MethaneIgnition) or import a chemistry package
or native case for other fuels.

### Conjugate heat transfer

Use steady or transient conjugate heat transfer (CHT) to model heat exchange
between fluids and solids. Give each region its own mesh and initial temperature,
then couple the interfaces. The [steady CHT demos](Demos/ConjugatedHeatTransferSteadyState)
include a [microchip cooling example](Demos/ConjugatedHeatTransferSteadyState/microchip_cooling_ncc).

## Mesh and flow settings

### Filling a two-phase tank

Select **Free surface** with two fluids, then open **Initialise Fields → Volume Fractions**.
Enter a volume in mL or a percentage of the meshed fluid volume. Filling proceeds
against gravity unless you choose a different axis.

### Rotor disk source

Use **Rotor disk source** to model a propeller on a stationary mesh without
meshing individual blades. Choose an impeller preset, then set the blade
profile, pitch and speed. The blue arc shows rotation and the green arrow
estimates the pumping direction.

### Time-dependent mean velocity force

Choose **Constant velocity** or **Sine wave** in **Mean velocity force**.
For transient incompressible OpenCFD cases, enter a formula using `t` in
seconds. For example, `5 + 3*sin(2*pi*t)` varies the target from 2 to 8 m/s at 1 Hz.

### Gmsh quality controls

Open **Gmsh settings** in the mesh panel to choose surface and volume
algorithms for tetrahedral or polyhedral meshes. Enable **Optimize tetrahedra
with Netgen** if your Gmsh build includes Netgen.

## Acknowledgements

### Funding

This development was made possible through initial funding from [Eskom Holdings SOC Ltd](http://www.eskom.co.za)
and the [Council for Scientific and Industrial Research](https://www.csir.co.za) (South Africa).

### Contributors

* Oliver Oxtoby (CSIR, 2016-2018; private 2019-) <oliveroxtoby@gmail.com>
* Johan Heyns (CSIR, 2016-2018) <jaheyns@gmail.com>
* Alfred Bogaers (CSIR, 2016-2018) <alfredbogaers@gmail.com>
* Jonathan Bergh (2022)
* Qingfeng Xia (2015)
* Thomas Schrader (2017-) <info@schraderundschrader.de>
* Michael Hindley (2016)
* Mark Mackenzie (2022-) [Forum: @markrmau]
* Muez Abdalla (2025-) [Github: @muezabdalla]
* Kavin Teenakul (2026-) <andythe_great@protonmail.com>
* Katy Akmal (2022) [Forum: @KAKM]
* Adrian Insaurralde (2022)
* Klaus Sembritzki (2017)

### Dedication

CfdOF is dedicated to the memory of Michael Hindley. It is thanks to his irrepressible enthusiasm for
FreeCAD and open source software that this workbench exists. Rest in peace.
