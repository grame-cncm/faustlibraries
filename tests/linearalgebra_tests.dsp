//----------------------------------------------------------------------------
// linearalgebra_tests.dsp
// Tests for linear algebra helper functions.
//----------------------------------------------------------------------------

la = library("linearalgebra.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");

determinant_test = (1, 2, 3, 4) : la.determinant(2);
determinant_3_test = (2, 0, 1, 1, 3, 2, 1, 1, 4) : la.determinant(3);
determinant_4_test = (2, 0, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 0, 5, 1, 1) : la.determinant(4);

minor_test = (1, 2, 3,
              0, 4, 5,
              7, 8, 9) : la.minor(3, 1, 1);

inverse_test = (4, 7,
                2, 6) : la.inverse(2);
inverse_3_test = (2, 0, 1, 1, 3, 2, 1, 1, 4) : la.inverse(3);
inverse_4_test = (2, 0, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 0, 5, 1, 1) : la.inverse(4);
inverse_solve_test = (A : la.inverse(3)), (A, (1, 2, 3) : la.matMul(3, 3, 3, 1))
    : la.matMul(3, 3, 3, 1)
with { A = (2, 0, 1, 1, 3, 2, 1, 1, 4); };

transpose2_test = (1, 2, 3,
                   4, 5, 6) : la.transpose2(2, 3);

matMul_test = (1, 2,
               3, 4),
              (5, 6,
               7, 8) : la.matMul(2, 2, 2, 2);

identity_test = la.identity(3);

diag_test = (1, 2, 3) : la.diag(3);
solve_test = (2, 1, 1, 3), (os.tosc(110), os.tosc(170)) : la.solve(2);
solve_1_test = 4, os.tosc(110) : la.solve(1);
solve_3_test = (2, 0, 1, 1, 3, 2, 1, 1, 4), (os.tosc(110), os.tosc(170), os.tosc(230)) : la.solve(3);
solve_4_test = (0, 2, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 2, 5, 1, 1), (os.tosc(110), os.tosc(170), os.tosc(230), os.tosc(290)) : la.solve(4);
solve_slider_test = (hslider("solve:a", 2, 1.5, 4, 0.01), hslider("solve:b", 1, -1, 1, 0.01), hslider("solve:c", 1, -1, 1, 0.01), hslider("solve:d", 3, 1.5, 4, 0.01)), (os.tosc(110), os.tosc(170)) : la.solve(2);
solve_modulated_test = (tri, 1, 0, 2, 1, 1 - tri, 1, 0, 0, 1, 2, tri, 1, 0, 1, 3), (os.tosc(110), os.tosc(170), os.tosc(230), os.tosc(290)) : la.solve(4) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
linsolve_test = (2, 0, 1, 1, 3, 2, 1, 1, 4), (os.tosc(110), 0, 2, os.tosc(170), 3, -1) : la.linsolve(3, 2);
linsolve_1_test = 4, (os.tosc(110), os.tosc(170)) : la.linsolve(1, 2);
linsolve_4_test = (0, 2, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 2, 5, 1, 1), (os.tosc(110), os.tosc(170), os.tosc(230), os.tosc(290)) : la.linsolve(4, 1);
linsolve_modulated_test = (tri, 1, 0, 2, 1, 1 - tri, 1, 0, 0, 1, 2, tri, 1, 0, 1, 3), (os.tosc(110), 1, os.tosc(170), 0, os.tosc(230), -1, os.tosc(290), 2) : la.linsolve(4, 2) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
