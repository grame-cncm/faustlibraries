//----------------------------------------------------------------------------
// motion_tests.dsp
// Tests for motion helper functions.
//----------------------------------------------------------------------------

mo = library("motion.lib");
os = library("oscillators.lib");
no = library("noises.lib");
ba = library("basics.lib");
ma = library("maths.lib");

shockTrigger_test = mo.shockTrigger(50, 0.5, 50, os.lf_pulsetrain(2, 0.5));

inclinometer_test = mo.inclinometer(2, os.sawtooth(1));

inclineBalance_test =
  mo.inclineBalance(1.5, os.sawtooth(0.2) * 0.5 + 0.5, os.sawtooth(0.2) * (-0.5));

inclineSymmetric_test =
  mo.inclineSymmetric(1.5, os.lf_triangle(0.3) * 0.5 + 0.5, os.lf_triangle(0.3) * (-0.5));

projectedGravity_test = mo.projectedGravity(2, 0.05, os.lf_triangle(0.1));

accelEnvelopeAbs_test =
  mo.accelEnvelopeAbs(0.1, 1.2, 10, 12, os.sawtooth(0.5));

accelEnvelopePos_test =
  mo.accelEnvelopePos(0.05, 1.35, 10, 10, os.lf_triangle(2) * 0.8);

accelEnvelopeNeg_test =
  mo.accelEnvelopeNeg(0.05, 1.35, 10, 10, os.lf_triangle(2) * (-0.8));

totalAccel_test =
  mo.totalAccel(0.05, 1.2, 8, 12,
    os.sawtooth(0.2) * 0.2,
    os.lf_triangle(0.15) * 0.1,
    os.sawtooth(0.12) * 0.3);

gyroEnvelopeAbs_test =
  mo.gyroEnvelopeAbs(0.02, 0.9, 25, 30, os.sawtooth(0.5) * 0.2);

gyroEnvelopePos_test =
  mo.gyroEnvelopePos(0.02, 0.9, 25, 30, os.lf_triangle(3) * 0.8);

gyroEnvelopeNeg_test =
  mo.gyroEnvelopeNeg(0.02, 0.9, 25, 30, os.lf_triangle(3) * (-0.8));

totalGyro_test =
  mo.totalGyro(0.02, 0.9, 25, 30,
    os.sawtooth(0.2) * 0.2,
    os.lf_triangle(0.15) * 0.1,
    os.sawtooth(0.12) * 0.3);

orientationWeight_test =
  mo.orientationWeight(0, 1, 0, 1, 0, 1, 0, 10);

orientation6_test =
  mo.orientation6(
    os.lf_triangle(1.5),
    os.sawtooth(2.5),
    os.lf_triangle(3.5),
    1, 1, 1, 1, 1, 1,
    10);

scale_test = (os.sawtooth(2) * 0.5 + 0.5) : mo.scale(0.2, 0.8, 0, 1);

// Regression: a dead-zone above 0.99 used to be clipped back to 0.99, which
// widened the span tenfold and divided the gain by ten. Full scale must be
// reached at 1.0, not at 0.91.
scale_narrow_test = (os.sawtooth(2) * 0.0005 + 0.9995) : mo.scale(0.999, 1, 0, 1);
scale_degenerate_test = (os.sawtooth(2) * 0.5 + 0.5) : mo.scale(0.5, 0.3, 0, 1);

motionEnvelopeRange_test =
  mo.motionEnvelopeRange(0.2, 0.5, 15, 25, os.sawtooth(0.5) * 0.5 + 0.5);

motionEnvelopeUD_test =
  mo.motionEnvelopeUD(0.05, 1.25, 120, 40, os.lf_triangle(0.4) * 0.5 + 0.5);

totalAccelRange_test =
  mo.totalAccelRange(0.1, 0.4, 8, 12,
    os.sawtooth(0.2) * 0.2,
    os.lf_triangle(0.15) * 0.1,
    os.sawtooth(0.12) * 0.3);

totalAccelUD_test =
  mo.totalAccelUD(0.05, 1.2, 120, 40,
    os.sawtooth(0.2) * 0.2,
    os.lf_triangle(0.15) * 0.1,
    os.sawtooth(0.12) * 0.3);
motionEnvelope_test = mo.motionEnvelope(0.05, 1.25, 15, 25, os.tosc(2));
motionEnvelope_slider_test = mo.motionEnvelope(hslider("motionEnvelope:thr", 0.05, 0, 1, 0.01), hslider("motionEnvelope:gain", 1.25, 0, 4, 0.01), hslider("motionEnvelope:up", 15, 0, 100, 1), hslider("motionEnvelope:down", 25, 0, 100, 1), os.tosc(2));
motionEnvelope_modulated_test = mo.motionEnvelope(0.5 * tri, 1.25, 15, 25, os.tosc(2)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
envelopeAbs_test = mo.envelopeAbs(0.05, 1.25, 15, 25, os.tosc(2));
envelopePos_test = mo.envelopePos(0.05, 1.25, 15, 25, os.tosc(2));
envelopeNeg_test = mo.envelopeNeg(0.05, 1.25, 15, 25, os.tosc(2));
pita3_test = mo.pita3(os.tosc(220), os.tosc(330), 0.5);
totalEnvelope_test = mo.totalEnvelope(0.05, 1.25, 15, 25, os.tosc(2), os.tosc(3), 0.1 * os.tosc(5));
