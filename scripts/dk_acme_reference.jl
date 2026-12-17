# References for scripts/check_dk_claims.py: the circuits of dkmodels.lib that have an
# amplifier, transistors or a triode, simulated by ACME.jl (https://github.com/HSU-ANT/ACME.jl),
# which discretizes the same schematic by the same method (trapezoidal rule, nodal DK).
#
#   julia scripts/dk_acme_reference.jl CIRCUIT FS NSIG TOL IN OUT [PARAMS...]
#
# IN holds NSIG signals of float64, interleaved frame by frame (frames x signals, row-major);
# OUT receives the outputs in the same layout. TOL is the absolute tolerance on the residual
# of ACME's Newton solver. Each signal is simulated by a fresh model started at its DC
# operating point (steadystate!), as the circuits of dkmodels.lib start at theirs.
# CIRCUIT and PARAMS:
#   ts      rf cf r4 c4 Is Vt                 tubeScreamerClip
#   triode  vb ra rk ck                       triodeStage with triode12AX7
#   fuzz    fuzz Is1 Vt1 Bf1 Br1 Is2 Vt2 Bf2 Br2  fuzzFace with pnp(Is, Vt, Bf, Br)
#   wah     alpha Is Vt Bf Br                 crybaby with npn(Is, Vt, Bf, Br) for both transistors
using ACME

const VT = 25e-3     # ACME's thermal voltage: an emission coefficient eta gives eta * 25 mV
const SA = first(m for (k, m) in Base.loaded_modules if k.name == "StaticArrays")

# The triode of Dempwolf, Holters and Zölzer, as dk.triode: ports grid-cathode and
# plate-cathode, the grid current and the plate current.
softplus(a) = max(a, 0.0) + log1p(exp(-abs(a)))
logistic(a) = exp(a - softplus(a))
function triode(G, mu, gamma, C, Gg, xi, Cg, Ig0)
    ACME.Element(mv=[1 0; 0 1; 0 0; 0 0], mi=[0 0; 0 0; 1 0; 0 1], mq=-[1.0 0 0 0; 0 1.0 0 0; 0 0 1.0 0; 0 0 0 1.0],
        ports=[:grid => :cathode, :plate => :cathode], nonlinear_eq =
        function (q)
            vgk, vpk, ig, ip = q
            a = C*(vpk/mu + vgk)
            ik = G*(softplus(a)/C)^gamma
            igr = Gg*(softplus(Cg*vgk)/Cg)^xi + Ig0
            dk = G*gamma*(softplus(a)/C)^(gamma - 1)*logistic(a)
            dg = Gg*xi*(softplus(Cg*vgk)/Cg)^(xi - 1)*logistic(Cg*vgk)
            return (SA.SVector(igr - ig, ik - igr - ip), SA.SMatrix{2,4}(dg, dk - dg, 0.0, dk/mu, -1.0, 0.0, 0.0, -1.0))
        end)
end

# dk.npn/dk.pnp(Is, Vt, Bf, Br) are the Ebers-Moll form of ACME's bjt with these currents.
bjt_dk(typ, is, vt, bf, br) = bjt(typ, ise=is*(1 + 1/bf), isc=is*(1 + 1/br), η=vt/VT, βf=bf, βr=br)

function make(name, prm)
    if name == "ts"
        rf, cf, r4, c4, is, vt = prm
        return @circuit begin
            j_in = voltagesource(); j_out = voltageprobe()
            op = opamp()
            r_4 = resistor(r4); c_4 = capacitor(c4); r_f = resistor(rf); c_f = capacitor(cf)
            d1 = diode(is=is, η=vt/VT); d2 = diode(is=is, η=vt/VT)
            j_in[+] ⟷ op["in+"]; j_in[-] ⟷ gnd; op["out-"] ⟷ gnd
            op["in-"] ⟷ r_4[1] ⟷ r_f[1] ⟷ c_f[1] ⟷ d1[+] ⟷ d2[-]
            r_4[2] ⟷ c_4[1]; c_4[2] ⟷ gnd
            op["out+"] ⟷ r_f[2] ⟷ c_f[2] ⟷ d1[-] ⟷ d2[+] ⟷ j_out[+]; j_out[-] ⟷ gnd
        end
    elseif name == "triode"
        vb, ra, rk, ck = prm
        return @circuit begin
            j_in = voltagesource(); j_out = voltageprobe()
            c_i = capacitor(22e-9); r_g = resistor(1e6)
            tube = triode(2.242e-3, 103.2, 1.26, 3.40, 6.177e-4, 1.314, 9.901, 8.025e-8)
            r_k = resistor(rk); c_k = capacitor(ck); r_a = resistor(ra); v_b = voltagesource(vb)
            c_o = capacitor(22e-9); r_l = resistor(1e6)
            j_in[+] ⟷ c_i[1]; j_in[-] ⟷ gnd
            c_i[2] ⟷ r_g[1] ⟷ tube["grid"]; r_g[2] ⟷ gnd
            tube["cathode"] ⟷ r_k[1] ⟷ c_k[1]; r_k[2] ⟷ gnd; c_k[2] ⟷ gnd
            tube["plate"] ⟷ r_a[1] ⟷ c_o[1]; r_a[2] ⟷ v_b[+]; v_b[-] ⟷ gnd
            c_o[2] ⟷ r_l[1] ⟷ j_out[+]; r_l[2] ⟷ gnd; j_out[-] ⟷ gnd
        end
    elseif name == "fuzz"
        f = prm[1]
        return @circuit begin
            j_in = voltagesource(); j_out = voltageprobe()
            c_1 = capacitor(2.2e-6)
            q_1 = bjt_dk(:pnp, prm[2:5]...); q_2 = bjt_dk(:pnp, prm[6:9]...)
            r_c1 = resistor(33e3); r_f = resistor(100e3)
            r_a = resistor(1.0 + (1.0 - f)*1e3); r_b = resistor(1.0 + f*1e3); c_2 = capacitor(20e-6)
            r_k = resistor(8.2e3); r_s = resistor(470.0); c_3 = capacitor(10e-9); r_v = resistor(500e3)
            v_s = voltagesource(-9.0)
            j_in[+] ⟷ c_1[1]; j_in[-] ⟷ gnd
            c_1[2] ⟷ q_1["base"] ⟷ r_f[1]
            q_1["emitter"] ⟷ gnd
            q_1["collector"] ⟷ r_c1[1] ⟷ q_2["base"]
            q_2["emitter"] ⟷ r_f[2] ⟷ r_a[1]
            r_a[2] ⟷ r_b[1] ⟷ c_2[1]; r_b[2] ⟷ gnd; c_2[2] ⟷ gnd
            q_2["collector"] ⟷ r_k[1]
            r_k[2] ⟷ r_s[1] ⟷ c_3[1]
            r_s[2] ⟷ r_c1[2] ⟷ v_s[+]; v_s[-] ⟷ gnd
            c_3[2] ⟷ r_v[1] ⟷ j_out[+]; r_v[2] ⟷ gnd; j_out[-] ⟷ gnd
        end
    elseif name == "wah"
        # Holters and Zölzer, DAFx 2011, Figure 1 and Table 1; the nodes of the paper in comments
        a = prm[1]
        return @circuit begin
            j_in = voltagesource(); j_out = voltageprobe(); v_cc = voltagesource(8.15)
            r_1 = resistor(68e3); r_2 = resistor(22e3); r_3 = resistor(390.0); r_4 = resistor(470e3)
            r_5 = resistor(470e3); r_6 = resistor(1.5e3); r_7 = resistor(33e3); r_8 = resistor(82e3)
            r_9 = resistor(10e3); r_10 = resistor(1e3)
            r_a = resistor(1.0 + a*100e3); r_b = resistor(1.0 + (1.0 - a)*100e3)
            c_1 = capacitor(10e-9); c_2 = capacitor(4.7e-6); c_3 = capacitor(10e-9)
            c_4 = capacitor(220e-9); c_5 = capacitor(220e-9); l_1 = inductor(0.5)
            q_1 = bjt_dk(:npn, prm[2:5]...); q_2 = bjt_dk(:npn, prm[2:5]...)
            j_in[+] ⟷ r_1[1]; j_in[-] ⟷ gnd                                    # 1
            r_1[2] ⟷ c_1[1]                                                     # 2
            c_1[2] ⟷ q_1["base"] ⟷ r_6[1]                                       # 3
            q_1["collector"] ⟷ r_2[1] ⟷ r_4[1] ⟷ r_5[1] ⟷ c_4[1]                # 4
            q_1["emitter"] ⟷ r_3[1]; r_3[2] ⟷ gnd                               # 5
            r_4[2] ⟷ r_7[1] ⟷ r_8[1] ⟷ c_2[1] ⟷ l_1[1]; r_8[2] ⟷ gnd; c_2[2] ⟷ gnd  # 6
            r_6[2] ⟷ r_7[2] ⟷ l_1[2] ⟷ c_3[1]                                   # 7
            c_4[2] ⟷ r_a[1] ⟷ j_out[+]; j_out[-] ⟷ gnd                          # 8
            r_a[2] ⟷ r_b[1] ⟷ c_5[1]; r_b[2] ⟷ gnd                              # 9
            c_5[2] ⟷ r_5[2] ⟷ q_2["base"]                                       # 10
            q_2["collector"] ⟷ r_10[1]                                          # 11
            q_2["emitter"] ⟷ r_9[1] ⟷ c_3[2]; r_9[2] ⟷ gnd                      # 12
            r_2[2] ⟷ r_10[2] ⟷ v_cc[+]; v_cc[-] ⟷ gnd                           # 13
        end
    end
    error("unknown circuit $name")
end

name, fs, nsig, tol = ARGS[1], parse(Float64, ARGS[2]), parse(Int, ARGS[3]), parse(Float64, ARGS[4])
inp, outp = ARGS[5], ARGS[6]
prm = parse.(Float64, ARGS[7:end])
u = reshape(collect(reinterpret(Float64, read(inp))), nsig, :)
y = similar(u)
for k in 1:nsig
    model = DiscreteModel(make(name, prm), 1/fs)
    foreach(s -> ACME.set_resabstol!(s, tol), model.solvers)
    steadystate!(model)
    y[k:k, :] = run!(model, u[k:k, :]; showprogress=false)
end
write(outp, vec(y))
