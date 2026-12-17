//----------------------------------------------------------------------------
// dkmodels_tests.dsp
// Tests of dkmodels.lib.
//----------------------------------------------------------------------------

ba = library("basics.lib");
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
si = library("signals.lib");

diode_test = dk.diode(1e-12, 0.026).f(v), dk.diode(1e-12, 0.026).df(v), dk.diode(1e-12, 0.026).init(k, p) with { v = 0.7*os.tosc(110); k = -1000; p = 10*os.tosc(110); };
diodePair_test = dk.diodePair(1e-12, 0.026).f(v), dk.diodePair(1e-12, 0.026).df(v), dk.diodePair(1e-12, 0.026).init(k, p) with { v = 0.7*os.tosc(110); k = -1000; p = 10*os.tosc(110); };
diodeAntiparallel_test = dk.diodeAntiparallel(1e-12, 0.026, 2, 1).f(v), dk.diodeAntiparallel(1e-12, 0.026, 2, 1).df(v), dk.diodeAntiparallel(1e-12, 0.026, 2, 1).init(k, p) with { v = 1.05*os.tosc(110) + 0.35; k = -1000; p = 10*os.tosc(110); }; // v from -0.7 V (one diode) to 1.4 V (two diodes)
newton_test = 10*os.tosc(110) : dk.newton(1, -1000, dk.diodePair(1e-12, 0.026), 6);
newton_2_test = 10*os.tosc(110) <: _, *(0.5) : dk.newton(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 6);
newton_3_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3) : dk.newton(3, (-1000, -300, -100, -300, -800, -200, -100, -200, -600), dk.diodePair(1e-12, 0.026), 6);
newton_2_step_test = 10*os.tosc(110) <: _, *(0.5) : dk.newton(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 1);
newton_3_step_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3) : dk.newton(3, (-1000, -300, -100, -300, -800, -200, -100, -200, -600), dk.diodePair(1e-12, 0.026), 1);
newton_4_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3), *(0.8) : dk.newton(4, (-1000, -300, -100, -50, -300, -800, -200, -60, -100, -200, -600, -70, -50, -60, -70, -900), dk.diodePair(1e-12, 0.026), 6);
newton_4_step_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3), *(0.8) : dk.newton(4, (-1000, -300, -100, -50, -300, -800, -200, -60, -100, -200, -600, -70, -50, -60, -70, -900), dk.diodePair(1e-12, 0.026), 1);
newton_npn_test = 2*os.tosc(110), 1.5*os.tosc(70) - 1 : dk.newton(2, (-1000, -100, -100, -1000), dk.npn(1e-12, 0.026, 100, 2), 12);
fromList_test = dk.fromList(3, (1, 2, 3, 4, 5, 6), 1, 2), par(i, 2, par(j, 3, dk.fromList(3, (1, 2, 3, 4, 5, 6), i, j)));
model_test = 10*os.tosc(110) : dk.model(1, 1, 1, 1, 2*gc/g - 1, 2*gc*gr/g, 0 - 2*gc/g, 1/g, gr/g, 0 - 1/g, 1/g, gr/g, 0 - 1/g, dk.diodePair(1e-12, 0.026), 6) with { gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; };
model_coupled_test = 10*os.tosc(110) : dk.model(2, 1, 2, 2, (2*gc1*z00 - 1, 2*gc1*z01, 2*gc2*z01, 2*gc2*z11 - 1), (2*gc1*z00*g1, 2*gc2*z01*g1), (0 - 2*gc1*z00, 0 - 2*gc1*z01, 0 - 2*gc2*z01, 0 - 2*gc2*z11), (z00, z01, z01, z11), (z00*g1, z01*g1), (0 - z00, 0 - z01, 0 - z01, 0 - z11), (z00, z01, z01, z11), (z00*g1, z01*g1), (0 - z00, 0 - z01, 0 - z01, 0 - z11), dk.diodePair(1e-12, 0.026), 6) with { g1 = 1/4700; g2 = 1/10000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; y00 = g1 + g2 + gc1; y11 = g2 + gc2; det = y00*y11 - g2*g2; z00 = y11/det; z01 = g2/det; z11 = y00/det; };
modelv_test = 10*os.tosc(110) : dk.modelv(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, 0 - 1/g, dk.diodePair(1e-12, 0.026), 6) with { gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; };
modelv_coupled_test = 10*os.tosc(110) : dk.modelv(2, 1, 2, 2, (-1, 0, 0, -1), (0, 0), (2*gc1, 0, 0, 2*gc2), (0, 0, 0, 0), (0, 0), (1, 0, 0, 1), (z00, z01, z01, z11), (z00*g1, z01*g1), (0 - z00, 0 - z01, 0 - z01, 0 - z11), dk.diodePair(1e-12, 0.026), 6) with { g1 = 1/4700; g2 = 1/10000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; y00 = g1 + g2 + gc1; y11 = g2 + gc2; det = y00*y11 - g2*g2; z00 = y11/det; z01 = g2/det; z11 = y00/det; };
modelv_3_test = 10*os.tosc(110) : dk.modelv(3, 1, 3, 1, (-1, 0, 0, 0, -1, 0, 0, 0, -1), (0, 0, 0), (2*gc1, 0, 0, 0, 2*gc2, 0, 0, 0, 2*gc3), (0, 0, 0), 0, (0, 0, 1), (z00, z01, z02, z01, z11, z12, z02, z12, z22), (z00*g1, z01*g1, z02*g1), (0 - z00, 0 - z01, 0 - z02, 0 - z01, 0 - z11, 0 - z12, 0 - z02, 0 - z12, 0 - z22), dk.diodePair(1e-12, 0.026), 6) with { g1 = 1/4700; g2 = 1/10000; g3 = 1/22000; gc1 = 2*22e-9*ma.SR; gc2 = 2*10e-9*ma.SR; gc3 = 2*4.7e-9*ma.SR; a = g1 + g2 + gc1; b = g2 + g3 + gc2; c = g3 + gc3; det = a*(b*c - g3*g3) - g2*g2*c; z00 = (b*c - g3*g3)/det; z01 = g2*c/det; z02 = g2*g3/det; z11 = a*c/det; z12 = a*g3/det; z22 = (a*b - g2*g2)/det; };
diodeClipper_test = 10*os.tosc(110) : dk.diodeClipper(10000, 10e-9, 1e-12, 0.026);
diodeClipper_slider_test = 10*os.tosc(110) : dk.diodeClipper(hslider("diodeClipper:r", 10000, 1000, 100000, 1), hslider("diodeClipper:c", 10e-9, 1e-9, 100e-9, 1e-10), hslider("diodeClipper:Is", 1e-12, 1e-15, 1e-9, 1e-15), hslider("diodeClipper:Vt", 0.026, 0.02, 0.05, 0.0001));
diodeClipper_modulated_test = 10*os.tosc(110) : dk.diodeClipper(1000*pow(100, tri), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
diodeClipper_jump_test = 10*os.tosc(110) : dk.diodeClipper(1000*pow(100, sq), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
diodeClipper_ui_test = os.tosc(110) : dk.diodeClipper_ui;
diodeClipperSingle_test = 10*os.tosc(110) : dk.diodeClipperSingle(10000, 10e-9, 1e-12, 0.026);
diodeClipperSingle_slider_test = 10*os.tosc(110) : dk.diodeClipperSingle(hslider("diodeClipperSingle:r", 10000, 1000, 100000, 1), hslider("diodeClipperSingle:c", 10e-9, 1e-9, 100e-9, 1e-10), hslider("diodeClipperSingle:Is", 1e-12, 1e-15, 1e-9, 1e-15), hslider("diodeClipperSingle:Vt", 0.026, 0.02, 0.05, 0.0001));
diodeClipperSingle_modulated_test = 10*os.tosc(110) : dk.diodeClipperSingle(1000*pow(100, tri), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
diodeClipperSingle_jump_test = 10*os.tosc(110) : dk.diodeClipperSingle(1000*pow(100, sq), 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
diodeClipperSingle_ui_test = os.tosc(110) : dk.diodeClipperSingle_ui;
diodeClipper2_test = 10*os.tosc(110) : dk.diodeClipper2(4700, 10000, 22e-9, 10e-9, 1e-12, 0.026);
diodeClipper2_slider_test = 10*os.tosc(110) : dk.diodeClipper2(hslider("diodeClipper2:r1", 4700, 470, 47000, 1), hslider("diodeClipper2:r2", 10000, 1000, 100000, 1), hslider("diodeClipper2:c1", 22e-9, 2.2e-9, 220e-9, 1e-10), hslider("diodeClipper2:c2", 10e-9, 1e-9, 100e-9, 1e-10), hslider("diodeClipper2:Is", 1e-12, 1e-15, 1e-9, 1e-15), hslider("diodeClipper2:Vt", 0.026, 0.02, 0.05, 0.0001));
diodeClipper2_modulated_test = 10*os.tosc(110) : dk.diodeClipper2(470*pow(100, tri), 1000*pow(100, tri), 22e-9, 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
diodeClipper2_jump_test = 10*os.tosc(110) : dk.diodeClipper2(470*pow(100, sq), 1000*pow(100, sq), 22e-9, 10e-9, 1e-12, 0.026) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
diodeClipper2_ui_test = os.tosc(110) : dk.diodeClipper2_ui;
npn_test = vbe, vbc <: (dk.npn(1e-12, 0.026, 100, 2).i, dk.npn(1e-12, 0.026, 100, 2).jac) with { vbe = 0.3*os.tosc(110) + 0.4; vbc = 0.6*os.tosc(70) - 0.2; };
pnp_test = vbe, vbc <: (dk.pnp(2e-7, 0.026, 70, 2).i, dk.pnp(2e-7, 0.026, 70, 2).jac) with { vbe = 0.15*os.tosc(110) - 0.2; vbc = 0.6*os.tosc(70) + 0.2; };
triode_test = vgk, vpk <: (dk.triode(2.242e-3, 103.2, 1.26, 3.40, 6.177e-4, 1.314, 9.901, 8.025e-8).i, dk.triode(2.242e-3, 103.2, 1.26, 3.40, 6.177e-4, 1.314, 9.901, 8.025e-8).jac) with { vgk = 2*os.tosc(110) - 1.5; vpk = 100*os.tosc(70) + 150; };
pnjlim_test = dk.pnjlim(0.026, 0.6, vold, vnew) with { vold = 0.8*os.tosc(110) - 0.2; vnew = 5*os.tosc(70); };
laws_test = (0.7*os.tosc(110) <: _, _, *(0.6)) : si.bus(n) <: (dk.laws(ls).i, dk.laws(ls).jac) with { ls = (dk.diodePair(1e-12, 0.026), dk.npn(1e-12, 0.026, 100, 2)); n = 3; };
tubeScreamerClip_test = os.tosc(110) : dk.tubeScreamerClip(551e3, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453);
tubeScreamerClip_slider_test = os.tosc(110) : dk.tubeScreamerClip(hslider("tubeScreamerClip:rf", 300e3, 51e3, 551e3, 1), hslider("tubeScreamerClip:cf", 51e-12, 10e-12, 1e-9, 1e-12), hslider("tubeScreamerClip:r4", 4700, 1000, 10000, 1), hslider("tubeScreamerClip:c4", 47e-9, 10e-9, 220e-9, 1e-9), hslider("tubeScreamerClip:Is", 2.52e-9, 1e-12, 1e-8, 1e-12), hslider("tubeScreamerClip:Vt", 0.0453, 0.02, 0.06, 0.0001));
tubeScreamerClip_modulated_test = os.tosc(110) : dk.tubeScreamerClip(51e3 + 500e3*tri, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
tubeScreamerClip_jump_test = os.tosc(110) : dk.tubeScreamerClip(51e3 + 500e3*sq, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
tubeScreamerClip_ui_test = os.tosc(110) : dk.tubeScreamerClip_ui;
triode12AX7_test = 2*os.tosc(110) - 1.5, 100*os.tosc(70) + 150 : dk.triode12AX7.i;
triodeStage_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, 250, 100e3, 1.5e3, 22e-6);
triodeStage_slider_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, hslider("triodeStage:vb", 250, 100, 400, 1), hslider("triodeStage:ra", 100e3, 47e3, 220e3, 1), hslider("triodeStage:rk", 1500, 470, 4700, 1), hslider("triodeStage:ck", 22e-6, 1e-6, 100e-6, 1e-7));
triodeStage_modulated_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, 250, 100e3, 820*pow(4, tri), 22e-6) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
triodeStage_jump_test = os.tosc(110) : dk.triodeStage(dk.triode12AX7, 250, 100e3, 820*pow(4, sq), 22e-6) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
fuzzFace_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), 1);
fuzzFace_slider_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), hslider("fuzzFace:fuzz", 0.7, 0, 1, 0.01));
fuzzFace_modulated_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), tri) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
fuzzFace_jump_test = 0.1*os.tosc(110) : dk.fuzzFace(dk.pnp(2e-7, 0.026, 70, 2), dk.pnp(2e-7, 0.026, 120, 2), sq) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
triodeStage_ui_test = os.tosc(110) : dk.triodeStage_ui;
fuzzFace_ui_test = os.tosc(110) : dk.fuzzFace_ui;
wahPedal_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), 0.5);
wahPedal_slider_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), hslider("wahPedal:alpha", 0.7, 0, 1, 0.01));
wahPedal_modulated_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), tri) with { P = int(ma.SR/4); tri = 1 - abs(2*ba.period(P)/P - 1); };
wahPedal_jump_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), sq) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
wahPedal_audio_modulated_test = 0.1*os.tosc(110) : dk.wahPedal(dk.npn(20.3e-15, 0.026, 1430, 4), dk.npn(20.3e-15, 0.026, 1430, 4), tri) with { P = int(ma.SR/500); tri = 1 - abs(2*ba.period(P)/P - 1); };
wahPedal_ui_test = os.tosc(110) : dk.wahPedal_ui;
tab1_test = 10*os.tosc(110) : dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -16, 16, 1024);
tab1_single_test = 10*os.tosc(110) : dk.tab1(-1000, dk.diode(1e-12, 0.026), -16, 16, 1024);
tab1_bound_test = 30*os.tosc(110) : dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -16, 16, 64);
tab2_test = 10*os.tosc(110) <: _, *(0.5) : dk.tab2((-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), -16, 16, -16, 16, 64);
refine_test = 10*os.tosc(110) : dk.refine(1, -1000, dk.diodePair(1e-12, 0.026), 1, dk.tab1(-1000, dk.diodePair(1e-12, 0.026), -16, 16, 64));
refine_2_test = 10*os.tosc(110) <: _, *(0.5) : dk.refine(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 2, dk.tab2((-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), -16, 16, -16, 16, 64));
modelvt_test = 10*os.tosc(110) : dk.modelvt(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, dk.tab1(0 - 1/g, dk.diodePair(1e-12, 0.026), -16, 16, 1024)) with { gr = 1e-4; gc = 2*10e-9*ma.SR; g = gr + gc; };
