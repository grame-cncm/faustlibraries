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

The DK Models library is organized into 4 sections:

* [Component Laws](#component-laws)
* [Solver](#solver)
* [State-Space Models](#state-space-models)
* [Circuits](#circuits)

#### Writing a model

`model` and `modelv` take the dimensions first, then the matrices, as lists of their
entries in row-major order (the order of `linearalgebra.lib`): the 2x2 matrix with
rows `(a, b)` and `(c, d)` is `(a, b, c, d)`, and a 1x1 matrix is its entry. An entry
may be a constant, a control or a signal: Faust computes it once at init, once per
block or at every sample (see *Accuracy and cost* below). A law is an environment that gives the
current of a port, its derivative and the starting point of Newton's method
(`diode`, `diodePair`, `diodeAntiparallel`). The number of Newton iterations is fixed
at compile time: the cost of a sample is that of the worst case, without a branch.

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

In single precision, with `-O3` with and without `-ffast-math`, on an Apple M5
(`scripts/check_cpu.py`), the circuits cost 55 to 95 ns per sample, 0.3 to 0.45% of a
core at 48 kHz. That is 1.3 to 1.4 times their `wdmodels.lib` counterparts with a diode
pair, and 2.9 to 3.1 times with a single diode: at the root of a WDF tree, the diode has
an explicit solution. DK is meant for what a WDF tree does not do, several coupled
nonlinear ports: two and three coupled pairs cost 120 and 140 to 175 ns per sample. The
linear part costs little: the second state of `diodeClipper2` adds 2 to 4 ns per
sample. A coefficient that depends on a slider is computed once per block, so a
potentiometer costs nothing per sample; a smoothed or modulated one is computed at
every sample, which adds up to a quarter to the cost of `diodeClipper`. Neither method
treats aliasing.

#### References

* D. T. Yeh, J. S. Abel and J. O. Smith, "Automated Physical Modeling of Nonlinear
  Audio Circuits for Real-Time Audio Effects - Part I: Theoretical Development",
  IEEE Trans. Audio, Speech, and Language Processing 18(4), 2010
* M. Holters and U. Zölzer, "A Generalized Method for the Derivation of Non-Linear
  State-Space Models from Circuit Schematics", EUSIPCO 2015
* M. Holters and U. Zölzer, "Physical Modelling of a Wah-wah Effect Pedal as a Case
  Study for Application of the Nodal DK Method to Circuits with Variable Parts",
  DAFx 2011
* [https://github.com/HSU-ANT/ACME.jl](https://github.com/HSU-ANT/ACME.jl)
* [https://github.com/grame-cncm/faustlibraries/blob/master/dkmodels.lib](https://github.com/grame-cncm/faustlibraries/blob/master/dkmodels.lib)

## Component Laws

The laws of the nonlinear components, for `newton`, `model` and `modelv`. A law is an
environment of three functions of a port:

* `f(v)`: the current through the port for the voltage `v` across it, in A;
* `df(v)`: its derivative, the small-signal conductance, in S;
* `init(k, p)`: where Newton's method starts for an isolated port, whose equation is
  `v = p + k*f(v)` with `k < 0`.

For a port coupled to others, the solver starts each port at the `init` of its own
equation, with `k` the diagonal entry of `K`.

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

## Solver


----

### `(dk.)newton`

Solves `v = p + K f(v)` for the `nv` nonlinear voltages `v`, by `niter` iterations of
Newton's method unrolled with `seq`: each iteration solves
`(I - K diag(f'(v))) dv = v - p - K f(v)` by Cramer's rule and subtracts `dv` from `v`.
Each port starts at the `init` of the law for its own equation, `v = p + K(i,i) f(v)`.
For an isolated port of the laws of this library, this start makes the iterates
monotonic, with no overflow whatever the drive; for coupled ports, it is only a
heuristic.

The count is fixed at compile time, and nothing detects a lack of convergence: on the
circuits of this library, six iterations reach the rounding of double precision and
five that of single precision. All the ports follow the same law.

#### Usage

```
si.bus(nv) : newton(nv, K, law, niter) : si.bus(nv)
```

Where:

* `nv`: the number of nonlinear ports, 1, 2 or 3 (constant numerical expression)
* `K`: the `nv x nv` matrix `K`, as the list of its entries in row-major order
* `law`: the law of the ports, such as `diodePair(Is, Vt)`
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
or signals.

#### Usage

```
si.bus(nu) : model(nx, nu, nv, ny, A, B, C, D, E, F, G, H, K, law, niter) : si.bus(ny)
```

Where:

* `nx`: the number of states (constant numerical expression)
* `nu`: the number of inputs (constant numerical expression)
* `nv`: the number of nonlinear ports, 1, 2 or 3 (constant numerical expression)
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
* `law`: the law of the nonlinear ports, such as `diodePair(Is, Vt)`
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
(see `fromList`); their entries may be constants, controls or signals.

#### Usage

```
si.bus(nu) : modelv(nx, nu, nv, ny, A, B, C, D, E, F, G, H, K, law, niter) : si.bus(ny)
```

Where:

* `nx`: the number of states (constant numerical expression)
* `nu`: the number of inputs (constant numerical expression)
* `nv`: the number of nonlinear ports, 1, 2 or 3 (constant numerical expression)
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
* `law`: the law of the nonlinear ports, such as `diodePair(Is, Vt)`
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

## Circuits

Circuits ready to use, written with `modelv` and six Newton iterations. The input is
a voltage source, in V, and the output a voltage, in V: scale the audio signal to the
level the circuit expects (a few volts make the diodes conduct). Each circuit has a
`_ui` variant with its controls.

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
`Vt = 0.026` V. The drive and the level are smoothed; the cutoff is not, so that the
coefficients of the circuit are computed once per block rather than at every sample.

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
The output is not centered. The drive and the level are smoothed; the cutoff is not, so that the
coefficients of the circuit are computed once per block rather than at every sample.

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
diodes, `Is = 1e-12` A and `Vt = 0.026` V. The drive and the level are smoothed; the
cutoff is not, so that the coefficients of the circuit are computed once per block
rather than at every sample.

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
