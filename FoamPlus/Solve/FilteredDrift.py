# SPDX-License-Identifier: LGPL-3.0-or-later
"""Build a case-local OpenCFD two-phase solver with selective outlet fluxes."""

import os
from pathlib import Path
import shutil
import subprocess
import sys


def replaceOnce(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise RuntimeError(f"Unsupported driftFluxFoam source layout at {anchor.strip()}")
    return text.replace(anchor, replacement)


FILTERS = """
    // Phase flux leaving a selective patch is either zero or the whole
    // mixture flux. Leave incoming faces under the inletOutlet condition.
    IOdictionary outletFilters
    (
        IOobject("outletFilters", runTime.constant(), mesh, IOobject::MUST_READ, IOobject::NO_WRITE)
    );
    scalarField allowedAlpha(mesh.boundary().size(), -1);
    for (const word& patchName : outletFilters.toc())
    {
        const label patchi = mesh.boundaryMesh().findPatchID(patchName);
        if (patchi < 0 || mesh.boundary()[patchi].coupled())
        {
            FatalErrorInFunction << "Missing or coupled outlet " << patchName << exit(FatalError);
        }
        allowedAlpha[patchi] = outletFilters.get<scalar>(patchName);
    }
    auto filterFlux = [&](surfaceScalarField& flux)
    {
        auto& boundary = flux.boundaryFieldRef();
        forAll(allowedAlpha, patchi)
        {
            if (allowedAlpha[patchi] < 0) continue;
            const auto& flow = phi.boundaryField()[patchi];
            forAll(flow, facei)
            {
                if (flow[facei] > 0)
                    boundary[patchi][facei] = flow[facei]*allowedAlpha[patchi];
            }
        }
    };
"""

PREDICTOR = """
        // Set the upwind matrix flux too, before solving the cell balance.
        forAll(allowedAlpha, patchi)
        {
            if (allowedAlpha[patchi] < 0) continue;
            const auto& flow = phi.boundaryField()[patchi];
            forAll(flow, facei)
            {
                if (flow[facei] > 0)
                {
                    alpha1Eqn.internalCoeffs()[patchi][facei] = 0;
                    alpha1Eqn.boundaryCoeffs()[patchi][facei] = -flow[facei]*allowedAlpha[patchi];
                }
            }
        }
"""

CHECK = """
    // inletOutlet gives zero normal diffusive gradient during outflow.
    // Fail explicitly if a requested flow cannot be supplied by the allowed phase.
    if (min(alpha1.primitiveField()) < -1e-6 || max(alpha1.primitiveField()) > 1 + 1e-6)
    {
        FatalErrorInFunction << "Unphysical concentration with selective outlet. "
            << "Check phase supply, outlet rate and time step." << exit(FatalError);
    }
    forAll(allowedAlpha, patchi)
    {
        if (allowedAlpha[patchi] < 0) continue;
        const auto& flow = phi.boundaryField()[patchi];
        const auto& flux = alphaPhi.boundaryField()[patchi];
        scalar total = 0, dispersed = 0;
        forAll(flow, facei)
        {
            if (flow[facei] > 0)
            {
                total += flow[facei];
                dispersed += flux[facei];
            }
        }
        reduce(total, sumOp<scalar>());
        reduce(dispersed, sumOp<scalar>());
        Info<< "Filtered outlet " << mesh.boundary()[patchi].name()
            << " dispersed = " << dispersed << " carrier = " << total - dispersed << " m3/s" << endl;
    }
"""


def main():
    solver = sys.argv[1] if len(sys.argv) > 1 else "driftFluxFoam"
    if solver not in ("driftFluxFoam", "interFoam"):
        raise RuntimeError("Unsupported selective outlet solver")
    vof = solver == "interFoam"
    source = Path(os.environ["WM_PROJECT_DIR"]) / "applications/solvers/multiphase" / solver
    main_file = source / (solver + ".C")
    if not main_file.is_file() or not shutil.which("wmake"):
        raise RuntimeError(f"Selective outlets require OpenCFD {solver} sources and wmake.")
    build = Path(__file__).resolve().parent / "filteredDrift" / solver
    binary = build / "bin"
    binary.mkdir(parents=True, exist_ok=True)
    files = [main_file, source / "Make/files", source / "Make/options", *source.glob("*.H")]
    if vof:
        files.extend((source.parent / "VoF").glob("*.H"))
    else:
        files.extend([source / "compressibleTurbulenceModels.C",
                      *(source / "incompressibleTwoPhaseInteractingMixture").glob("*.[CH]"),
                      *(source / "mixtureViscosityModels/lnInclude").glob("*.H"),
                      *(source / "relativeVelocityModels/lnInclude").glob("*.H")])
    for path in files:
        dest = build / (path.name if path.parent.name == "VoF" else path.relative_to(source))
        text = path.read_text()
        if path.name == "files":
            text = replaceOnce(text, "$(FOAM_APPBIN)/" + solver, "$(FOAMPLUS_BIN)/" + solver)
        elif vof and path.name == "options":
            text = replaceOnce(text, "-I../VoF", "-I.")
        elif path == main_file:
            anchor = '    #include "createAlphaFluxes.H"' if vof else "    turbulence->validate();"
            text = replaceOnce(text, anchor, FILTERS + anchor)
        elif path.name == "alphaEqn.H":
            anchor = "        alpha1Eqn.solve();" if vof else "        solve(alpha1Eqn);"
            text = replaceOnce(text, anchor, PREDICTOR + anchor)
            anchor = "        if (MULESCorr)"
            flux = "alphaPhiUn" if vof else "talphaPhiUn.ref()"
            text = replaceOnce(text, anchor, f"        filterFlux({flux});\n" + anchor)
            if vof:
                text += CHECK.replace("alphaPhi.", "alphaPhi10.").replace("dispersed", "phase1").replace("carrier = ", "phase2 = ")
        elif not vof and path.name == "alphaEqnSubCycle.H":
            text = replaceOnce(text, "    rhoPhi =", CHECK + "    rhoPhi =")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.read_text() != text:
            dest.write_text(text)
    log = Path("log.buildFilteredDrift")
    print(f"Preparing selective outlet solver. See {log}", flush=True)
    with log.open("w") as stream:
        subprocess.run(["wmake"], cwd=build, env=dict(os.environ, FOAMPLUS_BIN=str(binary)),
                       stdout=stream, stderr=subprocess.STDOUT, check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, RuntimeError, subprocess.CalledProcessError) as err:
        raise SystemExit(f"Cannot build selective outlet solver: {err}. See log.buildFilteredDrift.")
