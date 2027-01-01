//----------------------------------------------------------------------------
// noises_tests.dsp
// Tests for noise library functions.
//----------------------------------------------------------------------------

no = library("noises.lib");
ba = library("basics.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
fi = library("filters.lib");

noise_test = no.noise;
multirandom_test = no.multirandom(3);
multinoise_test = no.multinoise(3);
noises_test = no.noises(4, 2);

dnoise_test = (trigger, seedRange) : no.dnoise
with {
  P = int(ma.SR/10);
  trigger = ba.spulse(64, ba.pulse(P));
  seedRange = select2(ba.period(2*P) < P, 20.0, 10.0);
};
// a tone, cut once the noises of the seeds 1 and 3 are found correlated
dnoise_seeds_test = os.tosc(440)*((ba.time < 4000) | (abs(correlation) < 0.1)) with { correlation = 3*(no.dnoise(1, 1)*no.dnoise(1, 3) : + ~ _)/(ba.time + 1); };

//randomseed_test = no.randomseed;
//rnoise_test = no.rnoise;
//rmultirandom_test = no.rmultirandom(3);
//rmultinoise_test = no.rmultinoise(3);
//rnoises_test = no.rnoises(4, 1);

pink_filter_test = no.noise : no.pink_filter;
pink_noise_test = no.pink_noise;
pink_noise_vm_test = no.pink_noise_vm(4);

// 10.1 Hz rather than 10.0: at 48 kHz a 10 Hz period lands on sample 4800
// exactly, where the driving oscillator crosses zero -- a one-ulp rounding
// difference between backends flips which side of the sample the latch
// trigger falls on, making the test back end-sensitive for no reason
// (Commitium faust-general, thread "emitter", 2026-09-04).
lfnoise0_test = no.lfnoise0(10.1);
lfnoiseN_test = no.lfnoiseN(3, 10.1);
lfnoise_test = no.lfnoise(10.1);

sparse_noise_test = no.sparse_noise(5.0);
// Dense impulses averaged by a 1 Hz lowpass: close to zero, not a DC offset.
// f0 is 27/128 of the sampling rate (10125 per second at 48 kHz): f0/SR is then
// exact in float and double, so the impulses fall on the same samples in both.
sparse_noise_dc_test = no.sparse_noise(27.0/128.0*ma.SR) : fi.lowpass(1, 1.0);
velvet_noise_test = no.velvet_noise(0.5, 5.0);
// Dense impulses averaged by a 1 Hz lowpass: close to zero, not a DC offset.
// f0 is 27/128 of the sampling rate (10125 per second at 48 kHz): f0/SR is then
// exact in float and double, so the impulses fall on the same samples in both.
velvet_noise_dc_test = no.velvet_noise(1.0, 27.0/128.0*ma.SR) : fi.lowpass(1, 1.0);

gnoise_test = no.gnoise(8);
colored_noise_test = no.colored_noise(4, 0.0);
colored_noise_slider_test = no.colored_noise(4, hslider("colored_noise:alpha", 0.0, -1, 1, 0.01));
colored_noise_modulated_test = no.colored_noise(4, 2*tri - 1) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
colored_noise_jump_test = no.colored_noise(4, 2*sq - 1) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
gnoisem_test = no.gnoisem(8);
pink_noise_m_test = no.pink_noise_m;

simplex2_test = no.simplex2(12345, os.lf_sawpos(1)*10, 0.5);
simplex1_test = no.simplex1(12345, os.lf_sawpos(1)*10);
simplex1_lf_test = no.simplex1_lf(12345, 4.07);
simplex1_lf_slider_test = no.simplex1_lf(12345, hslider("simplex1_lf:rate", 4.07, -100, 100, 0.01));
simplex1_lf_modulated_test = no.simplex1_lf(12345, 20*(2*tri - 1)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };

sample_pmf_test = no.sample_pmf((no.noise + 1)/2, (1, 2, 3), (0.5, 0.2, 0.3));
sample_pmf_slider_test = no.sample_pmf((no.noise + 1)/2, (1, 2, 3), (hslider("sample_pmf:w0", 0.5, 0, 1, 0.01), hslider("sample_pmf:w1", 0.2, 0, 1, 0.01), hslider("sample_pmf:w2", 0.3, 0, 1, 0.01)));
sample_pmf_modulated_test = no.sample_pmf((no.noise + 1)/2, (1, 2, 3), (tri, 0.2, 1 - tri)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };

markov_step_test = no.markov_step((0.1, 0.9, 0.9, 0.1), (no.noise + 1)/2, 1);
markov_chain_test = no.markov_chain(P, (no.noise + 1)/2, ba.pulse(int(ma.SR/1000)))
with {
  P = (0, 1, 0,
       0, 0.5, 0.5,
       0.8, 0, 0.2);
};
markov_step_slider_test = no.markov_step((hslider("markov_step:p00", 0.1, 0, 1, 0.01), hslider("markov_step:p01", 0.9, 0, 1, 0.01), hslider("markov_step:p10", 0.9, 0, 1, 0.01), hslider("markov_step:p11", 0.1, 0, 1, 0.01)), (no.noise + 1)/2, int(hslider("markov_step:state", 1, 0, 1, 1)));
markov_step_modulated_test = no.markov_step((tri, 1 - tri, 1 - tri, tri), (no.noise + 1)/2, ba.period(2)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
markov_chain_slider_test = no.markov_chain((0, 1, 0, 0, a, 1 - a, 0.8, 0, 0.2), (no.noise + 1)/2, ba.pulse(int(ma.SR/1000))) with { a = hslider("markov_chain:a", 0.5, 0, 1, 0.01); };
markov_chain_modulated_test = no.markov_chain((0, 1, 0, 0, tri, 1 - tri, 0.8, 0, 0.2), (no.noise + 1)/2, ba.pulse(int(ma.SR/1000))) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
xorshift32_test = (+(1 - 1') : no.xorshift32) ~ _ : /(2147483648.0);
seeded_noise_test = no.seeded_noise(0, 1), no.seeded_noise(1, 1);
seeded_noise_held_test = no.seeded_noise(1, ba.pulse(int(ma.SR/1000)));
seeded_noise_slider_test = no.seeded_noise(hslider("seeded_noise:seed", 3, 0, 1000, 1), 1);
seeded_noise_modulated_test = no.seeded_noise(ba.period(2*P) < P, ba.pulse(P/100)) with { P = 100*int(ma.SR/1000); };
