# FOAM-Plus

FOAM-Plus is a fork of [CfdOF](https://github.com/jaheyns/CfdOF), a FreeCAD
workbench for setting up and running OpenFOAM simulations. The default branch
is `experimental`.

## Choosing a solver

In **FOAM-Plus preferences**, enter your OpenCFD directory, your Foundation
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

In **Initialise Fields → Volume Fractions**, choose **Initial distribution**
and enter the overall suspension fraction. A mean of 0.20 with a bed solids
fraction of 0.60 fills one third of the volume. Automatic uses the configured
maximum, or 0.60 when the maximum is 1 to leave room for carrier fluid.

For MPPIC choose **Fluid volume → Initial distribution** in the particle panel.
Number density applies to the whole mesh. FOAM-Plus rounds to whole parcels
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
