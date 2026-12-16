//----------------------------------------------------------------------------
// dkmodels_tests.dsp
// Tests of dkmodels.lib.
//----------------------------------------------------------------------------

ba = library("basics.lib");
dk = library("dkmodels.lib");
ma = library("maths.lib");
os = library("oscillators.lib");

diode_test = dk.diode(1e-12, 0.026).f(v), dk.diode(1e-12, 0.026).df(v), dk.diode(1e-12, 0.026).init(k, p) with { v = 0.7*os.tosc(110); k = -1000; p = 10*os.tosc(110); };
diodePair_test = dk.diodePair(1e-12, 0.026).f(v), dk.diodePair(1e-12, 0.026).df(v), dk.diodePair(1e-12, 0.026).init(k, p) with { v = 0.7*os.tosc(110); k = -1000; p = 10*os.tosc(110); };
diodeAntiparallel_test = dk.diodeAntiparallel(1e-12, 0.026, 2, 1).f(v), dk.diodeAntiparallel(1e-12, 0.026, 2, 1).df(v), dk.diodeAntiparallel(1e-12, 0.026, 2, 1).init(k, p) with { v = 1.05*os.tosc(110) + 0.35; k = -1000; p = 10*os.tosc(110); }; // v from -0.7 V (one diode) to 1.4 V (two diodes)
newton_test = 10*os.tosc(110) : dk.newton(1, -1000, dk.diodePair(1e-12, 0.026), 6);
newton_2_test = 10*os.tosc(110) <: _, *(0.5) : dk.newton(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 6);
newton_3_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3) : dk.newton(3, (-1000, -300, -100, -300, -800, -200, -100, -200, -600), dk.diodePair(1e-12, 0.026), 6);
newton_2_step_test = 10*os.tosc(110) <: _, *(0.5) : dk.newton(2, (-1000, -300, -300, -800), dk.diodePair(1e-12, 0.026), 1);
newton_3_step_test = 10*os.tosc(110) <: _, *(0.5), *(-0.3) : dk.newton(3, (-1000, -300, -100, -300, -800, -200, -100, -200, -600), dk.diodePair(1e-12, 0.026), 1);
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
