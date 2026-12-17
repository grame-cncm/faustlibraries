#!/usr/bin/env python3
"""Write the Faust model of a SPICE netlist for dkmodels.lib, its matrices in closed form.

    scripts/dk_netlist.py NETLIST [--name NAME] [--niter N] [--form auto|current|voltage] [-o FILE]
    scripts/dk_netlist.py NETLIST --circuit [--name NAME] [--niter N] [-o FILE]
    scripts/dk_netlist.py NETLIST --ngspice SR SIGNALS OUT

The netlist is a subset of SPICE, one component per line (a line starting with '+'
continues the previous one, '*' starts a comment line and ';' a comment), case-insensitive;
the first line is the title:

    Rname a b value       a resistor
    Cname a b value       a capacitor
    Lname a b value       an inductor
    Vname a b [DC] value  a supply, fixed
    Vname a b AC ... | SIN(...) | PULSE(...) | PWL(...)
                          an input of the model, in the order of the netlist
    Dname a k model       a diode, with .model model D(IS=... N=...); two diodes of the same
                          model head to tail between the same nodes make one port, a
                          dk.diodePair
    Qname c b e model     a transistor, with .model model NPN(IS=... BF=... BR=... NF=...)
                          or PNP(...)
    Xname p n o OPAMP     an ideal operational amplifier; the .subckt that defines it for
                          ngspice is skipped
    .param name=value     a parameter of the model, the value its default; a value in
                          braces, {1 + pot*100k}, is an expression of the parameters
    .probe V(a) | V(a,b)  an output (also read from .print, .save and .plot)

Values take the suffixes of SPICE (f p n u m k meg g t). The ground is 0 or gnd. The
thermal voltage is 25.865 mV (27 degrees, as in ngspice) times the emission coefficient N
(NF for a transistor, which must equal NR). The other parameters of the models (RS, VAF,
CJO...) are not modeled: a warning names them.

The model is that of dk.circuit, the matrices written in closed form for dk.modelop, the
current form of dk.model, or for dk.modelvop, the voltage form of dk.modelv (--form; by
default the voltage form when every port has a capacitor across it, as in a diode
clipper, where it keeps the digits that the current form loses in single precision, and
the current form otherwise, more accurate with transistors). The nodal equations,
discretized by the trapezoidal rule, are solved by sympy in exact rationals, the
sampling rate and the parameters as symbols, the ports as current sources (for the
voltage form, as voltage sources for the matrices of the state and the output, which
needs no inverse of K): the matrices of the model, A - I in place of A, and those of the
operating point (inputs at 0, capacitors open, inductors shorted) are rational functions
of s = SR/48000 and of the parameters over their defaults. Each one is divided, above
and below, by the largest coefficient of its denominator, and their common
subexpressions are shared (sympy.cse). Unlike dk.circuit, whose Gaussian elimination is
unrolled by the Faust compiler, the cost of the compilation does not grow with the
number of nodes, and single precision keeps the digits that the elimination loses:
dk.circuit, whose matrices are solved in floats, keeps an offset of the rounding times
the ratio of the largest to the smallest conductance (on the wah at 192 kHz, 5.1e-3 of
the peak, 5.2e-6 generated).

The output is a Faust file: the libraries, NAME(params) the model, its parameters in the
order of the .param lines, and process = NAME(defaults). Its inputs are the inputs of the
netlist, its outputs the probes. --circuit writes the dk.circuit netlist of the same
circuit instead. --ngspice simulates the netlist with ngspice (transient analysis, the
inputs read from SIGNALS, raw float64, frames x inputs, at SR; the outputs, at the same
times, written to OUT in the same layout); scripts/check_dk_claims.py uses it.

Validated by scripts/check_dk_claims.py, the cases "dk_netlist ...": the models written
for the netlists of scripts/dk_netlists/ against the references of the circuits of
dkmodels.lib (Python and ACME.jl), and against ngspice.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SUFFIX = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9, "t": 1e12}
# the thermal voltage of ngspice at 27 degrees: its CONSTboltz * REFTEMP / CHARGE
VT = 1.38064852e-23 * 300.15 / 1.6021766208e-19
GND = {"0", "gnd"}


def die(msg):
    sys.exit(f"dk_netlist: {msg}")


def number(tok):
    """A SPICE number, 2.2k, 10n, 1meg, 4.7uF, 1e-9, or None."""
    m = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)(meg|[fpnumkgt])?[a-z]*", tok.lower())
    if not m:
        return None
    return float(m.group(1)) * SUFFIX.get(m.group(2) or "", 1.0)


def suffixed(text):
    """An expression with its SPICE numbers (10k, 2.2n) made plain numbers."""
    return re.sub(r"(?<![\w.])(\d+\.?\d*|\.\d+)(e[-+]?\d+)?(meg|[fpnumkgt])[a-z]*\b",
                  lambda m: repr(float(m.group(1) + (m.group(2) or "")) * SUFFIX[m.group(3)]), text.lower())


class Netlist:
    """The components, models, parameters and probes of a netlist."""

    def __init__(self, text):
        self.params = {}    # name -> default value (a float), in order
        self.models = {}    # name -> (kind, {parameter: value})
        self.comps = []     # (kind, name, nodes, value): r c l vin vdc d q opamp
        self.probes = []    # (a, b)
        self.warnings = []
        lines = []
        for raw in text.splitlines()[1:]:
            line = raw.split(";", 1)[0].rstrip()
            if not line.strip() or line.lstrip().startswith("*"):
                continue
            if line.lstrip().startswith("+") and lines:
                lines[-1] += " " + line.lstrip()[1:]
            else:
                lines.append(line.strip())
        sub = ctl = False
        for line in lines:
            low = line.lower()
            if low.startswith(".subckt"):
                sub = True
            elif low.startswith(".ends"):
                sub = False
            elif low.startswith(".control"):
                ctl = True
            elif low.startswith(".endc"):
                ctl = False
            elif sub or ctl:
                continue
            elif low.startswith(".param"):
                for name, val in re.findall(r"(\w+)\s*=\s*(\{[^}]*\}|[^\s{}]+)", line[6:]):
                    v = self.value(val)
                    if isinstance(v, str):
                        die(f".param {name}: the default of a parameter is a number")
                    self.params[name.lower()] = v
            elif low.startswith(".model"):
                m = re.match(r"\.model\s+(\S+)\s+(\w+)\s*\(?(.*?)\)?\s*$", line, re.I)
                if not m:
                    die(f"cannot read: {line}")
                kv = {k.lower(): number(v) for k, v in re.findall(r"(\w+)\s*=\s*([^\s,)]+)", m.group(3))}
                self.models[m.group(1).lower()] = (m.group(2).lower(), kv)
            elif low.startswith((".probe", ".print", ".save", ".plot")):
                for a, b in re.findall(r"v\(\s*([^,\s)]+)\s*(?:,\s*([^)\s]+))?\s*\)", low):
                    self.probes.append((a, b or "0"))
            elif low.startswith("."):
                if not low.startswith((".end", ".tran", ".options", ".option", ".op", ".ac", ".temp",
                                       ".include", ".global", ".ic", ".nodeset", ".meas")):
                    self.warnings.append(f"ignored: {line}")
            else:
                self.component(line)
        if not self.probes:
            die("no output: add .probe V(node)")

    def value(self, tok):
        """A number, or an expression of the parameters (a string)."""
        tok = tok.strip()
        if tok.startswith("{"):
            return tok[1:-1].strip().lower()
        v = number(tok)
        if v is None:
            if tok.lower() in self.params:
                return tok.lower()
            die(f"not a value: {tok}")
        return v

    def component(self, line):
        toks = line.split()
        name, kind = toks[0], toks[0][0].lower()
        rest = line.split(None, 3)[3] if len(toks) > 3 else ""
        val = rest[:rest.index("}") + 1] if rest.startswith("{") else (rest.split() or [""])[0]
        nodes = tuple(t.lower() for t in toks[1:3])
        if kind in "rcl":
            self.comps.append((kind, name, nodes, self.value(val)))
        elif kind == "v":
            low = rest.lower()
            if re.search(r"\b(ac|sin|pulse|pwl|sffm|am|exp)\b|\b(sin|pulse|pwl|exp)\s*\(", low):
                self.comps.append(("vin", name, nodes, None))
            else:
                m = re.match(r"(?:dc\s+)?(\{[^}]*\}|\S+)", low)
                if not m:
                    die(f"a source without a value: {line}")
                self.comps.append(("vdc", name, nodes, self.value(m.group(1))))
        elif kind == "d":
            self.comps.append(("d", name, nodes, toks[3].lower()))
        elif kind == "q":
            self.comps.append(("q", name, tuple(t.lower() for t in toks[1:4]), toks[4].lower()))
        elif kind == "x":
            if toks[-1].lower() != "opamp" or len(toks) != 5:
                die(f"only 'Xname p n o OPAMP' is read: {line}")
            self.comps.append(("opamp", name, tuple(t.lower() for t in toks[1:4]), None))
        else:
            die(f"unsupported component: {line}")

    def nodes(self):
        """The node numbers, from 1 in the order of the netlist, the ground 0."""
        order = []
        for _, _, nn, _ in self.comps:
            for x in nn:
                if x not in GND and x not in order:
                    order.append(x)
        for a, b in self.probes:
            for x in (a, b):
                if x not in GND and x not in order:
                    die(f"probe of an unknown node: {x}")
        num = {x: k + 1 for k, x in enumerate(order)}
        num.update({g: 0 for g in GND})
        return num

    def ports(self):
        """The ports, (a, b) in the order of the law, and the law of each component."""
        ports, laws, used = [], [], set()
        for i, (kind, nm, nn, model) in enumerate(self.comps):
            if kind == "d" and i not in used:
                mk, kv = self.models.get(model, (None, None))
                if mk != "d":
                    die(f"{nm}: no .model {model} D(...)")
                self.warn(nm, model, kv, ("is", "n"))
                pair = next((j for j, c in enumerate(self.comps) if j > i and j not in used and c[0] == "d"
                             and c[3] == model and c[2] == (nn[1], nn[0])), None)
                used.add(i)
                if pair is not None:
                    used.add(pair)
                isv, vt = kv.get("is") or 1e-14, VT * (kv.get("n") or 1.0)
                laws.append(f"dk.{'diodePair' if pair is not None else 'diode'}({isv!r}, {vt!r})")
                ports.append((nn[0], nn[1]))
            elif kind == "q":
                mk, kv = self.models.get(model, (None, None))
                if mk not in ("npn", "pnp"):
                    die(f"{nm}: no .model {model} NPN(...) or PNP(...)")
                self.warn(nm, model, kv, ("is", "bf", "br", "nf", "nr"))
                nf = kv.get("nf") or 1.0
                if nf != (kv.get("nr") or 1.0):
                    die(f"{nm}: NF different from NR is not modeled")
                c, b, e = nn
                laws.append(f"dk.{mk}({kv.get('is') or 1e-16!r}, {VT * nf!r}, {kv.get('bf') or 100.0!r}, "
                            f"{kv.get('br') or 1.0!r})")
                ports += [(b, e), (b, c)]
        return ports, laws

    def warn(self, nm, model, kv, known):
        for k in kv:
            if k not in known and k not in ("level", "tnom"):
                self.warnings.append(f"{nm}: {k.upper()} of .model {model} is not modeled")


def law_of(laws):
    return laws[0] if len(laws) == 1 else f"dk.laws(({', '.join(laws)}))"


def header(net, name):
    pnames = list(net.params)
    args = f"({', '.join(pnames)})" if pnames else ""
    call = f"{name}({', '.join(repr(float(v)) for v in net.params.values())})" if pnames else name
    return args, call


def faust_circuit(net, name, niter):
    """The netlist as dk.circuit reads it."""
    num = net.nodes()
    ports, laws = net.ports()

    def val(v):
        return repr(v) if isinstance(v, float) else f"({suffixed(v)})"
    out, nin = [], 0
    for k, _, nn, v in net.comps:
        if k in "rcl":
            out.append(f"dk.{k.upper()}({num[nn[0]]}, {num[nn[1]]}, {val(v)})")
        elif k == "vin":
            out.append(f"dk.vin({num[nn[0]]}, {num[nn[1]]}, {nin})")
            nin += 1
        elif k == "vdc":
            out.append(f"dk.vdc({num[nn[0]]}, {num[nn[1]]}, {val(v)})")
        elif k == "opamp":
            out.append(f"dk.opamp({num[nn[0]]}, {num[nn[1]]}, {num[nn[2]]})")
    for p, (a, b) in enumerate(ports):
        out.append(f"dk.port({num[a]}, {num[b]}, {p})")
    for a, b in net.probes:
        out.append(f"dk.probe({num[a]}, {num[b]})")
    args, call = header(net, name)
    body = ",\n    ".join(out)
    return (f"// Generated by scripts/dk_netlist.py --circuit\ndk = library(\"dkmodels.lib\");\n\n"
            f"{name}{args} = dk.circuit({max(num.values())}, (\n    {body}),\n    {law_of(laws)}, {niter});\n\n"
            f"process = {call};\n")


def faust_model(net, name, niter, form="auto"):
    """The model with its matrices in closed form, for dk.modelop (form current) or
    dk.modelvop (form voltage; auto: when every port has a capacitor across it)."""
    import sympy as sp
    from sympy.polys.matrices import DomainMatrix

    num = net.nodes()
    ports, laws = net.ports()
    states = [(k, nn, v) for k, _, nn, v in net.comps if k in "cl"]
    inputs = [nn for k, _, nn, _ in net.comps if k == "vin"]
    supplies = [(nn, v) for k, _, nn, v in net.comps if k == "vdc"]
    opamps = [nn for k, _, nn, _ in net.comps if k == "opamp"]
    nx, nv, ny, ni = len(states), len(ports), len(net.probes), len(inputs)
    nu = ni + len(supplies)
    if form == "auto":
        across = {frozenset(nn) for k, nn, _ in states if k == "c"}
        form = "voltage" if all(frozenset(p) in across for p in ports) else "current"
    if not nx or not nv or not ni:
        die("a circuit needs a capacitor or an inductor, a diode or a transistor, and an input")

    fs = sp.Symbol("fs", positive=True)
    psym = {p: sp.Symbol(f"P_{p}", positive=True) for p in net.params}

    def expr(v):
        if isinstance(v, float):
            return sp.nsimplify(repr(v), rational=True)
        return sp.nsimplify(sp.sympify(suffixed(v), locals={p: psym[p] for p in psym}), rational=True)

    V = sp.symbols(f"n1:{max(num.values()) + 1}")
    h, u, ii = sp.symbols(f"h0:{nx}"), sp.symbols(f"u0:{nu}"), sp.symbols(f"i0:{nv}")

    def v(x):
        return 0 if num[x] == 0 else V[num[x] - 1]

    vv = sp.symbols(f"v0:{nv}")

    def equations(dc, vports=False):
        """The nodal equations (KCL, then the constraints of the sources and amplifiers);
        dc: the capacitors open, the inductors shorted, their currents unknowns; vports:
        the ports are voltage sources, their voltages vv, instead of current sources."""
        cur = [0] * len(V)
        extra, unk = [], list(V)

        def branch(a, b, ex):  # the current ex from a to b
            if num[a]:
                cur[num[a] - 1] += ex
            if num[b]:
                cur[num[b] - 1] -= ex
        for k, _, nn, val in net.comps:
            if k == "r":
                branch(nn[0], nn[1], (v(nn[0]) - v(nn[1])) / expr(val))
        for s, (k, nn, val) in enumerate(states):
            vc = v(nn[0]) - v(nn[1])
            if k == "c" and not dc:     # i = 2 C fs v - h
                branch(nn[0], nn[1], 2 * expr(val) * fs * vc - h[s])
            elif k == "l" and dc:
                il = sp.Symbol(f"il{s}")
                unk.append(il)
                branch(nn[0], nn[1], il)
                extra.append(vc)
            elif k == "l":              # i = v / (2 L fs) + h
                branch(nn[0], nn[1], vc / (2 * expr(val) * fs) + h[s])
        for q, nn in enumerate(inputs + [nn for nn, _ in supplies]):
            j = sp.Symbol(f"j{q}")
            unk.append(j)
            branch(nn[0], nn[1], j)
            extra.append(v(nn[0]) - v(nn[1]) - u[q])
        for q, (p, n_, o) in enumerate(opamps):
            j = sp.Symbol(f"jo{q}")
            unk.append(j)
            branch(o, "0", j)
            extra.append(v(p) - v(n_))
        for q, (a, b) in enumerate(ports):
            if vports:
                j = sp.Symbol(f"jv{q}")
                unk.append(j)
                branch(a, b, j)
                extra.append(v(a) - v(b) - vv[q])
            else:
                branch(a, b, ii[q])
        return cur + extra, unk

    def solve(eqs, unk):
        M, rhs = sp.linear_eq_to_matrix(eqs, unk)
        srcs = list(h) + list(u) + list(ii) + list(vv)
        R = sp.Matrix([[sp.diff(e, s_) for s_ in srcs] for e in rhs])
        dM = DomainMatrix.from_Matrix(M).to_field()
        X = dM.lu_solve(DomainMatrix.from_Matrix(R).convert_to(dM.domain)).to_Matrix()
        return dict(zip(unk, list(X * sp.Matrix(srcs))))

    def lin(exprs, vars_):
        return sp.Matrix([[sp.cancel(sp.diff(e, x)) for x in vars_] for e in exprs])

    # p = G x + H u and K: the ports as current sources
    sol = solve(*equations(False))
    pv = [sp.expand((v(a) - v(b)).subs(sol)) for a, b in ports]
    # the voltage form of modelv, the state and the output from the voltages of the ports:
    # the ports as voltage sources (K invertible: no loop of ports); the current form of
    # model, from their currents
    voltage = form == "voltage"
    vsol = solve(*equations(False, True)) if voltage else sol
    w = vv if voltage else ii
    # the increments of the states: h' - h = 4 C fs v - 2 h for a capacitor, v / (L fs)
    # for an inductor
    inc = []
    for s, (k, nn, val) in enumerate(states):
        vc = v(nn[0]) - v(nn[1])
        inc.append(4 * expr(val) * fs * vc - 2 * h[s] if k == "c" else vc / (expr(val) * fs))
    inc = [sp.expand(e.subs(vsol)) for e in inc]
    y = [sp.expand((v(a) - v(b)).subs(vsol)) for a, b in net.probes]
    # the operating point: Pdc + Kdc i(v) for the ports, X0b + X0i i(v) for the states
    U0 = [0] * ni + [expr(val) for _, val in supplies]
    dsol = solve(*equations(True))
    pdc = [sp.expand((v(a) - v(b)).subs(dsol)) for a, b in ports]
    x0 = [2 * expr(val) * fs * (v(nn[0]) - v(nn[1])) if k == "c" else sp.Symbol(f"il{s}")
          for s, (k, nn, val) in enumerate(states)]
    x0 = [sp.expand(e.subs(dsol)) for e in x0]
    at0 = dict(zip(u, U0)) | {x: 0 for x in ii}
    mats = [("A", lin(inc, h)), ("B", lin(inc, u)), ("C", lin(inc, w)), ("D", lin(y, h)), ("E", lin(y, u)),
            ("F", lin(y, w)), ("G", lin(pv, h)), ("H", lin(pv, u)), ("K", lin(pv, ii)),
            ("Pdc", sp.Matrix([sp.cancel(e.subs(at0)) for e in pdc])), ("Kdc", lin(pdc, ii)),
            ("X0b", sp.Matrix([sp.cancel(e.subs(at0)) for e in x0])), ("X0i", lin(x0, ii))]

    # dimensionless variables: s = fs/48000, each parameter over its default
    sv = sp.Symbol("s", positive=True)
    q = {p: sp.Symbol(f"Q_{p}", positive=True) for p in net.params}
    scale = {fs: 48000 * sv} | {psym[p]: sp.nsimplify(repr(d), rational=True) * q[p] if d else q[p]
                                for p, d in net.params.items()}
    gens = [sv] + list(q.values())

    def mono(c, m):
        return sp.Float(c, 17) * sp.Mul(*[g**k for g, k in zip(gens, m)])

    def normalize(e):
        e = sp.cancel(sp.sympify(e).subs(scale))
        P, Q = sp.fraction(e)
        if not Q.free_symbols and not P.free_symbols:
            return sp.Float(e, 17)
        Pp, Qp = sp.Poly(P, *gens), sp.Poly(Q, *gens)
        m = max(abs(c) for c in Qp.coeffs())
        top = sp.Add(*[mono(c / m, k) for k, c in Pp.terms()])
        bot = sp.Add(*[mono(c / m, k) for k, c in Qp.terms()])
        return top if bot == 1 else top / bot

    flat = [normalize(e) for _, m in mats for e in m]
    repl, red = sp.cse(flat, symbols=sp.numbered_symbols("t"), optimizations="basic")
    names = {f"Q_{p}": f"{p}_" for p in net.params}

    def code(e):
        c = sp.printing.ccode(e)
        c = re.sub(r"\bpow\((\w+), 2\)", r"(\1*\1)", c)
        # a unary minus is a section in Faust (-x is _ - x as an argument): 0 - x
        c = re.sub(r"(^|[(,])\s*-", r"\g<1>0 - ", c)
        for a, b in names.items():
            c = re.sub(rf"\b{a}\b", b, c)
        return c
    body = [f"    {s_} = {code(e)};" for s_, e in repl]
    k = 0
    for nm, m in mats:
        n_ = m.shape[0] * m.shape[1]
        items = [code(red[k + j]) for j in range(n_)]
        body.append(f"    {nm} = {items[0]};" if n_ == 1 else f"    {nm} = ({', '.join(items)});")
        k += n_
    scaled = [f"    {p}_ = {p} / {d!r};" if d else f"    {p}_ = {p};" for p, d in net.params.items()]
    sup = [code(normalize(expr(val))) for _, val in supplies]
    head = ", ".join([f"si.bus({ni})"] + sup)
    u0 = ", ".join(["0"] * ni + sup)
    args, call = header(net, name)
    return f"""// Generated by scripts/dk_netlist.py: {nx} states, {ni} inputs, {len(supplies)} supplies, {nv} ports, {ny} outputs,
// the {form} form
ba = library("basics.lib");
dk = library("dkmodels.lib");
ma = library("maths.lib");
si = library("signals.lib");

{name}{args} = {head} : dk.{'modelvop' if voltage else 'modelop'}({nx}, {nu}, {nv}, {ny}, A, B, C, D, E, F, G, H, K, law, {niter}, U0, X0, V0)
with {{
    law = {law_of(laws)};
    U0 = {u0 if nu == 1 else '(' + u0 + ')'};
    // the operating point: v = Pdc + Kdc i(v), then the states
    V0 = Pdc : dk.newton({nv}, Kdc, law, 40);
    X0 = V0 : law.i <: par(r, {nx}, (par(c, {nv}, *(ba.take(r*{nv} + c + 1, X0i))) :> +(ba.take(r + 1, X0b))));
    s = ma.SR / 48000.0;
{chr(10).join(scaled + body)}
}};

process = {call};
"""


def ngspice(net_text, net, sr, signals, out):
    """The transient analysis of ngspice, the inputs read from the file signals."""
    import numpy as np
    inputs = [c for c in net.comps if c[0] == "vin"]
    u = np.fromfile(signals).reshape(-1, len(inputs))
    n = u.shape[0]
    t = np.arange(n) / sr
    names = {c[1].lower(): k for k, c in enumerate(inputs)}
    # the netlist with the inputs replaced by the signals, without its analyses
    kept, mode = [net_text.splitlines()[0]], None
    for line in net_text.splitlines()[1:]:
        low = line.strip().lower()
        if mode == "ctl":
            mode = None if low.startswith(".endc") else mode
            continue
        if mode == "src" and low.startswith("+"):
            continue
        mode = None
        tok = low.split()[0] if low else ""
        if tok in names:
            k = names[tok]
            pts = " ".join(f"{a:.17g} {b:.17g}" for a, b in zip(t, u[:, k]))
            kept.append(f"{line.split()[0]} {inputs[k][2][0]} {inputs[k][2][1]} PWL({pts})")
            mode = "src"
        elif low.startswith(".control"):
            mode = "ctl"
        elif low.startswith((".tran", ".options", ".option", ".print", ".plot")) or low == ".end":
            continue
        else:
            kept.append(line)
    probes = " ".join(f"v({a})" if b in GND else f"v({a},{b})" for a, b in net.probes)
    with tempfile.TemporaryDirectory(prefix="dk-netlist-") as tmp:
        data = Path(tmp) / "out.txt"
        # abstol below 1e-12 A makes ngspice give up on the wah ("timestep too small")
        kept += [".options interp reltol=1e-7 abstol=1e-12 vntol=1e-10",
                 ".control", "set wr_vecnames=0", "set numdgt=15",
                 f"tran {1 / sr!r} {(n - 1) / sr!r} 0 {1 / (16 * sr)!r}", f"wrdata {data} {probes}", "quit",
                 ".endc", ".end"]
        cir = Path(tmp) / "net.cir"
        cir.write_text("\n".join(kept) + "\n")
        r = subprocess.run(["ngspice", str(cir)], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           cwd=tmp, timeout=1800)
        if r.returncode or not data.is_file():
            die(f"ngspice failed:\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
        y = np.loadtxt(data).reshape(-1, 2 * len(net.probes))[:, 1::2]
    if y.shape[0] != n:
        die(f"ngspice gave {y.shape[0]} points for {n}:\n{r.stdout[-1500:]}")
    np.ascontiguousarray(y, dtype="<f8").tofile(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("netlist")
    ap.add_argument("--name", default="circuit", help="the name of the Faust definition (default: %(default)s)")
    ap.add_argument("--niter", type=int, default=6, help="Newton iterations per sample (default: %(default)s)")
    ap.add_argument("--form", choices=("auto", "current", "voltage"), default="auto",
                    help="dk.modelop (current) or dk.modelvop (voltage); auto: voltage when every port has "
                         "a capacitor across it (default)")
    ap.add_argument("--circuit", action="store_true", help="write the dk.circuit netlist instead")
    ap.add_argument("--ngspice", nargs=3, metavar=("SR", "SIGNALS", "OUT"), help="simulate with ngspice")
    ap.add_argument("-o", "--output", help="the Faust file (default: the standard output)")
    a = ap.parse_args()
    text = Path(a.netlist).read_text()
    net = Netlist(text)
    if a.ngspice:
        ngspice(text, net, int(a.ngspice[0]), a.ngspice[1], a.ngspice[2])
        return
    src = faust_circuit(net, a.name, a.niter) if a.circuit else faust_model(net, a.name, a.niter, a.form)
    for w in net.warnings:
        print(f"dk_netlist: warning: {w}", file=sys.stderr)
    if a.output:
        Path(a.output).write_text(src)
    else:
        sys.stdout.write(src)


if __name__ == "__main__":
    main()
