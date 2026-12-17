#  dkmodels.lib 

Nonlinear circuit models by the nodal DK method. Its official prefix is `dk`.

The DK method (*discrete K-method*) of Yeh, Abel and Smith turns the schematic of a
circuit into a nonlinear state-space model. The capacitors are discretized by the
trapezoidal rule, nodal analysis eliminates the linear unknowns, and only the
voltages across the nonlinear components are left to solve at each sample. In the
notation of Holters and Zölzer:

```
p[n] = G x[n-1] + H u[n]
v[n] = p[n] + K i[n],      i[n] = f(v[n])
x[n] = A x[n-1] + B u[n] + C i[n]
y[n] = D x[n-1] + E u[n] + F i[n]
```

`u` is the input, `y` the output, `x` the state of the capacitors, `v` and `i` the
voltages across and the currents through the `nv` nonlinear ports, which the law `f`
of the component relates. Newton's method solves the second line for `v`: it works on
the `nv` nonlinear voltages only, however many nodes the linear part has.

The DK Models library is organized into 6 sections:

* [Component Laws](#component-laws)
* [Solver](#solver)
* [State-Space Models](#state-space-models)
* [Tabulated Solution](#tabulated-solution)
* [Nodal Builder](#nodal-builder)
* [Circuits](#circuits)

#### Writing a model

`model` and `modelv` take the dimensions first, then the matrices, as lists of their
entries in row-major order (the order of `linearalgebra.lib`): the 2x2 matrix with
rows `(a, b)` and `(c, d)` is `(a, b, c, d)`, and a 1x1 matrix is its entry. An entry
may be a constant, a control or a signal: Faust computes it once at init, once per
block or at every sample (see *Accuracy and cost* below). A law is an environment that
gives the currents of its ports, their Jacobian, where Newton's method starts and how
it limits its steps: diodes (`diode`, `diodePair`, `diodeAntiparallel`), bipolar
transistors (`npn`, `pnp`), JFETs (`njf`, `pjf`), triodes (`triode`) and the rails of
an operational amplifier (`rails`); `laws` puts several side by side.
The number of Newton iterations is fixed at compile time: the cost of a sample is that
of the worst case, without a branch. When the parameters are fixed, the solution may
instead be read from a table computed at init, for one or two ports (`tab1`, `tab2`),
and refined by an iteration or two (`refine`): `modelvt` takes such a solver.

The state equation has two forms. `model` writes it from the currents `i`, as above.
When `K` is invertible, `i = K^-1 (v - p)`, and `modelv` writes it from the voltages:

```
x[n] = Av x[n-1] + Bv u[n] + Cv v[n]
Av = A - C K^-1 G,  Bv = B - C K^-1 H,  Cv = C K^-1
```

and the output alike. The two forms are equal in exact arithmetic, not in single
precision: at high drive, `B u` and `C i` are large and of opposite signs, and their
sum loses digits. For a capacitor across a nonlinear port, the voltage form is the
companion model `h[n] = 2 gC v[n] - h[n-1]`, without cancellation. Prefer `modelv`,
with the matrices derived by hand rather than computed in Faust: the circuits of this
library use it.

The matrices need not be derived by hand. `circuit` takes the netlist of the circuit,
its resistors, capacitors, inductors, sources, amplifiers and ports, and computes them
in Faust (see Nodal Builder), at the price of a compilation that grows quickly with the
number of nodes and of digits in single precision. `scripts/dk_netlist.py` reads a SPICE
netlist and writes them in closed form, rational functions of the sampling rate and of
the parameters solved by `sympy`, for `modelop` or `modelvop`: `model` or `modelv`
started at its operating point, with the increments of the state.

#### Accuracy and cost

The circuits of the last section were measured against references computed in
double precision by methods independent of the solver (a bisection, Brent's method),
with sines of 0.2 to 50 V, a square and a noise of 10 V, at 44.1 to 192 kHz
(`scripts/check_dk_claims.py`). With six iterations, the error stays below 4e-13 V in
double precision. In single precision, it is of the order of the rounding of the
largest voltage of the circuit: 5e-7 V for `diodeClipper`, 3e-6 V for `diodeClipper2`,
whose first node reaches 31 V, 2e-6 of the peak for `diodeClipperSingle`, whose output
reaches 43 V. The same circuits built with `wdmodels.lib`, from the same discretization
and the same Shockley laws, give the same output to 1.4e-8 V, sample for sample.

The circuits with an amplifier, transistors or a triode were measured against
`ACME.jl`, which builds the same schematic from its components and discretizes it by
the same method: below 1e-10 V in double precision for `tubeScreamerClip`,
`triodeStage` and `wahPedal`, 1e-9 V for `fuzzFace`, at the tolerance of ACME's solver.
In single precision, the error is the rounding of the circuit's voltages amplified by
its gain: 9e-6 of the peak for `tubeScreamerClip`, 6e-5 V to 2.5e-6 of the peak for
`triodeStage`, whose plate sits near 150 V, up to 2.5e-4 V on 0.4 V for `fuzzFace`,
which saturates from 0.01 V, and 9.3e-6 V on 1.25 V for `wahPedal`.

In single precision, with `-O3` with and without `-ffast-math`, on an Apple M5
(`scripts/check_cpu.py`), the circuits cost 55 to 95 ns per sample, 0.3 to 0.45% of a
core at 48 kHz. That is 1.3 to 1.4 times their `wdmodels.lib` counterparts with a diode
pair, and 2.9 to 3.1 times with a single diode: at the root of a WDF tree, the diode has
an explicit solution. DK is meant for what a WDF tree does not do, several coupled
nonlinear ports: two and three coupled pairs cost 120 and 140 to 175 ns per sample. The
linear part costs little: the second state of `diodeClipper2` adds 2 to 4 ns per
sample. A coefficient that depends on a slider is computed once per block, so a
potentiometer costs nothing per sample; a smoothed or modulated one is computed at
every sample, which adds up to 30% to the cost of the diode circuits. In a circuit
with a supply, a parameter that moves the operating point also recomputes it, a Newton
solution of the circuit at rest: smoothed, the fuzz of `fuzzFace` triples its cost, the
cathode resistor of `triodeStage` multiplies it by 7 to 8. Their `_ui` variants keep
these parameters at block rate. The pedal of `wahPedal` does not move its operating
point: smoothed or modulated, it adds a sixth to the cost of the wah, which, with four
ports and 24 iterations, is 1.0 to 1.4 us per sample at block rate, 5 to 6.5% of a core.
Neither method treats aliasing.

#### References

* D. T. Yeh, J. S. Abel and J. O. Smith, "Automated Physical Modeling of Nonlinear
  Audio Circuits for Real-Time Audio Effects - Part I: Theoretical Development",
  IEEE Trans. Audio, Speech, and Language Processing 18(4), 2010
* M. Holters and U. Zölzer, "A Generalized Method for the Derivation of Non-Linear
  State-Space Models from Circuit Schematics", EUSIPCO 2015
* M. Holters and U. Zölzer, "Physical Modelling of a Wah-wah Effect Pedal as a Case
  Study for Application of the Nodal DK Method to Circuits with Variable Parts",
  DAFx 2011
* K. Dempwolf, M. Holters and U. Zölzer, "A Triode Model for Guitar Amplifier
  Simulation with Individual Parameter Fitting", AES Convention 131, paper 8507, 2011
* J. J. Ebers and J. L. Moll, "Large-Signal Behavior of Junction Transistors",
  Proc. IRE 42(12), 1954
* L. W. Nagel, "SPICE2: A Computer Program to Simulate Semiconductor Circuits",
  University of California, Berkeley, 1975 (the limit `pnjlim`)
* [https://github.com/HSU-ANT/ACME.jl](https://github.com/HSU-ANT/ACME.jl)
* [https://github.com/grame-cncm/faustlibraries/blob/master/dkmodels.lib](https://github.com/grame-cncm/faustlibraries/blob/master/dkmodels.lib)

## Component Laws

The laws of the nonlinear components, for `newton`, `model` and `modelv`. A law is an
environment that describes `n` ports, the voltages `v` across them and the currents
`i` through them:

* `ports`: the number of ports `n`;
* `i`: the currents for the voltages, a block of `n` inputs and `n` outputs, in A;
* `jac`: its Jacobian, `n x n` outputs in row-major order, `d i(r) / d v(c)`, in S;
* `start(kd)`: where Newton's method starts, a block from `(p, v)`, the `n` voltages of
  the ports without their currents and the solution of the previous sample, to `n`
  voltages; `kd(j)` is the coefficient of the current of the port `j` in its own
  equation, the diagonal entry of `K`;
* `limit`: a block from `(v, w)`, an iterate and the next one that Newton's step
  proposes, to the next iterate: `w` itself, or a smaller step where an exponential
  would overflow;
* `dev`: from `(v0, d)`, `n` voltages and `n` deviations, to `i(v0 + d) - i(v0)`,
  computed without the rounding of `v0 + d` (by a difference for `triode`). A circuit
  whose ports sit at large voltages around its operating point (`wahPedal`, `modelop`,
  `circuit`) solves for the deviations with it.
* `coupled`: the law to use when its ports are coupled to other components, the one
  that `laws` takes: the law itself (`npn`, `pnp`, `njf`, `pjf`, `triode`, `rails`),
  or the diodes with the start and the limit of `npn` (see `laws`). A law written for
  `laws` defines it.

The laws of one port (`diode`, `diodePair`, `diodeAntiparallel`) also give `f(v)`, the
current, `df(v)`, the conductance, and `init(k, p)`, a start that makes Newton
monotonic for an isolated port whose equation is `v = p + k*f(v)` with `k < 0`. A law of
one port given to a model of `nv` ports is repeated on each of them; `laws` puts the
laws of different components side by side.

----

### `(dk.)diode`

A diode by Shockley's law, as a law for `newton`, `model` and `modelv`: the current
from anode to cathode is `f(v) = Is*(exp(v/Vt) - 1)`, for the voltage `v` from anode to
cathode.

When the diode conducts (`p > 0`), Newton starts at the smaller of two bounds above the
solution, `p` and `Vt*log(1 + p/(|k|*Is))`: the residual is increasing and convex, so
that the iterates decrease towards the solution without crossing it, and `exp(v/Vt)`
stays below `1 + p/(|k|*Is)` (no overflow in single precision, whatever the drive).
When it blocks (`p <= 0`), Newton starts at `p`, below the solution, and its first step
lands just above it.

#### Usage

```
diode(Is, Vt).f(v) : _
diode(Is, Vt).df(v) : _
diode(Is, Vt).init(k, p) : _
```

Where:

* `Is`: the saturation current, in A (about 1e-12 to 1e-15 for a silicon diode)
* `Vt`: the thermal voltage times the ideality factor, in V (about 0.026)
* `v`: the voltage across the diode, from anode to cathode, in V
* `k`: the coefficient of the port's own current in its equation, negative, in V/A
* `p`: the voltage of the port without its current, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
diode_test = dk.diode(1e-12, 0.026).f(v), dk.diode(1e-12, 0.026).df(v), dk.diode(1e-12, 0.026).init(k, p) with { v = 0.7*os.tosc(110); k = -1000; p = 10*os.tosc(110); };
```

----

### `(dk.)diodePair`

Two identical diodes in antiparallel, by Shockley's law, as a law for `newton`, `model`
and `modelv`: the current is `f(v) = Is*(exp(v/Vt) - exp(-v/Vt))`, odd in `v`.

Newton starts at the smaller of two bounds of the solution, `|p|` and
`Vt*log(1 + |p|/(|k|*Is))`, with the sign of `p`: the residual is convex on the side of
`p`, so that the iterates go towards the solution without crossing it, and the
exponentials stay below `1 + |p|/(|k|*Is)` (no overflow in single precision, whatever
the drive). The parameters are in the order of `wd.u_diodePair`.

#### Usage

```
diodePair(Is, Vt).f(v) : _
diodePair(Is, Vt).df(v) : _
diodePair(Is, Vt).init(k, p) : _
```

Where:

* `Is`: the saturation current of each diode, in A
* `Vt`: the thermal voltage times the ideality factor, in V (about 0.026)
* `v`: the voltage across the pair, in V
* `k`: the coefficient of the port's own current in its equation, negative, in V/A
* `p`: the voltage of the port without its current, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
diodePair_test = dk.diodePair(1e-12, 0.026).f(v), dk.diodePair(1e-12, 0.026).df(v), dk.diodePair(1e-12, 0.026).init(k, p) with { v = 0.7*os.tosc(110); k = -1000; p = 10*os.tosc(110); };
```

----

### `(dk.)diodeAntiparallel`

Two strings of identical diodes in antiparallel, `M` diodes in series conducting for
`v > 0` and `N` for `v < 0`, by Shockley's law, as a law for `newton`, `model` and
`modelv`: the current is `f(v) = Is*(exp(v/(M*Vt)) - exp(-v/(N*Vt)))`. With `M != N`,
the clipping is asymmetric; with `M = N = 1` it is `diodePair`.

Newton starts at the smaller of two bounds of the solution, `|p|` and
`L*Vt*log(1 + |p|/(|k|*Is))` with `L = M` for `p > 0` and `N` for `p < 0`, with the sign
of `p`; the exponentials stay below `1 + |p|/(|k|*Is)`. With `M != N`, the residual is
slightly concave near 0, where it is nearly linear: Newton may cross the solution there
once, then converges. The parameters are in the order of `wd.u_diodeAntiparallel`.

#### Usage

```
diodeAntiparallel(Is, Vt, M, N).f(v) : _
diodeAntiparallel(Is, Vt, M, N).df(v) : _
diodeAntiparallel(Is, Vt, M, N).init(k, p) : _
```

Where:

* `Is`: the saturation current of each diode, in A
* `Vt`: the thermal voltage times the ideality factor, in V (about 0.026)
* `M`: the number of diodes conducting for `v > 0`
* `N`: the number of diodes conducting for `v < 0`
* `v`: the voltage across the strings, in V
* `k`: the coefficient of the port's own current in its equation, negative, in V/A
* `p`: the voltage of the port without its current, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
diodeAntiparallel_test = dk.diodeAntiparallel(1e-12, 0.026, 2, 1).f(v), dk.diodeAntiparallel(1e-12, 0.026, 2, 1).df(v), dk.diodeAntiparallel(1e-12, 0.026, 2, 1).init(k, p) with { v = 1.05*os.tosc(110) + 0.35; k = -1000; p = 10*os.tosc(110); }; // v from -0.7 V (one diode) to 1.4 V (two diodes)
```

----

### `(dk.)npn`

An NPN bipolar transistor by the Ebers-Moll model, as a law of two ports for `newton`,
`model` and `modelv`: the ports are the base-emitter and the base-collector junctions,
with the voltages `vbe` and `vbc` and the currents `ib` from base to emitter and `ic`
from base to collector, inside the transistor:

```
ib = Is*((1 + 1/Bf)*(exp(vbe/Vt) - 1) - (exp(vbc/Vt) - 1))
ic = Is*((1 + 1/Br)*(exp(vbc/Vt) - 1) - (exp(vbe/Vt) - 1))
```

The emitter current is `ib`, the collector current `-ic` and the base current
`ib + ic`. This is the Ebers-Moll form of `ACME.jl`'s `bjt(:npn)` with
`ise = Is*(1 + 1/Bf)` and `isc = Is*(1 + 1/Br)`: `Bf` and `Br` are the forward and
reverse current gains. Newton starts each junction at the solution of the previous
sample, at most `vcrit = Vt*log(Vt/(sqrt(2)*Is))`, and `pnjlim` limits its steps above
`vcrit`, as in SPICE: the exponentials cannot overflow.

#### Usage

```
vbe, vbc : npn(Is, Vt, Bf, Br).i : _, _
vbe, vbc : npn(Is, Vt, Bf, Br).jac : si.bus(4)
```

Where:

* `Is`: the saturation current, in A (about 1e-14 to 1e-12 for silicon, 1e-7 to 1e-5
  for germanium)
* `Vt`: the thermal voltage times the emission coefficient, in V (about 0.026)
* `Bf`: the forward current gain (hFE, about 50 to 500)
* `Br`: the reverse current gain (about 1 to 10)
* `vbe`: the base-emitter voltage, in V
* `vbc`: the base-collector voltage, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
npn_test = vbe, vbc <: (dk.npn(1e-12, 0.026, 100, 2).i, dk.npn(1e-12, 0.026, 100, 2).jac) with { vbe = 0.3*os.tosc(110) + 0.4; vbc = 0.6*os.tosc(70) - 0.2; };
```

----

### `(dk.)pnp`

A PNP bipolar transistor by the Ebers-Moll model, as a law of two ports for `newton`,
`model` and `modelv`: `npn` with the voltages and the currents negated. The ports are
the base-emitter and the base-collector junctions, with the voltages `vbe` and `vbc`,
negative when they conduct, and the currents from base to emitter and from base to
collector, inside the transistor. This is `ACME.jl`'s `bjt(:pnp)` with
`ise = Is*(1 + 1/Bf)` and `isc = Is*(1 + 1/Br)`.

#### Usage

```
vbe, vbc : pnp(Is, Vt, Bf, Br).i : _, _
vbe, vbc : pnp(Is, Vt, Bf, Br).jac : si.bus(4)
```

Where:

* `Is`: the saturation current, in A (about 1e-14 to 1e-12 for silicon, 1e-7 to 1e-5
  for germanium)
* `Vt`: the thermal voltage times the emission coefficient, in V (about 0.026)
* `Bf`: the forward current gain (hFE, about 50 to 500)
* `Br`: the reverse current gain (about 1 to 10)
* `vbe`: the base-emitter voltage, in V
* `vbc`: the base-collector voltage, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
pnp_test = vbe, vbc <: (dk.pnp(2e-7, 0.026, 70, 2).i, dk.pnp(2e-7, 0.026, 70, 2).jac) with { vbe = 0.15*os.tosc(110) - 0.2; vbc = 0.6*os.tosc(70) + 0.2; };
```

----

### `(dk.)triode`

A triode by the model of Dempwolf, Holters and Zölzer, as a law of two ports for
`newton`, `model` and `modelv`: the ports are grid-cathode and plate-cathode, with the
voltages `vgk` and `vpk`, the grid current `ig` and the plate current `ip`:

```
ik = G*(log(1 + exp(C*(vpk/mu + vgk)))/C)^gamma
ig = Gg*(log(1 + exp(Cg*vgk))/Cg)^xi + Ig0
ip = ik - ig
```

`ik` is the cathode current. Unlike Koren's model, it is smooth and has a grid current,
which biases a stage driven into the grid. The softplus `log(1 + exp(a))` is computed
without overflow, so that Newton needs no limit: it starts at the solution of the
previous sample. `triode12AX7` gives the parameters of a 12AX7.

The model was fitted on a plate above the cathode. Below it, a real tube carries no
plate current, but `ik` depends on `vpk/mu + vgk` only: with a grid several volts above
the cathode, `ip` stays positive when `vpk` is negative, and a stage keeps pulling its
plate down. A circuit that drives the grid that far is outside the model (see
`triodeStage`).

#### Usage

```
vgk, vpk : triode(G, mu, gamma, C, Gg, xi, Cg, Ig0).i : _, _
vgk, vpk : triode(G, mu, gamma, C, Gg, xi, Cg, Ig0).jac : si.bus(4)
```

Where:

* `G`: the perveance, in A/V^gamma
* `mu`: the amplification factor
* `gamma`: the exponent of the plate current
* `C`: the smoothing of the plate current, in 1/V
* `Gg`: the grid perveance, in A/V^xi
* `xi`: the exponent of the grid current
* `Cg`: the smoothing of the grid current, in 1/V
* `Ig0`: the grid current at rest, in A
* `vgk`: the grid-cathode voltage, in V
* `vpk`: the plate-cathode voltage, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
triode_test = vgk, vpk <: (dk.triode(2.242e-3, 103.2, 1.26, 3.40, 6.177e-4, 1.314, 9.901, 8.025e-8).i, dk.triode(2.242e-3, 103.2, 1.26, 3.40, 6.177e-4, 1.314, 9.901, 8.025e-8).jac) with { vgk = 2*os.tosc(110) - 1.5; vpk = 100*os.tosc(70) + 150; };
```

----

### `(dk.)njf`

An N-channel JFET by the model of SPICE (Shichman and Hodges, `jfetload.c` with `B = 1`),
as a law of two ports for `newton`, `model`, `modelv` and `circuit`: the ports are the
gate-source and the gate-drain junctions, with the voltages `vgs` and `vgd`, and the
currents from the gate to the source and from the gate to the drain, inside the
transistor. With `vds = vgs - vgd >= 0` and `vgst = vgs - Vto`, the drain current is

```
id = 0                                       vgst <= 0 (cut off)
id = beta*(1 + lambda*vds)*vgst^2              0 < vgst <= vds (saturation)
id = beta*(1 + lambda*vds)*vds*(2*vgst - vds)  vgst > vds (linear)
```

and with `vds < 0` the source and the drain swap. The gate junctions are diodes,
`Is*(exp(v/Vt) - 1)`; the ports carry `igs + id` and `igd - id`. Newton starts at the
solution of the previous sample, each junction at most at `vcrit`, and `pnjlim` limits
the steps of the junctions, as in SPICE.

#### Usage

```
vgs, vgd : njf(Vto, beta, lambda, Is, Vt).i : _, _
vgs, vgd : njf(Vto, beta, lambda, Is, Vt).jac : si.bus(4)
```

Where:

* `Vto`: the threshold voltage, in V (negative: about -0.5 to -4)
* `beta`: the transconductance parameter, in A/V^2 (about 1e-4 to 1e-2)
* `lambda`: the channel-length modulation, in 1/V (0 for none)
* `Is`: the saturation current of the gate junctions, in A (about 1e-14)
* `Vt`: the thermal voltage times the emission coefficient of the gate junctions, in V
  (about 0.026)
* `vgs`, `vgd`: the gate-source and gate-drain voltages, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
njf_test = vgs, vgd <: (dk.njf(-1.0, 1.33e-3, 0.01, 1e-14, 0.026).i, dk.njf(-1.0, 1.33e-3, 0.01, 1e-14, 0.026).jac) with { vgs = 0.8*os.tosc(110) - 0.6; vgd = 0.9*os.tosc(70) - 0.5; };
njf_follower_test = 0.5*os.tosc(110) : dk.circuit(4, (dk.vin(1, 0, 0), dk.vdc(2, 0, 9), dk.C(1, 3, 22e-9), dk.R(3, 0, 1e6), dk.R(4, 0, 10e3), dk.C(4, 0, 1e-9), dk.port(3, 4, 0), dk.port(3, 2, 1), dk.probe(4, 0)), dk.njf(-1.5, 1.33e-3, 0, 1e-14, 0.025865), 8);
```

----

### `(dk.)pjf`

A P-channel JFET: `njf` with the voltages and the currents negated. The ports are the
gate-source and the gate-drain junctions, with the voltages `vgs` and `vgd`, positive
when the channel is pinched off, and the currents from the gate to the source and from
the gate to the drain, inside the transistor. `Vto` is given as for `njf` (negative), as
SPICE does.

#### Usage

```
vgs, vgd : pjf(Vto, beta, lambda, Is, Vt).i : _, _
vgs, vgd : pjf(Vto, beta, lambda, Is, Vt).jac : si.bus(4)
```

Where:

* `Vto`: the threshold voltage of `njf`, in V (negative)
* `beta`: the transconductance parameter, in A/V^2
* `lambda`: the channel-length modulation, in 1/V
* `Is`: the saturation current of the gate junctions, in A
* `Vt`: the thermal voltage times the emission coefficient of the gate junctions, in V
* `vgs`, `vgd`: the gate-source and gate-drain voltages, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
pjf_test = vgs, vgd <: (dk.pjf(-1.0, 1.33e-3, 0.01, 1e-14, 0.026).i, dk.pjf(-1.0, 1.33e-3, 0.01, 1e-14, 0.026).jac) with { vgs = 0.6 - 0.8*os.tosc(110); vgd = 0.5 - 0.9*os.tosc(70); };
```

----

### `(dk.)rails`

The limit of the output of an operational amplifier to its rails, as a law of one port
for `opampGBW`: the port is the pole node of the amplifier, of 1 ohm, and its current
`exp((v - hi)/w) - exp((lo - v)/w)`, in A, holds the voltage `v` of the node between
`lo` and `hi`, with a knee of width `w`. Between them the port carries no current.
Newton starts at the solution of the previous sample, at most `vcrit` beyond a rail,
and `pnjlim` limits the steps beyond the rails.

#### Usage

```
v : rails(lo, hi, w).i : _
v : rails(lo, hi, w).jac : _
```

Where:

* `lo`, `hi`: the lowest and the highest output voltage, in V
* `w`: the width of the knee, in V (about 0.01)
* `v`: the voltage of the pole node, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
rails_test = (vh <: dk.rails(1.5, 7.5, 0.01).i, dk.rails(1.5, 7.5, 0.01).jac), (vl <: dk.rails(1.5, 7.5, 0.01).i, dk.rails(1.5, 7.5, 0.01).jac) with { vh = 0.4*os.tosc(110) + 7.45; vl = 1.55 - 0.4*os.tosc(70); };
```

----

### `(dk.)pnjlim`

The limit of SPICE on a Newton step across a pn junction: from the iterate `vold`, the
step to `vnew` is kept below `vcrit` or when it is small (at most `2*Vt`); above, it is
compressed to `vold + Vt*log(1 + (vnew - vold)/Vt)`, the voltage where the exponential
reaches what its tangent at `vold` predicted. `vcrit = Vt*log(Vt/(sqrt(2)*Is))` is the
usual choice. `npn` and `pnp` limit their junctions with it.

#### Usage

```
pnjlim(Vt, vcrit, vold, vnew) : _
```

Where:

* `Vt`: the thermal voltage times the emission coefficient, in V
* `vcrit`: the voltage above which the steps are limited, in V
* `vold`: the current iterate, in V
* `vnew`: the next iterate proposed by Newton's step, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
pnjlim_test = dk.pnjlim(0.026, 0.6, vold, vnew) with { vold = 0.8*os.tosc(110) - 0.2; vnew = 5*os.tosc(70); };
```

----

### `(dk.)laws`

The laws of several components side by side, as one law for `newton`, `model` and
`modelv`: the ports of the first law come first, then those of the second, and so on.
The components are not coupled through the law, only through the circuit (`K`): the
Jacobian is block-diagonal, and each law starts and limits its own ports.

Each law is taken as its `coupled` (see Component Laws): the diodes (`diode`,
`diodePair`, `diodeAntiparallel`) start and limit their steps as the junctions of `npn`,
as SPICE does, and not by their `init`, which takes the voltage of the port without the
currents of the other ports. Coupled to a transistor that moves the port by volts,
Newton from `init` diverges: the test `laws_coupled_test`, a silicon common-emitter
stage driving a germanium clipper, reaches 8e81 V from its ninth sample with it. A
diode alone, or repeated on the ports of a model, keeps `init`, which converges faster
under a strong drive.

#### Usage

```
si.bus(n) : laws(ls).i : si.bus(n)
si.bus(n) : laws(ls).jac : si.bus(n*n)
```

Where:

* `ls`: the laws, in parentheses and in the order of the ports, such as
  `(diodePair(Is, Vt), npn(Is, Vt, Bf, Br))`
* `n`: the sum of their numbers of ports

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
si = library("signals.lib");
laws_test = (0.7*os.tosc(110) <: _, _, *(0.6)) : si.bus(n) <: (dk.laws(ls).i, dk.laws(ls).jac) with { ls = (dk.diodePair(1e-12, 0.026), dk.npn(1e-12, 0.026, 100, 2)); n = 3; };
laws_coupled_test = 0.2*os.tosc(110) : dk.circuit(7, (dk.vin(1, 0, 0), dk.vdc(2, 0, 9), dk.C(1, 3, 1e-6), dk.R(3, 4, 750e3), dk.R(2, 4, 91e3), dk.C(4, 5, 100e-9), dk.R(6, 0, 4.7e3), dk.R(5, 7, 34.8e3), dk.R(7, 0, 15.7e3), dk.port(3, 0, 0), dk.port(3, 4, 1), dk.port(0, 5, 2), dk.port(5, 6, 3), dk.probe(7, 0)), dk.laws((dk.npn(4.5e-15, 0.025865, 200, 3), dk.diode(1.23e-6, 0.0387975), dk.diode(1.23e-6, 0.0387975))), 8);
```

## Solver


----

### `(dk.)newton`

Solves `v = p + K i(v)` for the `nv` nonlinear voltages `v`, by `niter` iterations of
Newton's method unrolled with `seq`: each iteration solves
`(I - K J(v)) dv = v - p - K i(v)`, `J` being the Jacobian of the law, by Cramer's rule
up to three ports and by Gaussian elimination with partial pivoting above, then lets
the law limit the step from `v` to `v - dv`. The law chooses where Newton starts:
the laws of one port start at their `init` for the port's own equation,
`v = p + K(j,j) f(v)`, which makes the iterates monotonic for an isolated port, with no
overflow whatever the drive; for coupled ports, it is only a heuristic. The
transistors and the triode start at the solution of the previous sample, which
`newton` alone does not have: it gives them `p`; `model` and `modelv` give them their
solution.

The count is fixed at compile time, and nothing detects a lack of convergence: on the
diode circuits of this library, six iterations reach the rounding of double precision
and five that of single precision; a transistor that leaves saturation needs more (see
`fuzzFace`). A law of one port is repeated on each of the `nv` ports; `laws` puts
different laws side by side.

#### Usage

```
si.bus(nv) : newton(nv, K, law, niter) : si.bus(nv)
```

Where:

* `nv`: the number of nonlinear ports (constant numerical expression)
* `K`: the `nv x nv` matrix `K`, as the list of its entries in row-major order
* `law`: the law of the ports, such as `diodePair(Is, Vt)` or
  `laws((npn(Is, Vt, Bf, Br), diode(Is, Vt)))`
* `niter`: the number of iterations (constant numerical expression)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
newton_test = 10*os.tosc(110) : dk.newton(1, -1000, dk.diodePair(1e-12, 0.026), 6);
newton_2_test = 10*os.tosc(110) <: _, *(0.5) : dk.newton(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 6);
newton_3_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3) : dk.newton(3, (-1000, -300, -100, -300, -800, -200, -100, -200, -600), dk.diodePair(1e-12, 0.026), 6);
newton_2_step_test = 10*os.tosc(110) <: _, *(0.5) : dk.newton(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 1);
newton_3_step_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3) : dk.newton(3, (-1000, -300, -100, -300, -800, -200, -100, -200, -600), dk.diodePair(1e-12, 0.026), 1);
newton_4_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3), *(0.8) : dk.newton(4, (-1000, -300, -100, -50, -300, -800, -200, -60, -100, -200, -600, -70, -50, -60, -70, -900), dk.diodePair(1e-12, 0.026), 6);
newton_4_step_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3), *(0.8) : dk.newton(4, (-1000, -300, -100, -50, -300, -800, -200, -60, -100, -200, -600, -70, -50, -60, -70, -900), dk.diodePair(1e-12, 0.026), 1);
newton_npn_test = 2*os.tosc(110), 1.5*os.tosc(70) - 1 : dk.newton(2, (-1000, -100, -100, -1000), dk.npn(1e-12, 0.026, 100, 2), 12);
```

## State-Space Models


----

### `(dk.)fromList`

A matrix given as the list of its entries in row-major order, made indexable:
`fromList(ncols, L, i, j)` is the entry at row `i` and column `j` of the matrix
that has `ncols` columns, counted from 0, and `fromList(ncols, L)` is the matrix as a
function of `(i, j)`. `model`, `modelv` and `newton` take their matrices as lists and
read them this way: a list can be passed as an argument with both Faust compilers,
whereas the C++ compiler refuses a matrix defined by patterns (`M(0,0) = ...`).

#### Usage

```
fromList(ncols, L, i, j) : _
```

Where:

* `ncols`: the number of columns (constant numerical expression)
* `L`: the entries, row after row: `(a, b, c, d)` for the rows `(a, b)` and `(c, d)`
* `i`: the row, from 0 (constant numerical expression)
* `j`: the column, from 0 (constant numerical expression)

#### Test
```
dk = library("dkmodels.lib");
fromList_test = dk.fromList(3, (1, 2, 3, 4, 5, 6), 1, 2), par(i, 2, par(j, 3, dk.fromList(3, (1, 2, 3, 4, 5, 6), i, j)));
```

----

### `(dk.)model`

A nonlinear state-space model by the DK method, with the state and the output written
from the currents of the nonlinear ports:

```
p = G x + H u,  v = p + K i,  i = f(v)  (solved by newton)
x' = A x + B u + C i,  y = D x + E u + F i
```

where `x` is the state of the previous sample (zero at the start) and `x'` the new one.
Prefer `modelv` in single precision (see the description of the library). The matrices
are lists in row-major order (see `fromList`); their entries may be constants, controls
or signals. Newton gets the solution of the previous sample, where the laws of
transistors and triodes start (zero at the start).

#### Usage

```
si.bus(nu) : model(nx, nu, nv, ny, A, B, C, D, E, F, G, H, K, law, niter) : si.bus(ny)
```

Where:

* `nx`: the number of states (constant numerical expression)
* `nu`: the number of inputs (constant numerical expression)
* `nv`: the number of nonlinear ports (constant numerical expression)
* `ny`: the number of outputs (constant numerical expression)
* `A`: the `nx x nx` matrix from the state to the new state
* `B`: the `nx x nu` matrix from the input to the new state
* `C`: the `nx x nv` matrix from the nonlinear currents to the new state
* `D`: the `ny x nx` matrix from the state to the output
* `E`: the `ny x nu` matrix from the input to the output
* `F`: the `ny x nv` matrix from the nonlinear currents to the output
* `G`: the `nv x nx` matrix from the state to `p`
* `H`: the `nv x nu` matrix from the input to `p`
* `K`: the `nv x nv` matrix from the nonlinear currents to the nonlinear voltages
* `law`: the law of the nonlinear ports, such as `diodePair(Is, Vt)` or
  `laws((npn(Is, Vt, Bf, Br), npn(Is, Vt, Bf, Br)))`
* `niter`: the number of Newton iterations (constant numerical expression)

#### Example

The RC clipper of `diodeClipper`, `u` through `R` to the node `v`, where a capacitor
`C` and a diode pair go to the ground. With `gr = 1/R`, `gc = 2*C*SR` and
`g = gr + gc`, the state is the history current `h` of the capacitor:

```
clipper(r, c) = model(1, 1, 1, 1, 2*gc/g - 1, 2*gc*gr/g, -2*gc/g, 1/g, gr/g, -1/g,
    1/g, gr/g, -1/g, diodePair(1e-12, 0.026), 6)
with {
    gr = 1/r;
    gc = 2*c*ma.SR;
    g = gr + gc;
};
```

#### Test
```
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
model_test = 10*os.tosc(110) : dk.model(1, 1, 1, 1, 2*gc/g - 1, 2*gc*gr/g, 0 - 2*gc/g, 1/g, gr/g, 0 - 1/g, 1/g, gr/g, 0 - 1/g, dk.diodePair(1e-12, 0.026), 6) with { gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; };
model_coupled_test = 10*os.tosc(110) : dk.model(2, 1, 2, 2, (2*gc1*z00 - 1, 2*gc1*z01, 2*gc2*z01, 2*gc2*z11 - 1), (2*gc1*z00*g1, 2*gc2*z01*g1), (0 - 2*gc1*z00, 0 - 2*gc1*z01, 0 - 2*gc2*z01, 0 - 2*gc2*z11), (z00, z01, z01, z11), (z00*g1, z01*g1), (0 - z00, 0 - z01, 0 - z01, 0 - z11), (z00, z01, z01, z11), (z00*g1, z01*g1), (0 - z00, 0 - z01, 0 - z01, 0 - z11), dk.diodePair(1e-12, 0.026), 6) with { g1 = 1/4700; g2 = 1/10000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; y00 = g1 + g2 + gc1; y11 = g2 + gc2; det = y00*y11 - g2*g2; z00 = y11/det; z01 = g2/det; z11 = y00/det; };
```

----

### `(dk.)modelv`

A nonlinear state-space model by the DK method, with the state and the output written
from the voltages of the nonlinear ports:

```
p = G x + H u,  v = p + K f(v)  (solved by newton)
x' = A x + B u + C v,  y = D x + E u + F v
```

where `x` is the state of the previous sample (zero at the start) and `x'` the new one.
When `K` is invertible, the matrices of `model` give these ones: `A - C K^-1 G`,
`B - C K^-1 H`, `C K^-1`, and alike for `D`, `E`, `F`. Derive them by hand rather than
computing them in Faust, so that what cancels in exact arithmetic disappears: for a
capacitor across a nonlinear port, the new history current is `2*gc*v - h`, with
`A = -1` exactly. This form keeps single precision accurate at high drive, where the
form of `model` loses 10 to 120 times more (see the description of the library). It
also saves the last evaluation of the law. The matrices are lists in row-major order
(see `fromList`); their entries may be constants, controls or signals. Newton gets the
solution of the previous sample, where the laws of transistors and triodes start (zero
at the start).

#### Usage

```
si.bus(nu) : modelv(nx, nu, nv, ny, A, B, C, D, E, F, G, H, K, law, niter) : si.bus(ny)
```

Where:

* `nx`: the number of states (constant numerical expression)
* `nu`: the number of inputs (constant numerical expression)
* `nv`: the number of nonlinear ports (constant numerical expression)
* `ny`: the number of outputs (constant numerical expression)
* `A`: the `nx x nx` matrix from the state to the new state
* `B`: the `nx x nu` matrix from the input to the new state
* `C`: the `nx x nv` matrix from the nonlinear voltages to the new state
* `D`: the `ny x nx` matrix from the state to the output
* `E`: the `ny x nu` matrix from the input to the output
* `F`: the `ny x nv` matrix from the nonlinear voltages to the output
* `G`: the `nv x nx` matrix from the state to `p`
* `H`: the `nv x nu` matrix from the input to `p`
* `K`: the `nv x nv` matrix from the nonlinear currents to the nonlinear voltages
* `law`: the law of the nonlinear ports, such as `diodePair(Is, Vt)` or
  `laws((npn(Is, Vt, Bf, Br), npn(Is, Vt, Bf, Br)))`
* `niter`: the number of Newton iterations (constant numerical expression)

#### Example

Three RC stages with a diode pair at each node, coupled by resistors: `u` through `R1`
to `v1`, `R2` to `v2`, `R3` to `v3`, a capacitor `Ck` and a diode pair from each `vk` to
the ground. The states are the history currents `hk` of the capacitors, the output is
`v3`. With `Y` the nodal matrix of the resistors and of the conductances `2*Ck*SR`, and
`Z = Y^-1`: `p = Z (g1 u e1 + h)`, `K = -Z`, `hk' = 2*gck*vk - hk`. `modelv_3_test`
below writes `Z` by its cofactors.

#### Test
```
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
modelv_test = 10*os.tosc(110) : dk.modelv(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, 0 - 1/g, dk.diodePair(1e-12, 0.026), 6) with { gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; };
modelv_coupled_test = 10*os.tosc(110) : dk.modelv(2, 1, 2, 2, (-1, 0, 0, -1), (0, 0), (2*gc1, 0, 0, 2*gc2), (0, 0, 0, 0), (0, 0), (1, 0, 0, 1), (z00, z01, z01, z11), (z00*g1, z01*g1), (0 - z00, 0 - z01, 0 - z01, 0 - z11), dk.diodePair(1e-12, 0.026), 6) with { g1 = 1/4700; g2 = 1/10000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; y00 = g1 + g2 + gc1; y11 = g2 + gc2; det = y00*y11 - g2*g2; z00 = y11/det; z01 = g2/det; z11 = y00/det; };
modelv_3_test = 10*os.tosc(110) : dk.modelv(3, 1, 3, 1, (-1, 0, 0, 0, -1, 0, 0, 0, -1), (0, 0, 0), (2*gc1, 0, 0, 0, 2*gc2, 0, 0, 0, 2*gc3), (0, 0, 0), 0, (0, 0, 1), (z00, z01, z02, z01, z11, z12, z02, z12, z22), (z00*g1, z01*g1, z02*g1), (0 - z00, 0 - z01, 0 - z02, 0 - z01, 0 - z11, 0 - z12, 0 - z02, 0 - z12, 0 - z22), dk.diodePair(1e-12, 0.026), 6) with { g1 = 1/4700; g2 = 1/10000; g3 = 1/22000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; gc3 = 2*4.7e-9*ma.SR; a = g1 + g2 + gc1; b = g2 + g3 + gc2; c = g3 + gc3; det = a*(b*c - g3*g3) - g2*g2*c; z00 = (b*c - g3*g3)/det; z01 = g2*c/det; z02 = g2*g3/det; z11 = a*c/det; z12 = a*g3/det; z22 = (a*b - g2*g2)/det; };
```

----

### `(dk.)modelop`

The model of `model` started at an operating point, with the increments of the state:

```
p = G x + H u,  v = p + K i,  i = f(v)  (solved by newton)
x' = x + A x + B u + C i,  y = D x + E u + F i
```

`A` being the matrix `A - I` of `model`: when a time constant is long, the entries of
`A` are close to 1, and their difference with 1, which makes the state move, would keep
few digits in single precision. The state starts at `X0` and Newton at `V0`, the
solution for the inputs `U0`: a circuit with a supply starts at rest, without the
transient of its charging. A supply is an input of the model, at its value. A parameter
may move the operating point while the model runs: the state `x` does not jump with
`X0`, and the circuit goes to its new operating point by its own transient. Newton works
on the deviations from `V0`, with the law's `dev` (see Component Laws), so that a
junction keeps its digits when the voltages around it are large. This is the form of
`circuit`, and of the models that `scripts/dk_netlist.py` writes from a SPICE netlist
when a port has no capacitor across it (see `modelvop`).

#### Usage

```
si.bus(nu) : modelop(nx, nu, nv, ny, A, B, C, D, E, F, G, H, K, law, niter, U0, X0, V0) : si.bus(ny)
```

Where:

* `nx`: the number of states (constant numerical expression)
* `nu`: the number of inputs (constant numerical expression)
* `nv`: the number of nonlinear ports (constant numerical expression)
* `ny`: the number of outputs (constant numerical expression)
* `A`: the `nx x nx` matrix from the state to its increment, `A - I` for `model`
* `B`: the `nx x nu` matrix from the input to the increment of the state
* `C`: the `nx x nv` matrix from the nonlinear currents to the increment of the state
* `D`: the `ny x nx` matrix from the state to the output
* `E`: the `ny x nu` matrix from the input to the output
* `F`: the `ny x nv` matrix from the nonlinear currents to the output
* `G`: the `nv x nx` matrix from the state to `p`
* `H`: the `nv x nu` matrix from the input to `p`
* `K`: the `nv x nv` matrix from the nonlinear currents to the nonlinear voltages
* `law`: the law of the nonlinear ports, with a `dev` (all the laws of this library)
* `niter`: the number of Newton iterations (constant numerical expression)
* `U0`: the `nu` inputs at the operating point, in parentheses
* `X0`: the `nx` states at the operating point, in parentheses
* `V0`: the `nv` voltages of the ports at the operating point, the solution of
  `v = G X0 + H U0 + K i(v)`, in parentheses

#### Example

An input `u` through a capacitor `C` to the node `v`, which a resistor `R` pulls to a
supply `e`, a diode from `v` to the ground. The state is the history current `h` of the
capacitor. With `gr = 1/R`, `gc = 2*C*SR` and `g = gr + gc`, the operating point is
that of `v = e - i(v)/gr`, and `h = gc (u - v) = -gc v` there:

```
biased(r, c, e) = _, e : modelop(1, 2, 1, 1, 2*gc/g - 2, (2*gc*gr/g, -2*gc*gr/g), 2*gc/g,
    -1/g, (gc/g, gr/g), -1/g, -1/g, (gc/g, gr/g), -1/g, D, 6, (0, e), X0, V0)
with {
    gr = 1/r;
    gc = 2*c*ma.SR;
    g = gr + gc;
    D = diode(1e-12, 0.026);
    V0 = e : newton(1, -1/gr, D, 40);
    X0 = -gc*V0;
};
```

#### Test
```
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
modelop_test = 0.2*os.tosc(110), 1.5 : dk.modelop(1, 2, 1, 1, 2*gc/g - 2, (2*gc*gr/g, 0 - 2*gc*gr/g), 2*gc/g, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, dk.diode(1e-12, 0.026), 6, (0, 1.5), X0, V0) with { gr = 1/10e3; gc = 2*100e-9*ma.SR; g = gr + gc; V0 = 1.5 : dk.newton(1, 0 - 1/gr, dk.diode(1e-12, 0.026), 40); X0 = 0 - gc*V0; };
modelop_jump_test = 0.2*os.tosc(110), 1.5 : dk.modelop(1, 2, 1, 1, 2*gc/g - 2, (2*gc*gr/g, 0 - 2*gc*gr/g), 2*gc/g, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, dk.diode(1e-12, 0.026), 6, (0, 1.5), X0, V0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; gr = 1/(10e3*pow(30, sq)); gc = 2*100e-9*ma.SR; g = gr + gc; V0 = 1.5 : dk.newton(1, 0 - 1/gr, dk.diode(1e-12, 0.026), 40); X0 = 0 - gc*V0; };
```

----

### `(dk.)modelvop`

The model of `modelv` started at an operating point, as `modelop` is that of `model`,
with the increments of the state:

```
p = G x + H u,  v = p + K i(v)  (solved by newton)
x' = x + A x + B u + C v,  y = D x + E u + F v
```

`A` being the matrix `Av - I` of `modelv`: when a time constant is long, the entries of
`Av` are close to 1, and their difference with 1, which makes the state move, would keep
few digits in single precision. The rest is as for `modelop`. The voltage form keeps the
digits of a capacitor across a port, whose companion model is then a state equation
without cancellation: `scripts/dk_netlist.py` writes it when every port has a capacitor
across it, as the diode clippers, where the current form of `modelop` loses a factor of
100 in single precision under 50 V; with transistors, the current form is the more
accurate.

#### Usage

```
si.bus(nu) : modelvop(nx, nu, nv, ny, A, B, C, D, E, F, G, H, K, law, niter, U0, X0, V0) : si.bus(ny)
```

Where:

* `nx`: the number of states (constant numerical expression)
* `nu`: the number of inputs (constant numerical expression)
* `nv`: the number of nonlinear ports (constant numerical expression)
* `ny`: the number of outputs (constant numerical expression)
* `A`: the `nx x nx` matrix from the state to its increment, `Av - I` for `modelv`
* `B`: the `nx x nu` matrix from the input to the increment of the state
* `C`: the `nx x nv` matrix from the nonlinear voltages to the increment of the state
* `D`: the `ny x nx` matrix from the state to the output
* `E`: the `ny x nu` matrix from the input to the output
* `F`: the `ny x nv` matrix from the nonlinear voltages to the output
* `G`: the `nv x nx` matrix from the state to `p`
* `H`: the `nv x nu` matrix from the input to `p`
* `K`: the `nv x nv` matrix from the nonlinear currents to the nonlinear voltages
* `law`: the law of the nonlinear ports, with a `dev` (all the laws of this library)
* `niter`: the number of Newton iterations (constant numerical expression)
* `U0`: the `nu` inputs at the operating point, in parentheses
* `X0`: the `nx` states at the operating point, in parentheses
* `V0`: the `nv` voltages of the ports at the operating point, the solution of
  `v = G X0 + H U0 + K i(v)`, in parentheses

#### Example

An input `u` through a capacitor `C` to the node `v`, which a resistor `R` pulls to a
supply `e`, a diode from `v` to the ground. The state is the history current `h` of the
capacitor, `h' = 2 gc (u - v) - h`, and the output `v`. With `gr = 1/R`, `gc = 2*C*SR`
and `g = gr + gc`, the operating point is that of `v = e - i(v)/gr`, and
`h = gc (u - v) = -gc v` there:

```
biased(r, c, e) = _, e : modelvop(1, 2, 1, 1, -2, (2*gc, 0), -2*gc, 0, (0, 0), 1,
    -1/g, (gc/g, gr/g), -1/g, D, 6, (0, e), X0, V0)
with {
    gr = 1/r;
    gc = 2*c*ma.SR;
    g = gr + gc;
    D = diode(1e-12, 0.026);
    V0 = e : newton(1, -1/gr, D, 40);
    X0 = -gc*V0;
};
```

#### Test
```
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
modelvop_test = 0.2*os.tosc(110), 1.5 : dk.modelvop(1, 2, 1, 1, -2, (2*gc, 0), 0 - 2*gc, 0, (0, 0), 1, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, dk.diode(1e-12, 0.026), 6, (0, 1.5), X0, V0) with { gr = 1/10e3; gc = 2*100e-9*ma.SR; g = gr + gc; V0 = 1.5 : dk.newton(1, 0 - 1/gr, dk.diode(1e-12, 0.026), 40); X0 = 0 - gc*V0; };
modelvop_jump_test = 0.2*os.tosc(110), 1.5 : dk.modelvop(1, 2, 1, 1, -2, (2*gc, 0), 0 - 2*gc, 0, (0, 0), 1, 0 - 1/g, (gc/g, gr/g), 0 - 1/g, dk.diode(1e-12, 0.026), 6, (0, 1.5), X0, V0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; gr = 1/(10e3*pow(30, sq)); gc = 2*100e-9*ma.SR; g = gr + gc; V0 = 1.5 : dk.newton(1, 0 - 1/gr, dk.diode(1e-12, 0.026), 40); X0 = 0 - gc*V0; };
```

## Tabulated Solution

When the parameters of a circuit are fixed, the solution `v` of `v = p + K i(v)` is a
function of `p` alone, which can be computed once, at init, and read from a table at
every sample instead of Newton's iterations (Yeh, Abel and Smith). `tab1` tabulates it
for one port, `tab2` for two coupled ports; `refine` adds Newton iterations from the
table's solution, and `modelvt` is `modelv` with such a solver.

The tables are computed at init, by 12 iterations of Newton's method per point, from
the solution of the neighboring point computed before it (the first one from the law's
start). The laws' start, made for a port alone, can fall below the solution of coupled
ports, where a step overflows the exponential; a neighbor on the grid is within a few
percent of `p`. The tables are interpolated with Catmull-Rom cubics
(`it.interpolate_cubic`). They are uniform in `asinh(p/0.2)` and hold `asinh(v/0.2)`:
fine within a few tenths of a volt, where the junctions bend, logarithmic beyond, where
a conducting junction is logarithmic and a blocked one linear. A domain of -1000 to
1000 V costs no more than -10 to 10 V. The grid has a node at `p = 0`, and its index is
computed from `p` itself, so that a small `p` keeps its digits in single precision.
Outside the domain, `p` is clamped to it, and the solution is that of its bound.

On the diode clippers of this library (`scripts/check_dk_claims.py`, 44.1 to 192 kHz,
sines of 0.2 to 50 V, a square and a noise of 10 V; single precision, `-O3`, on an Apple
M5):

| Solver | Double | Single | ns/sample |
|---|---|---|---|
| `newton`, 6 iterations | 1e-13 V | 5e-7 V | 78 to 82 |
| `tab1`, 4096 points | 6.5e-8 V | 2.8e-6 V, 7.2e-6 of 43 V | 34 |
| `tab1`, 1024 points, `refine` 1 | 1e-11 V | 2.8e-6 V, 2.5e-6 of 43 V | 45 |

and on two RC clippers in cascade with a diode pair at each node, two coupled ports:

| Solver | Double | Single | ns/sample |
|---|---|---|---|
| `newton`, 6 iterations | 3.1e-7 V | 1.1e-6 V | 107 |
| `tab2`, 256 x 256 points | 4.6e-4 V | 4.6e-4 V | 51 |
| `tab2`, 256 x 256 points, `refine` 2 | 1.9e-12 V | 1.2e-6 V | 80 to 84 |

The error of a table alone falls as the cube of its step. For two coupled ports, the
knee of one port moves with the current of the other, across the axes of the grid, and
a table alone stays coarse; a few Newton iterations from it are more precise than the
six from the laws' start, which do not converge at 44.1 and 48 kHz under 50 V.
`K`, the law and the domain are fixed: the tables are computed at init, and a control
among them is read only there.

----

### `(dk.)tab1`

The solution of the one-port equation `v = p + K i(v)` read from a table of `S` points
on `[pmin, pmax]`, computed at init, with cubic interpolation (see the section): what
`newton(1, K, law, niter)` computes, for four table reads, a cubic, an `asinh` and a
`sinh` instead of `niter` iterations. On the diode clippers of this library, 4096
points on -1000 to 1000 V stay within 6.5e-8 V of the solution, for 34 ns per sample
instead of 80; 1024 points and one iteration of `refine`, within 1e-11 V, for 45 ns.
Outside `[pmin, pmax]`, the solution is that of the nearest bound.

#### Usage

```
p : tab1(K, law, pmin, pmax, S) : v
```

Where:

* `p`: the voltage of the port without its current
* `K`: the coefficient of the current in the port's equation, negative for a passive
  circuit
* `law`: the law of the port, such as `diodePair(Is, Vt)`
* `pmin`, `pmax`: the domain of the table, with `pmin < 0 < pmax`
* `S`: the number of points of the table, at least 8 (constant numerical expression)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
tab1_test = 10*os.tosc(110) : dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -16, 16, 1024);
tab1_single_test = 10*os.tosc(110) : dk.tab1(-1000, dk.diode(1e-12, 0.026), -16, 16, 1024);
tab1_bound_test = 30*os.tosc(110) : dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -16, 16, 64);
tab1_coarse_test = 2*os.tosc(110) : dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -4, 4, 16);
```

----

### `(dk.)tab2`

The solution of two coupled ports, `v = p + K i(v)` with `v` and `p` of two entries, read
from two tables of `S x S` points on `[pmin1, pmax1] x [pmin2, pmax2]` with bicubic
interpolation (see the section): what `newton(2, K, law, niter)` computes, for 32 table
reads instead of `niter` iterations. The tables hold `2*S*S` numbers, computed at init:
42 ms for 256 points per side on an Apple M5. Outside the domain, each `p` is clamped
to it.

The knee of a port moves with the current of the other one, across the axes of the
grid: on two RC clippers in cascade with a diode pair at each node, 256 points per side
on -64 to 64 V stay within 4.6e-4 V of the solution, for 51 ns per sample instead of 107
for six iterations. Two iterations of `refine` after it give 1.9e-12 V, for 80 ns.

#### Usage

```
p1, p2 : tab2(K, law, pmin1, pmax1, pmin2, pmax2, S) : v1, v2
```

Where:

* `p1`, `p2`: the voltages of the ports without their currents
* `K`: the `2 x 2` matrix `K`, as the list of its entries in row-major order
* `law`: the law of the ports, such as `diodePair(Is, Vt)`, repeated on both, or
  `laws((l1, l2))`
* `pmin1`, `pmax1`, `pmin2`, `pmax2`: the domain of `p1` and `p2`, each containing 0
* `S`: the number of points per side, at least 8 (constant numerical expression)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
tab2_test = 10*os.tosc(110) <: _, *(0.5) : dk.tab2((-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), -16, 16, -16, 16, 64);
```

----

### `(dk.)refine`

`niter` iterations of Newton's method on `v = p + K i(v)` from the solution of another
solver, such as `tab1` or `tab2`, instead of the law's start: a table close to the
solution and one iteration give the precision of Newton's method, quadratic
convergence, for the cost of the table and one iteration. Each step is bounded to
0.1 V plus a tenth of the voltage, then by the law's `limit`: the laws of one port have
no limit, their start, which `refine` replaces, is what keeps them from an overflow,
and a coarse table could start them where a step leaves the range of a float. A table
within a few `Vt` of the solution, as those of the section are, never meets the bound.

#### Usage

```
si.bus(nv) : refine(nv, K, law, niter, solve) : si.bus(nv)
```

Where:

* `nv`: the number of nonlinear ports (constant numerical expression)
* `K`: the `nv x nv` matrix `K`, as the list of its entries in row-major order
* `law`: the law of the ports
* `niter`: the number of iterations (constant numerical expression)
* `solve`: the solver whose solution Newton's method starts from, from `nv` voltages
  `p` to `nv` voltages `v`

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
refine_test = 10*os.tosc(110) : dk.refine(1, -1000, dk.diodePair(1e-12, 0.026), 1, dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -16, 16, 64));
refine_2_test = 10*os.tosc(110) <: _, *(0.5) : dk.refine(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 2, dk.tab2((-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), -16, 16, -16, 16, 64));
```

----

### `(dk.)modelvt`

`modelv` with a solver of its own in place of Newton's iterations, such as `tab1` or
`tab2`: the state-space model in voltage form,

```
p[n] = G x[n-1] + H u[n],   v[n] = solve(p[n])
x[n] = Av x[n-1] + Bv u[n] + Cv v[n]
y[n] = Dv x[n-1] + Ev u[n] + Fv v[n]
```

with the matrices of `modelv`, and `K` and the law inside the solver. The section gives
the precision and the cost of the diode clippers of this library rebuilt with it.

#### Usage

```
si.bus(nu) : modelvt(nx, nu, nv, ny, A, B, C, D, E, F, G, H, solve) : si.bus(ny)
```

Where:

* `nx`, `nu`, `nv`, `ny`: the numbers of states, inputs, nonlinear ports and outputs
  (constant numerical expressions)
* `A`, `B`, `C`, `D`, `E`, `F`, `G`, `H`: the matrices of `modelv`, as lists of their
  entries in row-major order
* `solve`: a block from the `nv` voltages `p` to the `nv` voltages `v`, such as
  `tab1(K, law, pmin, pmax, S)`

#### Test
```
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
modelvt_test = 10*os.tosc(110) : dk.modelvt(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, dk.tab1(0 - 1/g, dk.diodePair(1e-12, 0.026), -16, 16, 1024)) with { gr = 1e-4; gc = 2*10e-9*ma.SR; g = gr + gc; };
```

## Nodal Builder

A circuit given by its netlist instead of its matrices: `circuit(N, netlist, law, niter)`
assembles the equations of the nodes, as `ACME.jl` does (Holters and Zölzer), and gives
the model in current form of `model`, around its operating point. The netlist is a
list of components, each between nodes numbered from 1 to `N`, 0 being the ground:

```
net = (vin(1, 0, 0), R(1, 2, 2.2e3), C(2, 0, 10e-9), port(2, 0, 0), probe(2, 0));
process = circuit(2, net, diodePair(1e-12, 0.026), 6);
```

is the diode clipper of `diodeClipper`. `R`, `C` and `L` are resistors, capacitors
and inductors; `vin` and `vdc` voltage sources, driven by an input of the circuit or
fixed; `vccs` a voltage-controlled current source; `opamp` an ideal amplifier, and
`opampGBW` one with a finite gain, a gain-bandwidth product and rails; `port` a port of
the law, a diode, a junction of a transistor or the rails of `opampGBW`; `probe` an
output. A circuit has at least one capacitor or inductor and one
port.

The capacitors and the inductors are discretized by the trapezoidal rule, their
companion conductance and history current making the states. The nodal matrix, of the
node voltages and of the currents of the sources and amplifiers, is assembled at
compile time, component by component; it is solved by Gaussian elimination with
partial pivoting, unrolled, for the states, the inputs and the port currents at once,
which gives the matrices of the model. The operating point is the solution with the
inputs at 0 and the capacitors open, found by 40 Newton iterations; the model works on
the deviations from it, and its state equation by increments (see `model`). These
computations are done at init when the values of the components are constant, once per
block when they are controls, and at every sample when they are signals, operating
point included.

The circuits of this library rebuilt from their netlists give the outputs of their
matrices written by hand, in double precision: 6.2e-14 V for `diodeClipper` and
`tubeScreamerClip`, 6.2e-13 V for `fuzzFace`, 2.2e-12 V for `wahPedal` and 5.4e-11 V
on the 63 V of `triodeStage` at 48 kHz; against the references of
`scripts/check_dk_claims.py` (a bisection, ACME.jl), from 44.1 to 192 kHz, 2.9e-13 V
for `diodeClipper` and the error of the reference for the others (2.8e-10 V at most,
on the triode). In single precision, the elimination, done in floats, loses the
digits that the formulas written by hand keep: the output keeps a constant offset,
the rounding amplified by the ratio of the largest to the smallest conductance of the
circuit, which grows with the sampling rate. Against the same references, from 44.1
to 192 kHz: 5.9e-5 V for `diodeClipper` (4.4e-7 V written by hand), 1.9e-4 of the
peak for `tubeScreamerClip` (8.6e-6), 5.9e-3 V for `fuzzFace` (2.5e-4 V), 5.1e-3 of
the peak for `wahPedal` (9.2e-6), and an offset of 80 mV for `triodeStage` at 176.4
kHz, where the conductance of its 22 uF cathode capacitor is 1e7 times that of its 1
Mohm grid resistor. A circuit meant for single precision is better written by
`scripts/dk_netlist.py`. The difference of a capacitor's history and of its companion
current, which a long time constant would round to nothing, is computed without the
companion conductance.

The code grows as the cube of the number of nodes, and its compilation as fast or
faster. From Faust to C++ on an Apple M5, with `faust` (2.96) and with `faust-rs`
(0.9.8): 0.68 and 0.32 s for `tubeScreamerClip` (4 nodes), 2.7 and 0.87 s for
`triodeStage` (6 nodes), 11 and 2.6 s for `fuzzFace` (9 nodes), 22 and 5.8 s for
`wahPedal` (13 nodes); an RC ladder of 10 nodes takes 6.1 and 2.9 s, of 20 nodes 56
and 22 s, of 30 nodes 14 min and 76 s. Beyond 120 s, `faust -t 0` lifts the limit.
The C++ that `faust-rs` writes for the ladder of 30 nodes shares less of the
elimination done at init (3.6 MB against 0.24 MB): the C++ compiler then takes 33 s
instead of 1.1 s, 110 s in all against 14 min. The two compilers give the same
outputs (3e-13 V at most in double precision on these circuits).

`scripts/dk_netlist.py` writes the model of a SPICE netlist with its matrices in
closed form instead, solved by `sympy` in exact rationals, the sampling rate and the
parameters as symbols, for `modelop` or `modelvop`: its compilation does not grow
with the number of nodes (`wahPedal`: 20 s of `sympy`, then 2.4 s of Faust) and it
keeps the accuracy of the circuits written by hand in single precision (5.5e-6 of the
peak on `wahPedal`).

----

### `(dk.)R`

A resistor of `r` ohms between the nodes `a` and `b`, for the netlist of `circuit`. Its
value may be a constant, a control or a signal. Like the other components, it is an
entry of five numbers of the netlist (its kind, its nodes and its value), for `circuit`
only.

#### Usage

```
R(a, b, r) : si.bus(5)
```

Where:

* `a`, `b`: the nodes, from 0 (the ground) to the number of nodes of the circuit
  (constant numerical expressions)
* `r`: the resistance, in ohms

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
R_test = 10*os.tosc(110) : dk.circuit(2, (dk.vin(1, 0, 0), dk.R(1, 2, 2.2e3), dk.R(2, 0, 10e3), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)C`

A capacitor of `c` farads between the nodes `a` and `b`, for the netlist of `circuit`,
discretized by the trapezoidal rule: a state of the model.

#### Usage

```
C(a, b, c) : si.bus(5)
```

Where:

* `a`, `b`: the nodes (constant numerical expressions)
* `c`: the capacitance, in F

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
C_test = 10*os.tosc(110) : dk.circuit(3, (dk.vin(1, 0, 0), dk.R(1, 2, 1e3), dk.C(2, 0, 22e-9), dk.R(2, 3, 2.2e3), dk.C(3, 0, 10e-9), dk.port(3, 0, 0), dk.probe(3, 0)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)L`

An inductor of `l` henries between the nodes `a` and `b`, for the netlist of `circuit`,
discretized by the trapezoidal rule: a state of the model.

#### Usage

```
L(a, b, l) : si.bus(5)
```

Where:

* `a`, `b`: the nodes (constant numerical expressions)
* `l`: the inductance, in H

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
L_test = 10*os.tosc(110) : dk.circuit(3, (dk.vin(1, 0, 0), dk.R(1, 2, 1e3), dk.L(2, 3, 0.1), dk.C(3, 0, 100e-9), dk.port(3, 0, 0), dk.probe(3, 0)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)vin`

A voltage source driven by the input `k` of `circuit`, counted from 0: the voltage of
the node `a` minus that of `b` is the input. The inputs are at 0 at the operating point.

#### Usage

```
vin(a, b, k) : si.bus(5)
```

Where:

* `a`, `b`: the nodes (constant numerical expressions)
* `k`: the input, from 0 (a constant numerical expression)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
vin_test = 5*os.tosc(110), 5*os.tosc(170) : dk.circuit(3, (dk.vin(1, 0, 0), dk.vin(3, 0, 1), dk.R(1, 2, 2.2e3), dk.R(3, 2, 4.7e3), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)vdc`

A fixed voltage source of `e` volts, a supply, for the netlist of `circuit`: the voltage
of the node `a` minus that of `b` is `e`, at the operating point too.

#### Usage

```
vdc(a, b, e) : si.bus(5)
```

Where:

* `a`, `b`: the nodes (constant numerical expressions)
* `e`: the voltage, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
vdc_test = 0.2*os.tosc(110) : dk.circuit(3, (dk.vin(1, 0, 0), dk.C(1, 2, 100e-9), dk.R(2, 3, 10e3), dk.vdc(3, 0, 1.5), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diode(1e-12, 0.026), 6);
```

----

### `(dk.)port`

The port `k` of the law of `circuit`, counted from 0, between the nodes `a` and `b`: its
voltage is that of `a` minus that of `b`, and its current flows from `a` to `b` through
the component. A transistor of `npn` or `pnp` is two ports, base-emitter and
base-collector (`port(b, e, k), port(b, c, k + 1)`), a triode two, grid-cathode and
plate-cathode.

#### Usage

```
port(a, b, k) : si.bus(5)
```

Where:

* `a`, `b`: the nodes (constant numerical expressions)
* `k`: the port of the law, from 0 (a constant numerical expression)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
port_test = 10*os.tosc(110) : dk.circuit(3, (dk.vin(1, 0, 0), dk.R(1, 2, 1e3), dk.C(2, 0, 22e-9), dk.R(2, 3, 2.2e3), dk.C(3, 0, 10e-9), dk.port(2, 0, 0), dk.port(3, 0, 1), dk.probe(3, 0)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)opamp`

An ideal operational amplifier, for the netlist of `circuit`: the node `p` (the
non-inverting input) and the node `n` (the inverting input) are at the same voltage, and
the output `o` gives the current that this takes; the inputs take no current.

#### Usage

```
opamp(p, n, o) : si.bus(5)
```

Where:

* `p`, `n`, `o`: the nodes of the inputs and of the output (constant numerical
  expressions)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
opamp_test = os.tosc(110) : dk.circuit(4, (dk.vin(1, 0, 0), dk.opamp(1, 2, 4), dk.R(2, 3, 4.7e3), dk.C(3, 0, 47e-9), dk.R(2, 4, 301e3), dk.C(2, 4, 51e-12), dk.port(4, 2, 0), dk.probe(4, 0)), dk.diodePair(2.52e-9, 0.0453), 6);
```

----

### `(dk.)vccs`

A voltage-controlled current source, for the netlist of `circuit`: the current `g*v(c)`,
`v(c)` the voltage of the node `c`, flows through it from the node `a` to the node `b`
(it leaves `a` and enters `b`). Two of them, from `c` and from `d`, give a current
`g*(v(c) - v(d))`. `g` may be a constant, a control or a signal.

#### Usage

```
vccs(a, b, c, g) : si.bus(5)
```

Where:

* `a`, `b`: the nodes the current leaves and enters (constant numerical expressions)
* `c`: the node whose voltage controls it (a constant numerical expression)
* `g`: the transconductance, in S

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
vccs_test = os.tosc(110) : dk.circuit(2, (dk.vin(1, 0, 0), dk.vccs(0, 2, 1, 1e-3), dk.R(2, 0, 10e3), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)opampGBW`

An operational amplifier with a finite gain, a gain-bandwidth product and rails, for the
netlist of `circuit`: the macro model of BetterSPICE. A current `A*(v(p) - v(n))` drives
the pole node `ni`, of 1 ohm to the ground with a capacitor of `A/(2*pi*gbw)` farads, so
that its voltage is the open-loop output, of gain `A` up to `gbw/A` Hz; the output `o`
is that voltage behind `rout`. The port `k` across the pole node takes the law
`rails(lo, hi, w)`, which holds it between the rails (and keeps it from winding up
beyond them). It is a list of components: put it in the netlist as one.

Against the same macro model in ngspice, an amplifier of gain 101 saturating between
1.5 and 7.5 V follows within 4.2e-3 of its swing at 48 kHz and 4.9e-4 at 192 kHz (the
error of the trapezoidal rule at the corners), and within 1.7e-3 and 1e-4 below its
rails. In single precision, a node of high resistance at the input of an amplifier that
saturates (a bias of 1 Mohm) moves the output by 1e-2 of its level: such a circuit is
computed in double precision.

The RAT (an LM308, a diode clipper, a tone filter and a JFET buffer: 18 nodes) follows
the nodal DK export of BetterSPICE in its six variants of Rodentia within 1.4e-4 of its
peak while its amplifier stays below the rails. At the rails, the two models of the
output stage differ: BetterSPICE rounds the output itself into the rails over 0.12 V,
`rails` holds the pole node, and the outputs differ by 1.6e-2 to 5.8e-2 in RMS with an
input of 0.1 V. Cheeky Ape (five amplifiers, a JFET and two transistors), cut into four
circuits at the outputs of its amplifiers, follows it within 1.3e-3 of its peak.

#### Usage

```
opampGBW(p, n, o, ni, k, A, gbw, rout) : si.bus(35)
```

Where:

* `p`, `n`, `o`: the nodes of the inputs and of the output (constant numerical
  expressions)
* `ni`: a node of its own for the pole (a constant numerical expression)
* `k`: the number of its port, for the law `rails` (a constant numerical expression)
* `A`: the open-loop gain (about 1e5)
* `gbw`: the gain-bandwidth product, in Hz (about 1e6)
* `rout`: the output resistance, in ohms (about 50)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
opampGBW_test = 0.4*os.tosc(1000) : dk.circuit(6, (dk.vin(1, 0, 0), dk.vdc(2, 0, 4.5), dk.R(1, 3, 1e3), dk.R(3, 2, 1e4), dk.opampGBW(3, 4, 5, 6, 0, 3e5, 1e6, 50), dk.R(4, 2, 1e3), dk.R(4, 5, 1e4), dk.C(4, 5, 1e-9), dk.probe(5, 0)), dk.rails(1.5, 7.5, 0.01), 8);
```

----

### `(dk.)probe`

An output of `circuit`: the voltage of the node `a` minus that of `b`. The outputs are
in the order of the probes in the netlist.

#### Usage

```
probe(a, b) : si.bus(5)
```

Where:

* `a`, `b`: the nodes (constant numerical expressions)

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
probe_test = 10*os.tosc(110) : dk.circuit(2, (dk.vin(1, 0, 0), dk.R(1, 2, 2.2e3), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0), dk.probe(1, 2)), dk.diodePair(1e-12, 0.026), 6);
```

----

### `(dk.)circuit`

The model of a circuit given by its netlist (see the section): one input per `vin`, and
one output per `probe`. The law gives the currents of the ports, in the order of their
numbers; the circuit starts at its operating point and works on the deviations from it,
with `niter` Newton iterations per sample, from the solution of the previous sample
(the model of `modelop`). The values of the components may be constants, controls or
signals: when one moves the operating point, the capacitors keep their charge and the
inductors their flux. A node, a port or an input is a constant number.

The operating point is solved with the capacitors open and the inductors shorted: a node
whose only path to the ground goes through ports (the emitters of two transistors
stacked, with a capacitor to the ground) leaves this linear system singular, and the
circuit gives NaN from its first sample. A resistor of 1 TOhm from the node to the
ground fixes it, as the conductance `gmin` of SPICE does. A transistor that saturates
needs more iterations than one that stays in its active region: the Harmonic
Percolator (a germanium PNP and a silicon NPN stacked, then a clipper) follows the
nodal DK export of BetterSPICE within 2e-3 of its peak with 20 iterations, in its six
variants, and departs from it with 10 when its clipper is silicon or removed.

#### Usage

```
_, ... : circuit(N, netlist, law, niter) : _, ...
```

Where:

* `N`: the number of nodes, the ground excluded (a constant numerical expression)
* `netlist`: the components, in parentheses, such as
  `(vin(1, 0, 0), R(1, 2, r), C(2, 0, c), port(2, 0, 0), probe(2, 0))`
* `law`: the law of the ports, such as `diodePair(Is, Vt)`, `laws((q1, q2))`; a law of
  one port is repeated for each port
* `niter`: the number of Newton iterations per sample (a constant numerical
  expression)

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
circuit_test = os.tosc(110) : dk.circuit(6, (dk.vin(1, 0, 0), dk.C(1, 2, 22e-9), dk.R(2, 0, 1e6), dk.port(2, 3, 0), dk.port(4, 3, 1), dk.R(3, 0, 1.5e3), dk.C(3, 0, 22e-6), dk.R(4, 5, 100e3), dk.vdc(5, 0, 250), dk.C(4, 6, 22e-9), dk.R(6, 0, 1e6), dk.probe(6, 0)), dk.triode12AX7, 6);
circuit_slider_test = 10*os.tosc(110) : dk.circuit(2, (dk.vin(1, 0, 0), dk.R(1, 2, hslider("circuit:r", 2.2e3, 470, 10e3, 1)), dk.C(2, 0, hslider("circuit:c", 10e-9, 1e-9, 100e-9, 1e-10)), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diodePair(1e-12, 0.026), 6);
circuit_modulated_test = 10*os.tosc(110) : dk.circuit(2, (dk.vin(1, 0, 0), dk.R(1, 2, 470*pow(20, tri)), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diodePair(1e-12, 0.026), 6) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
circuit_jump_test = 10*os.tosc(110) : dk.circuit(2, (dk.vin(1, 0, 0), dk.R(1, 2, 470*pow(20, sq)), dk.C(2, 0, 10e-9), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diodePair(1e-12, 0.026), 6) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
circuit_supply_jump_test = 0.2*os.tosc(110) : dk.circuit(3, (dk.vin(1, 0, 0), dk.C(1, 2, 100e-9), dk.R(2, 3, 10e3*pow(30, sq)), dk.vdc(3, 0, 1.5), dk.port(2, 0, 0), dk.probe(2, 0)), dk.diode(1e-12, 0.026), 6) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

## Circuits

Circuits ready to use. The input is a voltage source, in V, and the output a voltage,
in V: scale the audio signal to the level the circuit expects (a few volts make the
diodes conduct, a hundredth of a volt saturates the Fuzz Face). Each circuit has a
`_ui` variant with its controls. The diode circuits are written with `modelv` and six
Newton iterations. The circuits with a supply (`triodeStage`, `fuzzFace`, `wahPedal`)
start at their operating point, computed at init with the capacitors open, and their
state is kept as a deviation from it, so that single precision keeps the digits of the
signal rather than those of the bias.

Their parameters set the operating point. When one of them changes, the capacitors keep
their charge, as in the circuit, and the output goes to the new operating point by their
transient: in silence, the fuzz of `fuzzFace` moved from 0.3 to 0.9 gives a thump of
0.2 V, half its output at full level, and the cathode resistor of `triodeStage` moved
from 1.5 kOhm to 750 Ohm one of 13 V. Measured through these jumps against a nodal
simulation written apart (`scripts/check_dk_claims.py`), on sines, a square and a noise,
from 44.1 to 192 kHz: 1.2e-10 V on the 135 V of `triodeStage` and 8.9e-12 V on
`fuzzFace` in double precision, and in single precision no more than when nothing moves.
Changing a capacitance keeps the charge too, and so moves the voltage of the capacitor.
A parameter that is modulated recomputes the operating point at every sample. That of
`wahPedal` does not depend on its pedal, which only moves its resonance.

----

### `(dk.)diodeClipper`

The RC diode clipper: the input `u` drives the node `v` through the resistor `r`; a
capacitor `c` and two identical diodes in antiparallel go from `v` to the ground. The
output is `v`. Below the threshold of the diodes, it is a first-order lowpass with its
cutoff at `1/(2*pi*r*c)`; above, the diodes clip it symmetrically, near 0.5 V for
silicon diodes.

With `gr = 1/r`, `gc = 2*c*SR` and `g = gr + gc`, the state is the history current `h`
of the capacitor, and the model is `modelv(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g,
-1/g, diodePair(Is, Vt), 6)`. Measured against an independent reference from 44.1 to
192 kHz, on sines of 0.2 to 50 V, a square and a noise of 10 V: below 2e-13 V in double
precision, 5e-7 V in single precision.

#### Usage

```
_ : diodeClipper(r, c, Is, Vt) : _
```

Where:

* `r`: the series resistance, in ohms
* `c`: the capacitance, in F
* `Is`: the saturation current of each diode, in A
* `Vt`: the thermal voltage times the ideality factor, in V (about 0.026)

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
diodeClipper_test = 10*os.tosc(110) : dk.diodeClipper(10000, 10e-9, 1e-12, 0.026);
diodeClipper_slider_test = 10*os.tosc(110) : dk.diodeClipper(hslider("diodeClipper:r", 10000, 1000, 100000, 1), hslider("diodeClipper:c", 10e-9, 1e-9, 100e-9, 1e-10), hslider("diodeClipper:Is", 1e-12, 1e-15, 1e-9, 1e-15), hslider("diodeClipper:Vt", 0.026, 0.02, 0.05, 0.0001));
diodeClipper_modulated_test = 10*os.tosc(110) : dk.diodeClipper(1000*pow(100, tri), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
diodeClipper_jump_test = 10*os.tosc(110) : dk.diodeClipper(1000*pow(100, sq), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

----

### `(dk.)diodeClipper_ui`

`diodeClipper` with its controls: the drive before the circuit, the cutoff, which sets
`r` for `c = 10 nF`, and the level after it. Silicon diodes, `Is = 1e-12` A and
`Vt = 0.026` V. The drive, the cutoff and the level are smoothed, the cutoff around its
default value, so that a cutoff that does not move gives the coefficients of that value
from the first sample; they are then recomputed at every sample, which costs up to 30%
more than at block rate.

#### Usage

```
_ : diodeClipper_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
diodeClipper_ui_test = os.tosc(110) : dk.diodeClipper_ui;
```

----

### `(dk.)diodeClipperSingle`

The RC clipper with a single diode: the input `u` drives the node `v` through the
resistor `r`; a capacitor `c` and a diode, its anode at `v`, go from `v` to the ground.
The output is `v`. The diode clips the positive half-waves only, near 0.5 V for a
silicon diode; the negative ones go through the first-order lowpass, with its cutoff at
`1/(2*pi*r*c)`.

The model is that of `diodeClipper` with `diode(Is, Vt)` as its law. Measured against
an independent reference from 44.1 to 192 kHz, on sines of 0.2 to 50 V, a square and a
noise of 10 V: below 3e-13 V in double precision. In single precision, the error is
that of the rounding of the output, which reaches 43 V: up to 8e-5 V, 2e-6 of the
peak.

#### Usage

```
_ : diodeClipperSingle(r, c, Is, Vt) : _
```

Where:

* `r`: the series resistance, in ohms
* `c`: the capacitance, in F
* `Is`: the saturation current of the diode, in A
* `Vt`: the thermal voltage times the ideality factor, in V (about 0.026)

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
diodeClipperSingle_test = 10*os.tosc(110) : dk.diodeClipperSingle(10000, 10e-9, 1e-12, 0.026);
diodeClipperSingle_slider_test = 10*os.tosc(110) : dk.diodeClipperSingle(hslider("diodeClipperSingle:r", 10000, 1000, 100000, 1), hslider("diodeClipperSingle:c", 10e-9, 1e-9, 100e-9, 1e-10), hslider("diodeClipperSingle:Is", 1e-12, 1e-15, 1e-9, 1e-15), hslider("diodeClipperSingle:Vt", 0.026, 0.02, 0.05, 0.0001));
diodeClipperSingle_modulated_test = 10*os.tosc(110) : dk.diodeClipperSingle(1000*pow(100, tri), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
diodeClipperSingle_jump_test = 10*os.tosc(110) : dk.diodeClipperSingle(1000*pow(100, sq), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

----

### `(dk.)diodeClipperSingle_ui`

`diodeClipperSingle` with its controls: the drive before the circuit, the cutoff, which
sets `r` for `c = 10 nF`, and the level after it. A silicon diode, `Is = 1e-12` A and
`Vt = 0.026` V. The negative half-waves are not clipped: at the default drive of 20 dB,
they reach the input level times 10, hence the level of -60 to -8 dB, -20 dB by default.
The output is not centered. The drive, the cutoff and the level are smoothed, the cutoff
around its default value, so that a cutoff that does not move gives the
coefficients of that value from the first sample; they are then recomputed at every
sample, which costs up to 30% more than at block rate.

#### Usage

```
_ : diodeClipperSingle_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
diodeClipperSingle_ui_test = os.tosc(110) : dk.diodeClipperSingle_ui;
```

----

### `(dk.)diodeClipper2`

A second-order RC diode clipper: the input `u` drives the node `v1` through the
resistor `r1`, `v1` drives the node `v2` through `r2`; a capacitor `c1` goes from `v1`
to the ground, a capacitor `c2` and two identical diodes in antiparallel from `v2`.
The output is `v2`. Below the threshold of the diodes, it is a second-order lowpass;
above, the diodes clip it symmetrically.

With `g1 = 1/r1`, `g2 = 1/r2`, `gck = 2*ck*SR`, `y00 = g1 + g2 + gc1`,
`y11 = g2 + gc2`, `det = y00*y11 - g2^2`, `z01 = g2/det` and `z11 = y00/det`, the states
are the history currents of the capacitors, and the model is `modelv(2, 1, 1, 1,
(2*gc1/y00 - 1, 0, 0, -1), (2*gc1*g1/y00, 0), (2*gc1*g2/y00, 2*gc2), (0, 0), 0, 1,
(z01, z11), z01*g1, -z11, diodePair(Is, Vt), 6)`. Measured against an independent
reference from 44.1 to 192 kHz, on sines of 0.2 to 50 V, a square and a noise of 10 V:
below 1e-13 V in double precision, 3e-6 V in single precision, the rounding of `v1`,
which reaches 31 V under the 50 V sine.

#### Usage

```
_ : diodeClipper2(r1, r2, c1, c2, Is, Vt) : _
```

Where:

* `r1`: the resistance from the input to `v1`, in ohms
* `r2`: the resistance from `v1` to `v2`, in ohms
* `c1`: the capacitance at `v1`, in F
* `c2`: the capacitance at `v2`, in F
* `Is`: the saturation current of each diode, in A
* `Vt`: the thermal voltage times the ideality factor, in V (about 0.026)

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
diodeClipper2_test = 10*os.tosc(110) : dk.diodeClipper2(4700, 10000, 22e-9, 10e-9, 1e-12, 0.026);
diodeClipper2_slider_test = 10*os.tosc(110) : dk.diodeClipper2(hslider("diodeClipper2:r1", 4700, 470, 47000, 1), hslider("diodeClipper2:r2", 10000, 1000, 100000, 1), hslider("diodeClipper2:c1", 22e-9, 2.2e-9, 220e-9, 1e-10), hslider("diodeClipper2:c2", 10e-9, 1e-9, 100e-9, 1e-10), hslider("diodeClipper2:Is", 1e-12, 1e-15, 1e-9, 1e-15), hslider("diodeClipper2:Vt", 0.026, 0.02, 0.05, 0.0001));
diodeClipper2_modulated_test = 10*os.tosc(110) : dk.diodeClipper2(470*pow(100, tri), 1000*pow(100, tri), 22e-9, 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
diodeClipper2_jump_test = 10*os.tosc(110) : dk.diodeClipper2(470*pow(100, sq), 1000*pow(100, sq), 22e-9, 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

----

### `(dk.)diodeClipper2_ui`

`diodeClipper2` with its controls: the drive before the circuit, the cutoff, and the
level after it. The cutoff sets `r2 = 1/(2*pi*fc*c2)` and `r1 = 0.47*r2`, with
`c1 = 22 nF` and `c2 = 10 nF`: the two corners of the lowpass move together. Silicon
diodes, `Is = 1e-12` A and `Vt = 0.026` V. The drive, the cutoff and the level are
smoothed, the cutoff around its default value, so that a cutoff that does not move gives the
coefficients of that value from the first sample; they are then recomputed at every
sample, which costs up to 30% more than at block rate.

#### Usage

```
_ : diodeClipper2_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
diodeClipper2_ui_test = os.tosc(110) : dk.diodeClipper2_ui;
```

----

### `(dk.)tubeScreamerClip`

The clipping stage of the Tube Screamer: an ideal operational amplifier, the input `u`
on its noninverting input; from its inverting input, `r4` in series with `c4` to the
ground, and to its output, `rf` in parallel with `cf` and two diodes in antiparallel.
Above the corner of `r4` and `c4` (720 Hz with 4.7 kOhm and 47 nF), the stage adds to
the input its difference amplified by `rf/r4`, which the diodes clip: the output is
the input plus at most about the voltage of a diode. The amplifier does not clip at
its supply. The pedal's values are `rf = 51 kOhm` plus the 500 kOhm drive
potentiometer, `cf = 51 pF`, `r4 = 4.7 kOhm`, `c4 = 47 nF` and 1N914 diodes
(`Is = 2.52e-9` A, `Vt = 0.0453` V).

The model is in voltage form, the port being the diodes (`y = u + v`), with the
histories of `c4` and `cf` as states, and six iterations. Measured against `ACME.jl`
from 44.1 to 192 kHz, at full drive, on sines of 0.02 to 5 V, a square and a noise of
1 V: below 2e-11 V in double precision; in single precision, 9e-6 of the peak (4.4e-5 V
for an output of 5.6 V). The rounding of the input, amplified by the gain of the stage
(118 at full drive), already makes 7e-6 V for an input of 1 V.

#### Usage

```
_ : tubeScreamerClip(rf, cf, r4, c4, Is, Vt) : _
```

Where:

* `rf`: the feedback resistance, in ohms (51 kOhm to 551 kOhm in the pedal)
* `cf`: the feedback capacitance, in F
* `r4`: the resistance to the ground, in ohms
* `c4`: the capacitance to the ground, in F
* `Is`: the saturation current of each diode, in A
* `Vt`: the thermal voltage times the ideality factor, in V

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
tubeScreamerClip_test = os.tosc(110) : dk.tubeScreamerClip(551e3, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453);
tubeScreamerClip_slider_test = os.tosc(110) : dk.tubeScreamerClip(hslider("tubeScreamerClip:rf", 300e3, 51e3, 551e3, 1), hslider("tubeScreamerClip:cf", 51e-12, 10e-12, 1e-9, 1e-12), hslider("tubeScreamerClip:r4", 4700, 1000, 10000, 1), hslider("tubeScreamerClip:c4", 47e-9, 10e-9, 220e-9, 1e-9), hslider("tubeScreamerClip:Is", 2.52e-9, 1e-12, 1e-8, 1e-12), hslider("tubeScreamerClip:Vt", 0.0453, 0.02, 0.06, 0.0001));
tubeScreamerClip_modulated_test = os.tosc(110) : dk.tubeScreamerClip(51e3 + 500e3*tri, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
tubeScreamerClip_jump_test = os.tosc(110) : dk.tubeScreamerClip(51e3 + 500e3*sq, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

----

### `(dk.)tubeScreamerClip_ui`

`tubeScreamerClip` with its controls and the values of the pedal: the input level, the
drive, which sets `rf` from 51 to 551 kOhm with an audio taper approximated by the
square of the knob, and the level after the stage. All three are smoothed, the drive
around its default value, so that a drive that does not move gives the coefficients of
that value from the first sample; they are then recomputed at every sample, which costs
up to 20% more than at block rate.

#### Usage

```
_ : tubeScreamerClip_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
tubeScreamerClip_ui_test = os.tosc(110) : dk.tubeScreamerClip_ui;
```

----

### `(dk.)triode12AX7`

The law `triode` with the parameters of a 12AX7 (ECC83) fitted by Dempwolf, Holters and
Zölzer: `G = 2.242e-3`, `mu = 103.2`, `gamma = 1.26`, `C = 3.40`, `Gg = 6.177e-4`,
`xi = 1.314`, `Cg = 9.901`, `Ig0 = 8.025e-8`.

#### Usage

```
vgk, vpk : triode12AX7.i : _, _
```

Where:

* `vgk`: the grid-cathode voltage, in V
* `vpk`: the plate-cathode voltage, in V

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
triode12AX7_test = 2*os.tosc(110) - 1.5, 100*os.tosc(70) + 150 : dk.triode12AX7.i;
```

----

### `(dk.)triodeStage`

A common-cathode triode stage: the input `u` through 22 nF to the grid, 1 MOhm from the
grid to the ground; from the cathode, `rk` in parallel with `ck` to the ground; from the
plate, `ra` to the supply `vb`, and 22 nF to a load of 1 MOhm, whose voltage is the
output. The stage inverts and amplifies (about 60 times with a 12AX7, 250 V, 100 kOhm,
1.5 kOhm and 22 uF), clips asymmetrically when the grid conducts or the tube cuts off,
and shifts its bias when the grid current charges the input capacitor.

The model is in current form, the ports being grid-cathode and plate-cathode, with the
histories of the three capacitors as states and six iterations; it starts at its
operating point. The time constants of the capacitors are long against the sampling
period: their states are updated by increments, `x' = x + (A - I) x + ...`, since a
coefficient close to 1 rounded in single precision would move the operating point.
Measured against `ACME.jl` from 44.1 to 192 kHz, on sines of 0.02 to 5 V, a square and
a noise of 1 V: below 1e-10 V in double precision; in single precision, 6e-5 V for the
smallest output and 3.4e-4 V for an output of 135 V (2.5e-6 of the peak): the plate
sits near 150 V, where floats are 1.5e-5 V apart.

With the values above, the plate stays above the cathode for inputs up to about 3 V
(3.5 V of margin on a square of 3.16 V, 51 V on a sine of 3.16 V at 1 kHz). Beyond, the
law of `triode` leaves the domain where it was fitted: on a square of 10 V the plate
falls 220 V below the cathode and the output reaches 390 V, more than the supply, the
same in `ACME.jl`. The output stays finite (inputs of 100 V, float and double, 44.1 to
192 kHz), but it is no longer that of a tube.

#### Usage

```
_ : triodeStage(tube, vb, ra, rk, ck) : _
```

Where:

* `tube`: the law of the triode, such as `triode12AX7`
* `vb`: the supply voltage, in V
* `ra`: the plate resistance, in ohms
* `rk`: the cathode resistance, in ohms
* `ck`: the cathode capacitance, in F

`vb`, `ra` and `rk` move the operating point, which the stage reaches by the transient of
its capacitors (see Circuits).

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
triodeStage_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, 250, 100e3, 1.5e3, 22e-6);
triodeStage_slider_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, hslider("triodeStage:vb", 250, 100, 400, 1), hslider("triodeStage:ra", 100e3, 47e3, 220e3, 1), hslider("triodeStage:rk", 1500, 470, 4700, 1), hslider("triodeStage:ck", 22e-6, 1e-6, 100e-6, 1e-7));
triodeStage_modulated_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, 250, 100e3, 820*pow(4, tri), 22e-6) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
triodeStage_jump_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, 250, 100e3, 820*pow(4, sq), 22e-6) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

----

### `(dk.)fuzzFace`

The Fuzz Face, with two PNP transistors and a supply of -9 V (positive ground), after
the schematic of Fuzz Central (fuzzcentral.ssguitar.com): the input `u` through 2.2 uF
to the base of Q1, whose emitter is grounded; 33 kOhm from the supply to the collector
of Q1, which drives the base of Q2; 100 kOhm from the emitter of Q2 back to the base of
Q1; the 1 kOhm fuzz potentiometer from the emitter of Q2 to the ground, its wiper
through 20 uF to the ground; 8.2 kOhm from the collector of Q2 and 470 Ohm from the
supply to a node that drives, through 10 nF, the 500 kOhm volume potentiometer. The
output is the voltage across the whole volume potentiometer: multiply it by the
position of the wiper. A hundredth of a volt at the input already saturates the
transistors at full fuzz.

The model is in current form, with four ports, the junctions of the two transistors
(`laws((q1, q2))`), and the histories of the three capacitors as states; it starts at
its operating point. When a transistor leaves saturation, its base-collector junction
turns off, and a Newton step moves an exponential that turns off by about `Vt` only:
with the transistors of `fuzzFace_ui`, up to 17 iterations were needed at 44.1 and
192 kHz, with sines of 0.1 to 10 V, noises of 1 and 100 V and a square of 100 V; the
model makes 20: about 0.9 µs per sample in single precision (4 % of a core at 48 kHz on
an Apple M-series core), three times `triodeStage`.

Measured against `ACME.jl` from 44.1 to 192 kHz, with the transistors of `fuzzFace_ui`
at full fuzz, on sines of 2 mV to 0.5 V, a square and a noise of 0.1 V: below 1e-9 V in
double precision, the tolerance of ACME's solver on the transistors. In single
precision, up to 2.5e-4 V for an output of 0.4 V: the gain of the circuit amplifies the
rounding of its states, and in double precision, perturbing them by a float rounding
moves the output as much.

#### Usage

```
_ : fuzzFace(q1, q2, fuzz) : _
```

Where:

* `q1`: the law of Q1, such as `pnp(2e-7, 0.026, 70, 2)` (germanium)
* `q2`: the law of Q2, such as `pnp(2e-7, 0.026, 120, 2)`
* `fuzz`: the fuzz potentiometer, from 0 to 1 (its wiper at the emitter of Q2); it moves
  the operating point, which the circuit reaches by the transient of its capacitors (see
  Circuits)

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
fuzzFace_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), 1);
fuzzFace_slider_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), hslider("fuzzFace:fuzz", 0.7, 0, 1, 0.01));
fuzzFace_modulated_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), tri) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
fuzzFace_jump_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), sq) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

----

### `(dk.)wahPedal`

The wah-wah pedal of Holters and Zölzer (DAFx 2011), a Dunlop Crybaby without its input
buffer and its supply filter, with the values of their Table 1 and a supply of 8.15 V:
from the input `u`, 68 kOhm and 10 nF to the base of Q1, whose emitter has 390 Ohm to the
ground and whose collector has 22 kOhm to the supply; from the collector of Q1, 470 kOhm
to a node with 82 kOhm and 4.7 uF to the ground, then the inductor of 500 mH in parallel
with 33 kOhm to a node with 1.5 kOhm back to the base of Q1; 220 nF from the collector of
Q1 to the top of the 100 kOhm pedal potentiometer, whose wiper drives, through 220 nF,
the base of Q2, biased by 470 kOhm from the collector of Q1; Q2 has 1 kOhm to the supply
on its collector and 10 kOhm to the ground on its emitter, which closes the loop through
10 nF to the inductor. The output is the voltage at the top of the potentiometer.

`alpha` is the share of the potentiometer above its wiper (1 Ohm is added at each end):
at 0 the wiper is at the top and the peak is low, at 1 it is at the ground and the peak
is high. With the transistors of `wahPedal_ui`, the small-signal response peaks at
414 Hz and 24 dB (Q of 22) for `alpha = 0.008`, 591 Hz and 21 dB for 0.57, 2.2 kHz and
19 dB (Q of 3) for 0.999, the end positions the pedal reaches in the article. The
operating point does not depend on `alpha`: the potentiometer may move every sample.

The model is in current form, with four ports, the junctions of the two transistors
(`laws((q1, q2))`), and the histories of the five capacitors and the inductor as states;
it starts at its operating point. The coefficients are rational functions of `alpha`
and of the sampling rate, written in scaled variables so that no term leaves the range
of a float. The model makes 24 iterations. A transistor that leaves saturation needs
more of them as the input grows: 6 up to 0.5 V, up to 12 at 1 V, up to 20 from 1.5 to
5 V (measured from 44.1 to 192 kHz, with sines, squares and noises, `alpha` from 0.01
to 0.99). Newton works on the deviations from the operating point, where the voltages
of the circuit, tens of volts, would round the junctions' in single precision. Measured
against `ACME.jl` from 44.1 to 192 kHz with `alpha = 0.5`, on sines, a square and a
noise of up to 1 V: 4.5e-11 V in double precision, 9.3e-6 V in single precision on an
output of 1.25 V (`make check-dk-claims`).

#### Usage

```
_ : wahPedal(q1, q2, alpha) : _
```

Where:

* `q1`, `q2`: the laws of Q1 and Q2, such as `npn(20.3e-15, 0.026, 1430, 4)` (the values
  of the article)
* `alpha`: the position of the pedal, from 0 (heel, low peak) to 1 (toe, high peak)

#### Test
```
dk = library("dkmodels.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
wahPedal_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), 0.5);
wahPedal_slider_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), hslider("wahPedal:alpha", 0.7, 0, 1, 0.01));
wahPedal_modulated_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), tri) with { P = int(ma.SR/4); tri = 1 - abs(2*ba.period(P)/P - 1); };
wahPedal_jump_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), sq) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
wahPedal_audio_modulated_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), tri) with { P = int(ma.SR/500); tri = 1 - abs(2*ba.period(P)/P - 1); };
```

----

### `(dk.)triodeStage_ui`

`triodeStage` with a 12AX7, a supply of 250 V, 100 kOhm on the plate and 1.5 kOhm with
22 uF on the cathode, and its controls: the drive before the stage and the level after
it, both smoothed. The level is low by default: the plate swings by tens of volts. The
drive goes up to 10 dB: on an input of 1 V, the grid stays within the domain of the
law of the triode (see `triodeStage`).

#### Usage

```
_ : triodeStage_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
triodeStage_ui_test = os.tosc(110) : dk.triodeStage_ui;
```

----

### `(dk.)fuzzFace_ui`

`fuzzFace` with germanium transistors (`Is = 2e-7` A, gains of 70 and 120, which bias the
collector of Q2 at -4.45 V) and its controls: the input level, the fuzz and the volume,
the position of the wiper of the volume potentiometer with an audio taper. The input
level and the volume are smoothed; the fuzz is not, so that the coefficients and the
operating point are computed once per block: recomputed at every sample, the operating
point, a Newton solution of the circuit at rest, triples the cost.

#### Usage

```
_ : fuzzFace_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
fuzzFace_ui_test = os.tosc(110) : dk.fuzzFace_ui;
```

----

### `(dk.)wahPedal_ui`

`wahPedal` with the transistors of the article (`Is = 20.3e-15` A, `Bf = 1430`,
`Br = 4`) and its controls: the input level, the pedal and the output level, all
smoothed. The pedal is smoothed around its default value, so that a pedal that does
not move gives the coefficients of that value from the first sample; the coefficients
are then recomputed every sample. Up to 12 dB of input on a signal of 1 V, the input of
the circuit stays within the 5 V where its iterations were measured.

#### Usage

```
_ : wahPedal_ui : _
```

#### Test
```
dk = library("dkmodels.lib");
os = library("oscillators.lib");
wahPedal_ui_test = os.tosc(110) : dk.wahPedal_ui;
```
