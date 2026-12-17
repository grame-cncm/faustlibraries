#!/usr/bin/env python3
"""Measure the circuits of dkmodels.lib against independent references.

The doc blocks of dkmodels.lib state how accurate its circuits are, from 44.1
to 192 kHz: in double precision, below 1e-12 V for the diode clippers and at
the tolerance of the reference for the others; in single precision, at the
level of the rounding of the voltages of the circuit, amplified by its gain;
and the diode clippers built with wdmodels.lib give the same output.
`make check` cannot see it: its references are made by the code they test.
Here the references are computed in double precision by programs that share
nothing with the library's solver:

- the RC clippers (`dk.diodeClipper`, `dk.diodeClipperSingle`, and the RC
  clipper with `dk.diodeAntiparallel(Is, Vt, 2, 1)` through `dk.modelv`, and
  through `dk.model` with a diode pair): a bisection of the nodal equation
  `g v + f(v) = gr u + h` at each sample, the history current of the
  capacitor `h` updated by the trapezoidal rule, `h' = 2 gc v - h`;
- `dk.diodeClipper2`: the voltage of the first node eliminated, Brent's
  method on the scalar equation of the second one (scipy.optimize.brentq);
- the same clippers solved by a table (`dk.tab1`, `dk.tab1 single`,
  `dk.tab1 clipper2`: `dk.modelvt` and `dk.tab1` on -1000 to 1000 V with 4096
  points) and by a table of 1024 points and one Newton iteration
  (`dk.refine`), against the same references;
- two RC clippers in cascade with a diode pair at each node, two coupled
  ports, by six Newton iterations (`dk.modelv coupled`), by `dk.tab2` on -64
  to 64 V with 256 points per side (`dk.tab2`), and by that table and two
  Newton iterations (`dk.refine tab2`): the two nodal equations solved by
  MINPACK's hybrid method (scipy.optimize.root), bisections when its residual
  is not at the rounding;
- `dk.tubeScreamerClip`, `dk.triodeStage`, `dk.fuzzFace` and `dk.wahPedal`,
  with the parameters of their `_ui` variants: ACME.jl, which builds the same schematic
  from its components and discretizes it by the same method
  (scripts/dk_acme_reference.jl), its solver's residual below 1e-16 A (1e-14 A
  for the Fuzz Face: ACME warns that it does not reach 1e-16 on the
  transistors). Skipped, and said so, when julia or its ACME package is
  missing;
- the circuits whose operating point moves, a resistor jumping in the middle of
  the run (`dk.triodeStage moved`, its cathode resistor from 1.5 kOhm to 750
  Ohm; `dk.fuzzFace moved`, its fuzz from 0.3 to 0.9; `dk.modelop moved`,
  `dk.modelvop moved` and `dk.circuit moved`, a diode fed through a capacitor
  and biased at 1.5 V by 10 kOhm, then 300 kOhm): Kirchhoff's current law at
  every node, written here from the schematic, the trapezoidal rule on the
  capacitors, whose history goes through the jump, and Newton's method with its
  steps halved (ref_moved). A state that jumped with the operating point would
  be 24 V off on the triode stage, 0.46 V on the Fuzz Face and 0.09 V on the
  diode.

Each circuit is rendered by faustprobe in double and in single precision at
the six rates of `make check-precision`, with six inputs of 0.1 s: sines of
0.2, 2, 10 and 50 V at 1 kHz, a square of 10 V at 1 kHz and a uniform noise of
10 V, times 0.1 for the Tube Screamer, the triode and the biased diode, 0.01
for the Fuzz Face (it saturates from 0.01 V, and a noise of 1 V at 192 kHz drives about an
ampere through its input capacitor, where ACME's absolute tolerance is out of
reach) and 0.02 for the wah pedal (up to 1 V, the levels of a guitar, where
its count of iterations was measured). The inputs are rounded to single
precision first, so that both builds and the reference see the same input. The error of a render is the largest
difference with the reference. Keys:

- `double`: an error above DOUBLE_TOL (1e-12 V) in double precision, or
  above the tolerance of the case in TOLS for the circuits measured against
  ACME, whose own error is of the order of 1e-11 V (1e-9 V for the Fuzz Face,
  at 1e-14 A);
- `single`: an error above SINGLE_TOL (4e-6) in single precision, divided by
  the larger of 1 V and the peak of the reference: in volts for an output
  below 1 V, relative above (the output of the single diode reaches 43 V,
  where floats are 3.8e-6 V apart). The largest errors measured in December
  2026 are 2.7e-6 V for `dk.diodeClipper2` at 176.4 kHz, whose first node
  reaches 31 V under the 50 V sine (floats 1.9e-6 V apart), and 2.0e-6 of
  the peak for `dk.diodeClipperSingle`; the other circuits stay below 9e-7.
  Not checked for `dk.model`, whose form of the state equation loses digits
  in single precision: the doc of `dk.modelv` gives the ratio, printed here.
  The circuits measured against ACME have their own tolerance (TOLS): 2e-5
  for the Tube Screamer, whose gain of 118 amplifies the rounding of its
  input (8.7e-6 measured); 1e-4 for the triode stage, whose plate sits near
  150 V, where floats are 1.5e-5 V apart (5.8e-5 V measured on its smallest
  output, 2.5e-6 of the peak at 135 V); 5e-4 for the Fuzz Face, whose gain
  makes it sensitive to the rounding of its states (2.5e-4 V measured on an
  output of 0.4 V; in double precision, a perturbation of the states of the
  size of a float rounding moves its output by as much); 2e-5 for the wah
  pedal, whose resonance has a gain of 21 dB (9.3e-6 V measured on an output of
  1.25 V). The tables have the tolerance of their interpolation: 1e-7 V in
  double precision for `dk.tab1` (6.5e-8 V measured), 1e-5 in single precision
  for its single diode (7.2e-6 of the peak, the rounding of asinh(v/0.2) at
  43 V); 1e-3 V for `dk.tab2` (4.6e-4 V measured: the knee of a port moves
  with the current of the other one, across the axes of the grid). One Newton
  iteration after `dk.tab1` gives 2e-11 V (9.9e-12 measured), two after
  `dk.tab2` 5e-12 V (1.9e-12). Six iterations from the laws' start are not
  enough for the coupled ports at 44.1 and 48 kHz under 50 V: 5e-7 V
  (3.1e-7 measured). The circuits whose operating point moves keep the
  tolerances of the circuits at rest (1.2e-10 V measured on the triode stage, 8.9e-12 V
  on the Fuzz Face, 4.0e-13 V on the biased diode in double precision); in
  single precision, 1.5e-4 of the peak for the biased diode (7.1e-5 measured, the
  same with its resistor fixed at 300 kOhm, which makes a time constant of 30 ms).
  `dk.circuit`, the same circuits given to the nodal builder by their
  netlists (`dk.circuit` for the RC clipper, `dk.circuit clipper2`, `ts`,
  `triode`, `fuzz`, `wah`), has the tolerances of the hand-written circuits in
  double precision (5e-10 V for the triode, 2.8e-10 measured at 176.4 kHz),
  and its own in single precision, where it solves its matrices in floats:
  its output keeps a constant offset, the rounding of the elimination
  amplified by the ratio of the largest to the smallest conductance of the
  circuit, which grows with the rate (that of the 22 uF cathode capacitor at
  176.4 kHz is 1e7 times that of the 1 Mohm grid resistor). Measured in
  December 2026: 5.9e-5 V for the RC clipper, 3.9e-5 V for the second one,
  1.9e-4 of the peak for the Tube Screamer, 6.3e-2 of the smallest output of
  the triode (an offset of 80 mV at 176.4 kHz), 5.9e-3 V for the Fuzz Face
  and 5.1e-3 of the peak for the wah; tolerances 1e-4, 6e-5, 3e-4, 0.1,
  1e-2 and 1e-2. The models that scripts/dk_netlist.py generates from
  scripts/dk_netlists/ (`dk_netlist clipper`, `ts`, `fuzz`, `wah`), their
  matrices in closed form, keep the tolerances of the hand-written circuits in
  both precisions: 4.4e-7 V for the clipper, 1.7e-6 of the peak for the Tube
  Screamer (their ports have a capacitor across them: the voltage form,
  `dk.modelvop`), 2.7e-4 V for the Fuzz Face and 5.5e-6 of the peak for the
  wah (the current form, `dk.modelop`);
- `wdf`: the same circuit built with wdmodels.lib, rendered in double
  precision, differs from the DK output by more than WDF_TOL (1e-7, relative
  above 1 V, as above), sample for sample: since wdmodels.lib 2.0.4, a
  source in a leaf acts on the current sample. `wd.series` gives its
  parent the opposite of the sum of its children's voltages (Port
  Orientation, in wdmodels.lib), so the tree of `dk.diodeClipper2` negates
  its source;
- `spice`: a generated model differs from ngspice, run on the netlist it
  was generated from with the first signal, by more than SPICE_TOL (2e-3 of
  the peak of ngspice's output), or the tolerance of the case. ngspice
  integrates the circuit in continuous time (its time step at most a
  sixteenth of the sampling period, relative tolerance 1e-7), so the error is
  that of the trapezoidal rule at the sampling rate, which decreases with the
  rate: in December 2026, from 1.4e-3 at 44.1 kHz to 7.4e-5 at 192 kHz for
  the clipper, from 3.6e-3 to 2.5e-4 for the Fuzz Face and to 1.9e-4 for the
  wah, from 3.2e-2 to 2.6e-3 for the Tube Screamer, whose gain of 118 drives
  its diodes hard from the smallest input (tolerances 5e-3, and 5e-2 for the
  Tube Screamer). The larger signals are not compared: under a diode that
  conducts hard, the trapezoidal rule is only first-order (4 % at 48 kHz for
  the clipper under 10 V). Skipped, and said so, when ngspice is missing; the
  generated cases are skipped without sympy;
- `nonfinite`: a render is not finite.

tests/dk-claims-baseline.json accepts deviations by case and key, each with
its reason. Exit status: 0, 1 on a deviation the baseline does not accept,
2 when faustprobe is missing. Entries the run no longer needs are listed for
removal.

Usage:
  scripts/check_dk_claims.py [--faustprobe PATH] [--jobs N] [--only dk.diodeClipper ...]
                             [--json OUT] [--write-baseline]
  make check-dk-claims [DK_CLAIMS_ARGS="--only dk.diodeClipper2"]

It needs numpy, scipy and faustprobe, the offline probe of faust-rs
(crates/cranelift-ffi): --faustprobe, $FAUSTPROBE, or `faustprobe` in PATH;
sympy and ngspice for the generated models. About 2 min on ten cores, mostly
the Python references (the coupled clippers), ACME, the generation of the wah
(20 s) and ngspice. The script
only measures: it never edits a library.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
BASELINE = REPO / "tests" / "dk-claims-baseline.json"
NETLIST_DIR = REPO / "scripts" / "dk_netlists"
SRS = (44100, 48000, 88200, 96000, 176400, 192000)
SECONDS = 0.1
DOUBLE_TOL = 1e-12
SINGLE_TOL = 4e-6
WDF_TOL = 1e-7
SPICE_TOL = 2e-3
IS, VT = 1e-12, 0.026
SIGNALS = (("sine 0.2V", "sine", 0.2), ("sine 2V", "sine", 2.0), ("sine 10V", "sine", 10.0),
           ("sine 50V", "sine", 50.0), ("square 10V", "square", 10.0), ("noise 10V", "noise", 10.0))

IMPORTS = ('dk = library("dkmodels.lib");\nwd = library("wdmodels.lib");\nma = library("maths.lib");\n'
           'ba = library("basics.lib");\n')
# the libraries of the models written by dk_netlist.py, set by main
GENERATED = ""
CLIPPER_WD = """circuit(u) = wd.buildtree(d : p : (cap, vs))
with {{
    d(i) = {law};
    p(i) = wd.parallel(i);
    cap(i) = wd.capacitor_Vout(i, 10e-9);
    vs(i) = wd.resVoltage(i, 10000, u);
}};
"""
CLIPPER2_WD = """circuit(u) = wd.buildtree(d : p2 : (cap2, (s : (res2, (p1 : (cap1, vs))))))
with {
    d(i) = wd.u_diodePair(i, 1e-12, 0.026);
    p2(i) = wd.parallel(i);
    cap2(i) = wd.capacitor_Vout(i, 10e-9);
    s(i) = wd.series(i);
    res2(i) = wd.resistor(i, 10000);
    p1(i) = wd.parallel(i);
    cap1(i) = wd.capacitor(i, 22e-9);
    // wd.series inverts the polarity seen from its parent: the source is negated
    vs(i) = wd.resVoltage(i, 4700, 0 - u);
};
"""
# The RC clipper through dk.modelv or dk.model: u -R- v, C and the law from v to the ground.
CLIPPER_V = ("dk.modelv(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, 0 - 1/g, {law}, 6)"
             " with {{ gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; }}")
CLIPPER_I = ("dk.model(1, 1, 1, 1, 2*gc/g - 1, 2*gc*gr/g, 0 - 2*gc/g, 1/g, gr/g, 0 - 1/g, 1/g, gr/g, 0 - 1/g, {law}, 6)"
             " with {{ gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; }}")

# The diode clippers through dk.modelvt and dk.tab1: the solution read from a table.
TAB1 = "dk.tab1({k}, {law}, -1000, 1000, 4096)"
CLIPPER_T = ("dk.modelvt(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, " + TAB1.format(k="0 - 1/g", law="{law}") + ")"
             " with {{ gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; }}")
CLIPPER2_T = ("dk.modelvt(2, 1, 1, 1, (2*gc1/y00 - 1, 0, 0, -1), (2*gc1*g1/y00, 0), (2*gc1*g2/y00, 2*gc2), (0, 0), 0, 1,"
              " (z01, z11), z01*g1, " + TAB1.format(k="0 - z11", law="dk.diodePair(1e-12, 0.026)") + ")"
              " with { g1 = 1/4700; g2 = 1/10000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; y00 = g1 + g2 + gc1;"
              " y11 = g2 + gc2; det = y00*y11 - g2*g2; z01 = g2/det; z11 = y00/det; }")

# Two RC clippers in cascade, a diode pair at each node: two coupled ports, the output v2.
KC = "(0 - z00, 0 - z01, 0 - z01, 0 - z11)"
TAB2 = "dk.tab2(" + KC + ", dk.diodePair(1e-12, 0.026), -64, 64, -64, 64, 256)"
COUPLED = ("(dk.{f}(2, 1, 2, 2, (-1, 0, 0, -1), (0, 0), (2*gc1, 0, 0, 2*gc2), (0, 0, 0, 0), (0, 0), (1, 0, 0, 1),"
           " (z00, z01, z01, z11), (z00*g1, z01*g1), {solve}) : !, _)"
           " with {{ g1 = 1/4700; g2 = 1/10000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; y00 = g1 + g2 + gc1;"
           " y11 = g2 + gc2; det = y00*y11 - g2*g2; z00 = y11/det; z01 = g2/det; z11 = y00/det; }}")

# The circuits with an amplifier, transistors or a triode: ACME.jl simulates the same schematic
# (scripts/dk_acme_reference.jl). circuit, its parameters, the tolerance of ACME's solver.
PNP = "dk.pnp({}, 0.026, {}, 2)"
NPN = "dk.npn(20.3e-15, 0.026, 1430, 4)"
ACME = {
    "dk.tubeScreamerClip": ("ts", (551e3, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453), 1e-16),
    "dk.triodeStage": ("triode", (250, 100e3, 1.5e3, 22e-6), 1e-16),
    # 1e-16 A is below what ACME reaches on the transistors' currents: it warns that it does
    # not converge
    "dk.fuzzFace": ("fuzz", (1.0, 2e-7, 0.026, 70, 2, 2e-7, 0.026, 120, 2), 1e-14),
    "dk.wahPedal": ("wah", (0.5, 20.3e-15, 0.026, 1430, 4), 1e-14),
}
# The same circuits given to dk.circuit by their netlists (nodes as in dk_acme_reference.jl)
NET = {
    "clipper": "dk.circuit(2, (dk.vin(1, 0, 0), dk.R(1, 2, 10000), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0)),"
               " dk.diodePair(1e-12, 0.026), 6)",
    "clipper2": "dk.circuit(3, (dk.vin(1, 0, 0), dk.R(1, 2, 4700), dk.C(2, 0, 22e-9), dk.R(2, 3, 10000), dk.C(3, 0, 10e-9),"
                " dk.port(3, 0, 0), dk.probe(3, 0)), dk.diodePair(1e-12, 0.026), 6)",
    "ts": "dk.circuit(4, (dk.vin(1, 0, 0), dk.opamp(1, 2, 4), dk.R(2, 3, 4.7e3), dk.C(3, 0, 47e-9), dk.R(2, 4, 551e3),"
          " dk.C(2, 4, 51e-12), dk.port(4, 2, 0), dk.probe(4, 0)), dk.diodePair(2.52e-9, 0.0453), 6)",
    "triode": "dk.circuit(6, (dk.vin(1, 0, 0), dk.C(1, 2, 22e-9), dk.R(2, 0, 1e6), dk.port(2, 3, 0), dk.port(4, 3, 1),"
              " dk.R(3, 0, 1.5e3), dk.C(3, 0, 22e-6), dk.R(4, 5, 100e3), dk.vdc(5, 0, 250), dk.C(4, 6, 22e-9),"
              " dk.R(6, 0, 1e6), dk.probe(6, 0)), dk.triode12AX7, 6)",
    "fuzz": f"dk.circuit(9, (dk.vin(1, 0, 0), dk.C(1, 2, 2.2e-6), dk.port(2, 0, 0), dk.port(2, 3, 1), dk.R(3, 8, 33e3),"
            " dk.port(3, 4, 2), dk.port(3, 6, 3), dk.R(2, 4, 100e3), dk.R(4, 5, 1), dk.R(5, 0, 1001), dk.C(5, 0, 20e-6),"
            " dk.R(6, 7, 8.2e3), dk.R(7, 8, 470), dk.C(7, 9, 10e-9), dk.R(9, 0, 500e3), dk.vdc(8, 0, -9), dk.probe(9, 0)),"
            f" dk.laws(({PNP.format('2e-7', 70)}, {PNP.format('2e-7', 120)})), 20)",
    "wah": "dk.circuit(13, (dk.vin(1, 0, 0), dk.R(1, 2, 68e3), dk.C(2, 3, 10e-9), dk.port(3, 5, 0), dk.port(3, 4, 1),"
           " dk.R(3, 7, 1.5e3), dk.R(4, 13, 22e3), dk.R(4, 6, 470e3), dk.R(4, 10, 470e3), dk.C(4, 8, 220e-9), dk.R(5, 0, 390),"
           " dk.R(6, 7, 33e3), dk.R(6, 0, 82e3), dk.C(6, 0, 4.7e-6), dk.L(6, 7, 0.5), dk.C(7, 12, 10e-9),"
           " dk.R(8, 9, 1 + 0.5*1e5), dk.probe(8, 0), dk.R(9, 0, 1 + 0.5*1e5), dk.C(9, 10, 220e-9), dk.port(10, 12, 2),"
           f" dk.port(10, 11, 3), dk.R(11, 13, 1e3), dk.R(12, 0, 10e3), dk.vdc(13, 0, 8.15)), dk.laws(({NPN}, {NPN})), 24)",
}
for _c, _h in (("ts", "dk.tubeScreamerClip"), ("triode", "dk.triodeStage"), ("fuzz", "dk.fuzzFace"), ("wah", "dk.wahPedal")):
    ACME[f"dk.circuit {_c}"] = ACME[_h]
# The models that scripts/dk_netlist.py writes from the netlists of scripts/dk_netlists/: case ->
# the netlist, the arguments of the model, its Newton iterations, the circuit of the same reference.
NETLISTS = {
    "dk_netlist clipper": ("clipper", "", 6, "dk.diodeClipper"),
    "dk_netlist ts": ("tubescreamer", "(1)", 6, "dk.tubeScreamerClip"),
    "dk_netlist fuzz": ("fuzzface", "(1)", 20, "dk.fuzzFace"),
    "dk_netlist wah": ("crybaby", "(0.5)", 24, "dk.wahPedal"),
}
for _c, (_n, _a, _i, _h) in NETLISTS.items():
    if _h in ACME:
        ACME[_c] = ACME[_h]
# case -> the DK expression, the WDF program (None: no WDF counterpart), the reference
CASES = {
    "dk.diodeClipper": ("dk.diodeClipper(10000, 10e-9, 1e-12, 0.026)",
                        CLIPPER_WD.format(law="wd.u_diodePair(i, 1e-12, 0.026)"), ("clipper", "pair")),
    "dk.diodeClipperSingle": ("dk.diodeClipperSingle(10000, 10e-9, 1e-12, 0.026)",
                              CLIPPER_WD.format(law="wd.u_diodeSingle(i, 1e-12, 0.026)"), ("clipper", "single")),
    "dk.diodeClipper2": ("dk.diodeClipper2(4700, 10000, 22e-9, 10e-9, 1e-12, 0.026)", CLIPPER2_WD, ("clipper2", "pair")),
    "dk.diodeAntiparallel": (CLIPPER_V.format(law="dk.diodeAntiparallel(1e-12, 0.026, 2, 1)"),
                             CLIPPER_WD.format(law="wd.u_diodeAntiparallel(i, 1e-12, 0.026, 2, 1)"),
                             ("clipper", "anti21")),
    "dk.model": (CLIPPER_I.format(law="dk.diodePair(1e-12, 0.026)"), None, ("clipper", "pair")),
    "dk.tab1": (CLIPPER_T.format(law="dk.diodePair(1e-12, 0.026)"), None, ("clipper", "pair")),
    "dk.tab1 single": (CLIPPER_T.format(law="dk.diode(1e-12, 0.026)"), None, ("clipper", "single")),
    "dk.tab1 clipper2": (CLIPPER2_T, None, ("clipper2", "pair")),
    "dk.refine": (CLIPPER_T.format(law="dk.diodePair(1e-12, 0.026)").replace(
        TAB1.format(k="0 - 1/g", law="dk.diodePair(1e-12, 0.026)"),
        "dk.refine(1, 0 - 1/g, dk.diodePair(1e-12, 0.026), 1, dk.tab1(0 - 1/g, dk.diodePair(1e-12, 0.026), -1000, 1000, 1024))"),
        None, ("clipper", "pair")),
    "dk.modelv coupled": (COUPLED.format(solve=f"{KC}, dk.diodePair(1e-12, 0.026), 6", f="modelv"), None, ("coupled", "pair")),
    "dk.tab2": (COUPLED.format(solve=TAB2, f="modelvt"), None, ("coupled", "pair")),
    "dk.refine tab2": (COUPLED.format(solve=f"dk.refine(2, {KC}, dk.diodePair(1e-12, 0.026), 2, {TAB2})", f="modelvt"),
                       None, ("coupled", "pair")),
    "dk.tubeScreamerClip": ("dk.tubeScreamerClip(551e3, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453)", None, ("acme", None)),
    "dk.triodeStage": ("dk.triodeStage(dk.triode12AX7, 250, 100e3, 1.5e3, 22e-6)", None, ("acme", None)),
    "dk.fuzzFace": (f"dk.fuzzFace({PNP.format('2e-7', 70)}, {PNP.format('2e-7', 120)}, 1)", None, ("acme", None)),
    "dk.wahPedal": (f"dk.wahPedal({NPN}, {NPN}, 0.5)", None, ("acme", None)),
    "dk.circuit": (NET["clipper"], None, ("clipper", "pair")),
    "dk.circuit clipper2": (NET["clipper2"], None, ("clipper2", "pair")),
    "dk.circuit ts": (NET["ts"], None, ("acme", None)),
    "dk.circuit triode": (NET["triode"], None, ("acme", None)),
    "dk.circuit fuzz": (NET["fuzz"], None, ("acme", None)),
    "dk.circuit wah": (NET["wah"], None, ("acme", None)),
}
for _c, (_n, _a, _i, _h) in NETLISTS.items():
    CASES[_c] = (f"{_n}.circuit{_a}", None, CASES[_h][2])
# The circuits whose operating point a resistor moves in the middle of the run, against ref_moved:
# the state of the circuit goes through the jump, not its deviation from the operating point.
STEP = "select2(ba.time >= int({}*ma.SR), {{}}, {{}})".format(SECONDS / 2)
BIASED = (" with {{ gr = 1/{r}; gc = 2*100e-9*ma.SR; g = gr + gc; law = dk.diode(1e-12, 0.026);"
          " V0 = 1.5 : dk.newton(1, 0 - 1/gr, law, 40); X0 = 0 - gc*V0; }}").format(r=STEP.format("10e3", "300e3"))
CASES |= {
    "dk.triodeStage moved": (f"dk.triodeStage(dk.triode12AX7, 250, 100e3, {STEP.format('1.5e3', '750')}, 22e-6)",
                             None, ("moved", "triode")),
    "dk.fuzzFace moved": (f"dk.fuzzFace({PNP.format('2e-7', 70)}, {PNP.format('2e-7', 120)}, {STEP.format('0.3', '0.9')})",
                          None, ("moved", "fuzz")),
    "dk.modelop moved": ("(_, 1.5 : dk.modelop(1, 2, 1, 1, 2*gc/g - 2, (2*gc*gr/g, 0 - 2*gc*gr/g), 2*gc/g, 0 - 1/g, (gc/g, gr/g),"
                         " 0 - 1/g, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, law, 8, (0, 1.5), X0, V0))" + BIASED,
                         None, ("moved", "biased")),
    "dk.modelvop moved": ("(_, 1.5 : dk.modelvop(1, 2, 1, 1, -2, (2*gc, 0), 0 - 2*gc, 0, (0, 0), 1, 0 - 1/g, (gc/g, gr/g),"
                          " 0 - 1/g, law, 8, (0, 1.5), X0, V0))" + BIASED, None, ("moved", "biased")),
    "dk.circuit moved": (f"dk.circuit(3, (dk.vin(1, 0, 0), dk.C(1, 2, 100e-9), dk.R(2, 3, {STEP.format('10e3', '300e3')}),"
                         " dk.vdc(3, 0, 1.5), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diode(1e-12, 0.026), 8)",
                         None, ("moved", "biased")),
}
NO_SINGLE = {"dk.model"}
# The amplitude of the signals for a case (the diode clippers take SIGNALS as they are).
SCALE = {c: 0.1 for c in ACME}
# The Fuzz Face saturates from 0.01 V; a noise of 1 V at 192 kHz drives about an ampere through
# its input capacitor, where ACME's absolute tolerance is out of reach
SCALE["dk.fuzzFace"] = 0.01
# The wah: sines of 4 mV to 1 V, a guitar's levels, within the 5 V where its iterations were measured
SCALE["dk.wahPedal"] = 0.02
MOVED_SCALE = {"triode": 0.1, "fuzz": 0.01, "biased": 0.1}
SCALE |= {c: MOVED_SCALE[ref[1]] for c, (_, _, ref) in CASES.items() if ref[0] == "moved"}
for _c, _h in (("ts", "dk.tubeScreamerClip"), ("triode", "dk.triodeStage"), ("fuzz", "dk.fuzzFace"), ("wah", "dk.wahPedal")):
    SCALE[f"dk.circuit {_c}"] = SCALE[_h]
for _c, (_n, _a, _i, _h) in NETLISTS.items():
    if _h in SCALE:
        SCALE[_c] = SCALE[_h]
# Tolerances other than DOUBLE_TOL and SINGLE_TOL, with their reason in the docstring.
TOLS = {
    "dk.tubeScreamerClip": {"double": 5e-11, "single": 2e-5},
    "dk.triodeStage": {"double": 2e-10, "single": 1e-4},
    "dk.fuzzFace": {"double": 2e-9, "single": 5e-4},
    "dk.wahPedal": {"double": 1e-10, "single": 2e-5},
    "dk.tab1": {"double": 1e-7},
    "dk.tab1 single": {"double": 1e-7, "single": 1e-5},
    "dk.tab1 clipper2": {"double": 1e-7},
    "dk.refine": {"double": 2e-11},
    "dk.modelv coupled": {"double": 5e-7},
    "dk.tab2": {"double": 1e-3, "single": 1e-3},
    "dk.refine tab2": {"double": 5e-12},
}
# The generated models and the netlists of dk.circuit have the tolerances of their circuit in
# double precision. In single precision, the generated models keep them; dk.circuit, which solves
# its matrices in the precision of the program, has its own.
for _c, (_n, _a, _i, _h) in NETLISTS.items():
    if _h in TOLS:
        TOLS[_c] = dict(TOLS[_h])
for _c, _h in (("ts", "dk.tubeScreamerClip"), ("triode", "dk.triodeStage"), ("fuzz", "dk.fuzzFace"), ("wah", "dk.wahPedal")):
    TOLS[f"dk.circuit {_c}"] = dict(TOLS[_h])
TOLS["dk.circuit triode"]["double"] = 5e-10
for _c in ("dk.triodeStage", "dk.fuzzFace"):
    TOLS[f"{_c} moved"] = dict(TOLS[_c])
for _c in ("dk.modelop", "dk.modelvop", "dk.circuit"):
    TOLS[f"{_c} moved"] = {"single": 1.5e-4}
for _c, _t in (("dk.circuit", 1e-4), ("dk.circuit clipper2", 6e-5), ("dk.circuit ts", 3e-4), ("dk.circuit triode", 0.1),
               ("dk.circuit fuzz", 1e-2), ("dk.circuit wah", 1e-2)):
    TOLS.setdefault(_c, {})["single"] = _t
# ngspice: the error of the trapezoidal rule at the sampling rate, larger where a junction
# conducts hard
for _c, _t in (("dk_netlist ts", 5e-2), ("dk_netlist fuzz", 5e-3), ("dk_netlist wah", 5e-3)):
    TOLS[_c]["spice"] = _t


def law(name: str):
    def ex(x):
        return math.exp(max(-700.0, min(700.0, x)))
    if name == "pair":
        return lambda v: IS * (ex(v / VT) - ex(-v / VT))
    if name == "single":
        return lambda v: IS * (ex(v / VT) - 1.0)
    if name == "anti21":
        return lambda v: IS * (ex(v / (2 * VT)) - ex(-v / VT))
    raise ValueError(name)


def law_slope(name: str):
    def ex(x):
        return math.exp(max(-700.0, min(700.0, x)))
    if name == "pair":
        return lambda v: IS / VT * (ex(v / VT) + ex(-v / VT))
    raise ValueError(name)


def signals(sr: int, scale: float = 1.0) -> np.ndarray:
    """The inputs, frames x signals, times scale, rounded to single precision."""
    n = int(round(SECONDS * sr))
    t = np.arange(n) / sr
    rng = np.random.default_rng(1)
    cols = []
    for _, kind, amp in SIGNALS:
        if kind == "sine":
            cols.append(scale * amp * np.sin(2 * np.pi * 1000 * t))
        elif kind == "square":
            cols.append(scale * amp * np.sign(np.sin(2 * np.pi * 1000 * t + 1e-9)))
        else:
            cols.append(scale * amp * rng.uniform(-1, 1, n))
    return np.stack(cols, axis=1).astype(np.float32).astype(np.float64)


def ref_clipper(u: np.ndarray, sr: int, lawname: str, r=1e4, c=10e-9) -> np.ndarray:
    """u -R- v, C and the law from v to the ground: bisection at each sample."""
    f = law(lawname)
    gr, gc = 1 / r, 2 * c * sr
    g = gr + gc
    h, y = 0.0, np.zeros(len(u))
    for k, un in enumerate(u.tolist()):
        p = gr * un + h
        lo, hi = -60.0, 60.0
        for _ in range(200):
            m = 0.5 * (lo + hi)
            if m == lo or m == hi:
                break
            if g * m + f(m) - p > 0:
                hi = m
            else:
                lo = m
        v = 0.5 * (lo + hi)
        y[k] = v
        h = 2 * gc * v - h
    return y


def ref_clipper2(u: np.ndarray, sr: int, lawname: str, r1=4700.0, r2=1e4, c1=22e-9, c2=10e-9) -> np.ndarray:
    """u -R1- v1 -R2- v2, C1 at v1, C2 and the law at v2: v1 eliminated, Brent on v2."""
    from scipy.optimize import brentq
    f = law(lawname)
    g1, g2, gc1, gc2 = 1 / r1, 1 / r2, 2 * c1 * sr, 2 * c2 * sr
    y00 = g1 + g2 + gc1
    a = g2 + gc2 - g2 * g2 / y00
    h1 = h2 = 0.0
    y = np.zeros(len(u))
    for k, un in enumerate(u.tolist()):
        b = g1 * un + h1
        rhs = g2 * b / y00 + h2
        v2 = brentq(lambda v: a * v + f(v) - rhs, -60, 60, xtol=1e-16, rtol=1e-15, maxiter=500)
        v1 = (b + g2 * v2) / y00
        y[k] = v2
        h1, h2 = 2 * gc1 * v1 - h1, 2 * gc2 * v2 - h2
    return y


def ref_coupled(u: np.ndarray, sr: int, lawname: str, r1=4700.0, r2=1e4, c1=22e-9, c2=10e-9) -> np.ndarray:
    """u -R1- v1 -R2- v2, C1 and the law at v1, C2 and the law at v2: the two nodal equations
    solved by MINPACK's hybrid method (scipy.optimize.root), from the previous solution, then
    polished by nested bisections when its residual is not at the rounding; returns v2."""
    from scipy.optimize import brentq, root
    f = law(lawname)
    fp = law_slope(lawname)
    g1, g2, gc1, gc2 = 1 / r1, 1 / r2, 2 * c1 * sr, 2 * c2 * sr
    y00, y11 = g1 + g2 + gc1, g2 + gc2
    h1 = h2 = 0.0
    v = np.zeros(2)
    y = np.zeros(len(u))
    for k, un in enumerate(u.tolist()):
        b1, b2 = g1 * un + h1, h2

        def fun(x):
            r = [y00 * x[0] - g2 * x[1] + f(x[0]) - b1, y11 * x[1] - g2 * x[0] + f(x[1]) - b2]
            return r, [[y00 + fp(x[0]), -g2], [-g2, y11 + fp(x[1])]]
        s = root(fun, v, jac=True, method="hybr", options={"xtol": 1e-15})
        res = np.abs(fun(s.x)[0])
        if not s.success or res.max() > 1e-14 * max(1.0, abs(b1), abs(b2)):
            # v1 of v2 by bisection, then v2 by bisection on the second equation
            v1of = lambda x2: brentq(lambda x1: y00 * x1 + f(x1) - b1 - g2 * x2, -1e4, 1e4, xtol=1e-16, rtol=1e-15)
            x2 = brentq(lambda x2: y11 * x2 + f(x2) - b2 - g2 * v1of(x2), -1e4, 1e4, xtol=1e-16, rtol=1e-15)
            s.x = np.array([v1of(x2), x2])
        v = s.x
        y[k] = v[1]
        h1, h2 = 2 * gc1 * v[0] - h1, 2 * gc2 * v[1] - h2
    return y


def triode_currents(v):
    """The 12AX7 of dk.triode12AX7 (Dempwolf, Holters and Zölzer, 2011): grid and plate
    currents of (vgk, vpk), and their derivatives."""
    g, mu, gamma, c, gg, xi, cg, ig0 = 2.242e-3, 103.2, 1.26, 3.40, 6.177e-4, 1.314, 9.901, 8.025e-8
    def power(k, slope, e, x):
        s = np.logaddexp(0.0, slope * x) / slope
        return k * s**e, k * e * s**(e - 1) * math.exp(-np.logaddexp(0.0, -slope * x))
    ik, dk = power(g, c, gamma, v[1] / mu + v[0])
    ig, dg = power(gg, cg, xi, v[0])
    return np.array([ig + ig0, ik - ig - ig0]), np.array([[dg, 0.0], [dk - dg, dk / mu]])


def diode_currents(v):
    """The diode of dk.diode(1e-12, 0.026): its current and its derivative."""
    e = math.exp(min(700.0, v[0] / VT))
    return np.array([IS * (e - 1.0)]), np.array([[IS / VT * e]])


def pnp_currents(beta):
    """The Ebers-Moll PNP of PNP (2e-7 A, 26 mV, beta, 2): the currents from the base to the
    emitter and from the base to the collector of (vbe, vbc), and their derivatives."""
    i0, vt, br = 2e-7, 0.026, 2.0
    def currents(v):
        e1, e2 = np.exp(np.clip(-v / vt, -700, 700))
        a, b = 1 + 1 / beta, 1 + 1 / br
        i = -i0 * np.array([a * (e1 - 1) - (e2 - 1), b * (e2 - 1) - (e1 - 1)])
        return i, i0 / vt * np.array([[a * e1, -e2], [-e1, b * e2]])
    return currents


# The circuits whose operating point moves: the unknown nodes 0 .. n - 1, the known ones n (the
# input), n + 1 (the supply) and n + 2 (the ground); the resistors (a, b, ohms), the ones that
# move given by a function of the half of the run; the capacitors (a, b, farads); the devices
# (currents, the pairs of nodes of their ports); the supply and the node of the output.
MOVED = {
    # grid, cathode, plate, output
    "triode": (4, [(0, 6, 1e6), (1, 6, lambda k: (1.5e3, 750.0)[k]), (2, 5, 100e3), (3, 6, 1e6)],
               [(4, 0, 22e-9), (1, 6, 22e-6), (2, 3, 22e-9)], [(triode_currents, [(0, 1), (2, 1)])], 250.0, 3),
    # base of Q1, collector of Q1 and base of Q2, emitter of Q2, wiper, collector of Q2, 470 Ohm, output
    "fuzz": (7, [(1, 8, 33e3), (0, 2, 100e3), (2, 3, lambda k: 1 + 1e3 * (1 - (0.3, 0.9)[k])),
                 (3, 9, lambda k: 1 + 1e3 * (0.3, 0.9)[k]), (4, 5, 8.2e3), (5, 8, 470.0), (6, 9, 500e3)],
             [(7, 0, 2.2e-6), (3, 9, 20e-6), (5, 6, 10e-9)],
             [(pnp_currents(70.0), [(0, 9), (0, 1)]), (pnp_currents(120.0), [(1, 2), (1, 4)])], -9.0, 6),
    # a node fed through a capacitor, pulled to the supply, a diode to the ground
    "biased": (1, [(0, 2, lambda k: (10e3, 300e3)[k])], [(1, 0, 100e-9)], [(diode_currents, [(0, 3)])], 1.5, 0),
}


def ref_moved(u: np.ndarray, sr: int, name: str) -> np.ndarray:
    """A circuit of MOVED: Kirchhoff's current law at every node, the capacitors by the
    trapezoidal rule, their voltages and their currents carried through the jump of the
    resistors. It starts at rest, the capacitors open."""
    n, resistors, caps, devices, supply, out = MOVED[name]

    def row(a, b):
        e = np.zeros(n + 3)
        e[a], e[b] = 1.0, -1.0
        return e
    crow = np.array([row(a, b) for a, b, _ in caps])
    drow = [np.array([row(a, b) for a, b in ports]) for _, ports in devices]

    def conductances(half, gc):
        g = [1 / (r(half) if callable(r) else r) for _, _, r in resistors]
        m = np.array([row(a, b) for a, b, _ in resistors])
        return m.T @ np.diag(g) @ m + crow.T @ np.diag(gc) @ crow

    def solve(m, x, h):
        """The node voltages x, its n first entries sought, for the conductances m and the
        history currents h of the capacitors: Newton's method, a step halved until the next
        one, with the same slopes, is shorter (in volts, whatever the conductance of the
        node). It ends when none is: the voltages are at their rounding, and the step left
        must be below 0.1 nV."""
        def residual(x):
            f, j = m @ x - crow.T @ h, m.copy()
            for (law, _), d in zip(devices, drow):
                i, di = law(d @ x)
                f += d.T @ i
                j += d.T @ di @ d
            return f[:n], j[:n, :n]
        f, j = residual(x)
        for _ in range(2000):
            inv = np.linalg.inv(j)
            step = inv @ f
            size = np.abs(step).max()
            for half in range(50):
                new = x.copy()
                new[:n] -= step / 2**half
                fn, jn = residual(new)
                if np.abs(inv @ fn).max() < size:
                    break
                if size < 1e-10:
                    return x
            else:
                break
            x, f, j = new, fn, jn
        raise RuntimeError(f"{name} at {sr} Hz: no convergence, a step of {size:g} V left")
    gc = np.array([2 * c * sr for _, _, c in caps])
    x = np.zeros(n + 3)
    x[n + 1] = supply
    x = solve(conductances(0, 0 * gc), x, 0 * gc)
    h = gc * (crow @ x)
    y = np.zeros(len(u))
    m = [conductances(0, gc), conductances(1, gc)]
    for k, un in enumerate(u.tolist()):
        x[n] = un
        x = solve(m[k >= len(u) // 2], x, h)
        y[k] = x[out]
        h = 2 * gc * (crow @ x) - h
    return y


REFS = {"clipper": ref_clipper, "clipper2": ref_clipper2, "coupled": ref_coupled, "moved": ref_moved}


def reference(job):
    (kind, name), sr, col = job
    u = signals(sr, MOVED_SCALE.get(name, 1.0))[:, col]
    return job, REFS[kind](u, sr, name)


def acme_available() -> str | None:
    """Why ACME.jl cannot run, or None."""
    if not shutil.which("julia"):
        return "julia not found"
    r = subprocess.run(["julia", "--startup-file=no", "-e", "using ACME"], capture_output=True, text=True)
    return None if r.returncode == 0 else "the Julia package ACME is not installed (julia -e 'using Pkg; Pkg.add(\"ACME\")')"


def ref_acme(case: str, sr: int, tmp: Path) -> dict:
    """All the signals of a case at a rate, simulated by ACME.jl."""
    circuit, params, tol = ACME[case]
    u = signals(sr, SCALE[case])
    tag = f"{case.replace('.', '_')}-{sr}"
    inp, out = tmp / f"{tag}-acme-in.f64", tmp / f"{tag}-acme-out.f64"
    u.astype("<f8").tofile(inp)
    r = subprocess.run(["julia", "--startup-file=no", str(REPO / "scripts" / "dk_acme_reference.jl"), circuit, str(sr),
                        str(u.shape[1]), repr(tol), str(inp), str(out)] + [repr(float(x)) for x in params],
                       capture_output=True, text=True, timeout=1800)
    if r.returncode or "Failed to converge" in r.stderr:
        raise RuntimeError(f"ACME failed on {tag}:\n{r.stderr[-2000:]}")
    y = np.fromfile(out).reshape(-1, u.shape[1])
    return {(case, sr, k): y[:, k] for k in range(u.shape[1])}


def generate(case: str, tmp: Path) -> str:
    """The model of a case of NETLISTS, written by dk_netlist.py into tmp: its library line."""
    name, _, niter, _ = NETLISTS[case]
    out = tmp / f"{name}.dsp"
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "dk_netlist.py"), str(NETLIST_DIR / f"{name}.cir"),
                        "--niter", str(niter), "-o", str(out)], capture_output=True, text=True, timeout=1800)
    if r.returncode:
        raise RuntimeError(f"dk_netlist.py failed on {name}:\n{r.stderr}")
    return f'{name} = library("{out}");\n'


def ref_spice(case: str, sr: int, tmp: Path) -> np.ndarray:
    """The first signal of a case of NETLISTS through its netlist, simulated by ngspice."""
    name = NETLISTS[case][0]
    tag = f"{name}-{sr}"
    inp, out = tmp / f"{tag}-spice-in.f64", tmp / f"{tag}-spice-out.f64"
    signals(sr, SCALE.get(case, 1.0))[:, 0].astype("<f8").tofile(inp)
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "dk_netlist.py"), str(NETLIST_DIR / f"{name}.cir"),
                        "--ngspice", str(sr), str(inp), str(out)], capture_output=True, text=True, timeout=1800)
    if r.returncode:
        raise RuntimeError(f"ngspice failed on {tag}:\n{r.stderr[-2000:]}")
    return np.fromfile(out)


def write_wav(path: Path, data: np.ndarray, sr: int) -> None:
    """A WAV file of 64-bit floats, one channel per signal (faustprobe's `--in file:`)."""
    data = np.ascontiguousarray(data, dtype="<f8")
    n, ch = data.shape
    size = n * ch * 8
    path.write_bytes(b"RIFF" + struct.pack("<I", 36 + size) + b"WAVE"
                     + b"fmt " + struct.pack("<IHHIIHH", 16, 3, ch, sr, sr * ch * 8, ch * 8, 64)
                     + b"data" + struct.pack("<I", size) + data.tobytes())


def wav_name(sr: int, scale: float = 1.0) -> str:
    return f"in-{sr}.wav" if scale == 1.0 else f"in-{sr}-{scale:g}.wav"


def render(faustprobe: str, program: str, sr: int, precision: str, tmp: Path, tag: str, scale: float = 1.0) -> np.ndarray:
    dsp, out, wav = tmp / f"{tag}.dsp", tmp / f"{tag}.npy", tmp / wav_name(sr, scale)
    dsp.write_text(program)
    r = subprocess.run([faustprobe, f"--{precision}", "-I", str(REPO), "--sr", str(sr),
                        "-n", str(int(round(SECONDS * sr))), "--in", f"file:{wav}", "--quiet",
                        "--out", str(out), str(dsp)], capture_output=True, text=True, timeout=600, cwd=REPO)
    if r.returncode:
        raise RuntimeError(f"faustprobe failed on {tag}:\n{r.stderr}")
    return np.load(out)


def measure(case: str, sr: int, refs: dict, spice: dict, faustprobe: str, tmp: Path) -> dict:
    dk, wdf, _ = CASES[case]
    n = len(SIGNALS)
    tag = f"{case.replace('.', '_')}-{sr}"
    res = {"case": case, "sr": sr, "peak": [], "double": [], "single": [], "wdf": [], "spice": [], "nonfinite": []}
    prog = IMPORTS + GENERATED + f"process = par(k, {n}, {dk});\n"
    out = {p: render(faustprobe, prog, sr, p, tmp, f"{tag}-{p}", SCALE.get(case, 1.0)) for p in ("double", "single")}
    for k in range(n):
        yr = refs[(case, sr, k)]
        scale = max(1.0, float(np.abs(yr).max()))
        res["peak"].append(float(np.abs(yr).max()))
        for p in ("double", "single"):
            y = out[p][:, k]
            if not np.isfinite(y).all():
                res["nonfinite"].append(f"{p} {SIGNALS[k][0]}")
                res[p].append(math.inf)
            else:
                res[p].append(float(np.abs(y - yr).max()) / (scale if p == "single" else 1.0))
    if (case, sr) in spice:
        ys = spice[(case, sr)]
        res["spice"].append(float(np.abs(out["double"][:, 0] - ys).max()) / float(np.abs(ys).max()))
    if wdf:
        w = render(faustprobe, IMPORTS + wdf + f"process = par(k, {n}, circuit);\n", sr, "double", tmp, f"{tag}-wdf")
        for k in range(n):
            yd = out["double"][:, k]
            res["wdf"].append(float(np.abs(w[:, k] - yd).max()) / max(1.0, float(np.abs(yd).max())))
    return res


def deviations(r: dict) -> list[tuple[str, str]]:
    out = []
    worst = lambda key: max(range(len(r[key])), key=lambda k: r[key][k])
    if r["nonfinite"]:
        out.append(("nonfinite", f"{r['sr']} Hz: " + ", ".join(r["nonfinite"])))
    tols = {"double": DOUBLE_TOL, "single": SINGLE_TOL, "wdf": WDF_TOL, "spice": SPICE_TOL} | TOLS.get(r["case"], {})
    for key, tol in tols.items():
        if not r[key] or (key == "single" and r["case"] in NO_SINGLE):
            continue
        k = worst(key)
        if r[key][k] > tol:
            out.append((key, f"{r['sr']} Hz, {SIGNALS[k][0]}: error {r[key][k]:.2e} > {tol:g}"))
    return out


def find_faustprobe(given: str | None) -> str | None:
    for cand in (given, os.environ.get("FAUSTPROBE"), shutil.which("faustprobe")):
        if cand and Path(cand).expanduser().is_file():
            return str(Path(cand).expanduser())
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--faustprobe", help="faustprobe binary (default: $FAUSTPROBE, then PATH)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--json", type=Path, help="write every measurement to this file")
    ap.add_argument("--only", nargs="*", help="measure these cases only (dk.diodeClipper ...)")
    ap.add_argument("--baseline", type=Path, default=BASELINE)
    ap.add_argument("--write-baseline", action="store_true",
                    help="record the current deviations as accepted (all cases, maintainers only)")
    args = ap.parse_args()
    if args.write_baseline and args.only:
        ap.error("--write-baseline needs a run over all cases")
    args.faustprobe = find_faustprobe(args.faustprobe)
    if not args.faustprobe:
        print("check_dk_claims: faustprobe not found (--faustprobe, $FAUSTPROBE or PATH); "
              "build it in faust-rs: cargo build --release -p cranelift-ffi --bin faustprobe", file=sys.stderr)
        return 2
    accepted = json.loads(args.baseline.read_text()).get("accepted", {}) if args.baseline.is_file() else {}
    cases = list(CASES)
    if args.only:
        unknown = set(args.only) - set(cases)
        if unknown:
            ap.error(f"unknown case(s): {' '.join(sorted(unknown))}; known: {' '.join(cases)}")
        cases = [c for c in cases if c in args.only]

    skipped = []
    if any(c in NETLISTS for c in cases):
        try:
            import sympy  # noqa: F401
        except ImportError:
            skipped += [c for c in cases if c in NETLISTS]
            cases = [c for c in cases if c not in NETLISTS]
            print(f"[skipped] {' '.join(c for c in skipped)}: dk_netlist.py needs sympy")
    no_spice = None if shutil.which("ngspice") else "ngspice not found"
    if no_spice and any(c in NETLISTS for c in cases):
        print(f"[skipped] the spice key of {' '.join(c for c in cases if c in NETLISTS)}: {no_spice}")
    if any(c in ACME for c in cases):
        why = acme_available()
        if why:
            skipped += [c for c in cases if c in ACME]
            print(f"[skipped] {' '.join(c for c in cases if c in ACME)}: {why}")
            cases = [c for c in cases if c not in ACME]
            if args.write_baseline:
                print("check_dk_claims: --write-baseline needs ACME.jl for every case", file=sys.stderr)
                return 2
    # one reference per circuit, law, rate and signal, shared by the cases that use it
    jobs = sorted({(CASES[c][2], sr, k) for c in cases if c not in ACME for sr in SRS for k in range(len(SIGNALS))})
    with ProcessPoolExecutor(args.jobs) as pool:
        computed = dict(pool.map(reference, jobs, chunksize=1))
    refs = {(c, sr, k): computed[(CASES[c][2], sr, k)] for c in cases if c not in ACME
            for sr in SRS for k in range(len(SIGNALS))}
    with tempfile.TemporaryDirectory(prefix="dk-claims-") as tmpdir, ThreadPoolExecutor(args.jobs) as pool:
        tmp = Path(tmpdir)
        for sr in SRS:
            for scale in {1.0} | {SCALE[c] for c in cases if c in SCALE}:
                write_wav(tmp / wav_name(sr, scale), signals(sr, scale), sr)
        global GENERATED
        GENERATED = "".join(pool.map(lambda c: generate(c, tmp), [c for c in cases if c in NETLISTS]))
        # the circuits of the same reference simulated by ACME once
        acme = {c: ACME[c] for c in cases if c in ACME}
        runs = {}
        for c in acme:
            runs.setdefault((acme[c], SCALE[c]), c)
        for part in pool.map(lambda cs: ref_acme(cs[0], cs[1], tmp), [(c, sr) for c in runs.values() for sr in SRS]):
            refs.update(part)
        for c in acme:
            first = runs[(acme[c], SCALE[c])]
            refs.update({(c, sr, k): refs[(first, sr, k)] for sr in SRS for k in range(len(SIGNALS))})
        spice = {}
        if not no_spice:
            jobs = [(c, sr) for c in cases if c in NETLISTS for sr in SRS]
            spice = dict(zip(jobs, pool.map(lambda cs: ref_spice(cs[0], cs[1], tmp), jobs)))
        results = list(pool.map(lambda cs: measure(cs[0], cs[1], refs, spice, args.faustprobe, tmp),
                                [(c, sr) for c in cases for sr in SRS]))

    print("largest error over the signals, in V (single, wdf: relative above 1 V)")
    print(f"{'case':<22} {'rate':>6} {'peak':>7} {'double':>9} {'single':>9} {'wdf':>9} {'spice':>9}")
    for r in results:
        wdf = f"{max(r['wdf']):9.1e}" if r["wdf"] else " " * 9
        sp = f"{max(r['spice']):9.1e}" if r["spice"] else ""
        print(f"{r['case']:<22} {r['sr']:>6} {max(r['peak']):7.2f} {max(r['double']):9.1e} {max(r['single']):9.1e} {wdf} {sp}")
    byrate = {(r["case"], r["sr"]): max(r["single"]) for r in results}
    for r in results:
        if r["case"] == "dk.model" and ("dk.diodeClipper", r["sr"]) in byrate:
            print(f"dk.model / dk.diodeClipper in single precision at {r['sr']} Hz: "
                  f"{max(r['single']) / byrate[('dk.diodeClipper', r['sr'])]:.0f}x")

    failures, found = 0, {}
    for r in results:
        for key, msg in deviations(r):
            found.setdefault(r["case"], {}).setdefault(key, msg)
            reason = accepted.get(r["case"], {}).get(key)
            if reason:
                print(f"[accepted] {r['case']} {key}: {msg} -- {reason}")
            else:
                failures += 1
                print(f"[fail] {r['case']} {key}: {msg}")
    stale = [f"{c}: {k}" for c, keys in accepted.items() for k in keys if k not in found.get(c, {})]
    if args.only or skipped:  # a partial run cannot tell what is stale
        stale = [line for line in stale if line.split(":")[0] in cases]
    if args.json:
        args.json.write_text(json.dumps({"signals": [s[0] for s in SIGNALS], "results": results}, indent=1))
    if args.write_baseline:
        new = {c: {k: accepted.get(c, {}).get(k) or f"TODO: why is this accepted? ({msg})"
                   for k, msg in sorted(keys.items())} for c, keys in sorted(found.items())}
        args.baseline.write_text(json.dumps(
            {"comment": "Accepted deviations of the dkmodels.lib circuits from their documentation, see "
                        "scripts/check_dk_claims.py; each entry gives the reason.",
             "accepted": new}, indent=1) + "\n")
        print(f"[baseline] written to {os.path.relpath(args.baseline, REPO)}")
    elif stale:
        print(f"\nBaseline entries no longer needed (remove them from {os.path.relpath(args.baseline, REPO)}):")
        for line in sorted(stale):
            print("  " + line)
    print(f"\ncheck_dk_claims: {len(cases)} cases at {len(SRS)} rates, {len(SIGNALS)} signals each; "
          + ("OK." if not failures or args.write_baseline else f"FAILED ({failures} deviation(s) not in the baseline)."))
    return 1 if failures and not args.write_baseline else 0


if __name__ == "__main__":
    sys.exit(main())
