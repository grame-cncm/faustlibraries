//----------------------------------------------------------------------------
// analyzers_tests.dsp
// Tests for analyzer helper functions.
//----------------------------------------------------------------------------

an = library("analyzers.lib");
ba = library("basics.lib");
fi = library("filters.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
si = library("signals.lib");
no = library("noises.lib");

mono = os.tosc(220);
rich = os.tosc(440) + os.tosc(880);

abs_envelope_rect_test = an.abs_envelope_rect(0.05, mono);
abs_envelope_tau_test = an.abs_envelope_tau(0.05, mono);
abs_envelope_t60_test = an.abs_envelope_t60(0.05, mono);
abs_envelope_t19_test = an.abs_envelope_t19(0.05, mono);

amp_follower_test = mono : an.amp_follower(0.05);
amp_follower_slider_test = no.noise*pow(0.001, float(ba.period(Q))/Q) : an.amp_follower(hslider("amp_follower:rel", 0.05, 0.001, 1, 0.001)) with { Q = int(ma.SR/4); };
amp_follower_modulated_test = no.noise*pow(0.001, float(ba.period(Q))/Q) : an.amp_follower(0.001*pow(1000, tri)) with { Q = int(ma.SR/4); P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
amp_follower_jump_test = no.noise*pow(0.001, float(ba.period(Q))/Q) : an.amp_follower(0.001*pow(1000, sq)) with { Q = int(ma.SR/4); P = int(ma.SR/10); sq = ba.period(2*P) < P; };
amp_follower_ud_test = mono : an.amp_follower_ud(0.002, 0.05);
amp_follower_ud_slider_test = no.noise*pow(0.001, float(ba.period(Q))/Q) : an.amp_follower_ud(hslider("amp_follower_ud:att", 0.002, 0.0001, 0.01, 0.0001), hslider("amp_follower_ud:rel", 0.05, 0.01, 1, 0.001)) with { Q = int(ma.SR/4); };
amp_follower_ud_modulated_test = no.noise*pow(0.001, float(ba.period(Q))/Q) : an.amp_follower_ud(0.0005*pow(20, tri), 0.05) with { Q = int(ma.SR/4); P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
amp_follower_ud_jump_test = no.noise*pow(0.001, float(ba.period(Q))/Q) : an.amp_follower_ud(0.0005*pow(20, sq), 0.05) with { Q = int(ma.SR/4); P = int(ma.SR/10); sq = ba.period(2*P) < P; };
amp_follower_ar_test = mono : an.amp_follower_ar(0.002, 0.05);

ms_envelope_rect_test = an.ms_envelope_rect(0.05, mono);
ms_envelope_tau_test = an.ms_envelope_tau(0.05, mono);
ms_envelope_t60_test = an.ms_envelope_t60(0.05, mono);
ms_envelope_t19_test = an.ms_envelope_t19(0.05, mono);

rms_envelope_rect_test = an.rms_envelope_rect(0.05, mono);
rms_envelope_tau_test = an.rms_envelope_tau(0.05, mono);
rms_envelope_t60_test = an.rms_envelope_t60(0.05, mono);
rms_envelope_t19_test = an.rms_envelope_t19(0.05, mono);

zcr_test = an.zcr(0.01, mono);
pitchTracker_test = an.pitchTracker(4, 0.02, mono);
pitchTracker_slider_test = an.pitchTracker(4, hslider("pitchTracker:tau", 0.02, 0.001, 1, 0.001), os.tosc(220));
spectralCentroid_test = rich : an.spectralCentroid(1, 0.01);
spectralCentroid_slider_test = os.tosc(440) + os.tosc(880) : an.spectralCentroid(1, hslider("spectralCentroid:tau", 0.01, 0.001, 1, 0.001));
spectralCentroid_windup_test = ba.if(ba.time < int(ma.SR/4), 1, os.tosc(1000)) : an.spectralCentroid(0, 0.01);

mth_octave_analyzer_test = mono : an.mth_octave_analyzer(3, 3, 8000, 5);
mth_octave_spectral_level6e_test = mono : an.mth_octave_spectral_level6e(3, 8000, 5, 0.05, 0);
analyzer_test = mono : an.analyzer(3, (500, 2000));

goertzelOpt_test = an.goertzelOpt(440, 128, os.tosc(440));
goertzelComp_test = an.goertzelComp(440, 128, os.tosc(440));
goertzel_test = an.goertzel(440, 128, os.tosc(440));

resonator_test = mono : an.resonator(2, 440);
resonator_slider_test = os.tosc(220) : an.resonator(2, hslider("resonator:f", 440, 20, 5000, 1)) : _, !;
resonator_modulated_test = no.noise : an.resonator(2, 20*pow(250, tri)) : _, ! with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
resonator_jump_test = no.noise : an.resonator(2, 20*pow(250, sq)) : _, ! with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
resonator_zero_test = os.tosc(220) : an.resonator(2, 440*(ba.period(2*P) < P)) : _, ! with { P = int(ma.SR/10); };

fft_test = an.rtocv(8, mono) : an.fft(8);
ifft_test = (an.rtocv(8, mono) : an.fft(8)) : an.ifft(8);
rfft_analyzer_db_test = 2 * ba.pulse(8) + 0.5 * ba.pulse(4) : an.rfft_analyzer_db(8); // bins of 3 and 2: 9.54 and 6.02 dB
rfft_analyzer_c_test = no.noise : an.rfft_analyzer_c(8);
rfft_analyzer_magsq_test = no.noise : an.rfft_analyzer_magsq(8);
rfft_analyzer_c_chrono_test = no.noise : an.rfft_analyzer_c_chrono(8);

logsweep_test = an.logsweep(20, 2000, 5);
linsweep_test = an.linsweep(20, 2000, 5);

// Window functions (continuous, evaluated on a 100 Hz phase ramp)
window_rect_test = an.window_rect(os.lf_sawpos(100));
window_hann_test = an.window_hann(os.lf_sawpos(100));
window_hamming_test = an.window_hamming(os.lf_sawpos(100));
window_blackman_test = an.window_blackman(os.lf_sawpos(100));
window_blackman_harris_test = an.window_blackman_harris(os.lf_sawpos(100));
window_nuttall_test = an.window_nuttall(os.lf_sawpos(100));
window_flattop_test = an.window_flattop(os.lf_sawpos(100));
window_bartlett_test = an.window_bartlett(os.lf_sawpos(100));
window_cosN_test = an.window_cosN((0.5, -0.5), os.lf_sawpos(100));
window_tukey_test = an.window_tukey(0.5, os.lf_sawpos(100));
window_tukey_rect_test = an.window_tukey(0, os.lf_sawpos(100));
window_kaiser_test = an.window_kaiser(8.6, os.lf_sawpos(100));
rtocv_test = an.rtocv(8, os.tosc(220));
rtorv_test = an.rtorv(4, no.noise);
rtorv_chrono_test = an.rtorv_chrono(4, no.noise);
rtocv_chrono_test = an.rtocv_chrono(8, no.noise);
rtocv_chrono_ifft_test = an.rtocv_chrono(8, no.noise) : an.fft(8) : an.ifft(8) : par(i, 8, (_, !));

// Loudness metering (EBU R128 / ITU-R BS.1770)
loudness_momentary_test = os.tosc(997), os.tosc(997) : an.loudness_momentary(2);
loudness_shortterm_test = os.tosc(997), os.tosc(997) : an.loudness_shortterm(2);
loudness_integrated_test = os.tosc(997), os.tosc(997) : an.loudness_integrated(2);
loudness_integrated_quiet_test = 0.1*os.tosc(997) : an.loudness_integrated(1) : ba.db2linear;
loudness_range_test = os.tosc(997)*pow(0.1, float(ba.period(Q))/Q) <: an.loudness_range(0.1, 2) with { Q = int(ma.SR); };
true_peak_test = os.tosc(12000)*0.97 : an.true_peak;

// Spectral descriptors (filter-bank based)
spectral_centroid_test = os.tosc(1000) : an.spectral_centroid(3, 1, 8000, 6, 0.1);
spectral_spread_test = os.tosc(800) + os.tosc(5000) : an.spectral_spread(3, 1, 8000, 6, 0.1);
spectral_flux_test = os.tosc(1000) * ((ba.time % 24000) > 12000) : an.spectral_flux(3, 1, 8000, 6, 0.02);
octave_filterbank_test = os.tosc(440) : an.octave_filterbank(5);
half_octave_filterbank_test = os.tosc(440) : an.half_octave_filterbank(6);
third_octave_filterbank_test = os.tosc(440) : an.third_octave_filterbank(8);
spectral_level_test = os.tosc(220) : an.spectral_level(0.05, 0);
mth_octave_analyzer_tpt_df_test = no.noise : an.mth_octave_analyzer_tpt_df(fi.tpt_df_fmin, 5, 2, 10000, 12);
mth_octave_analyzer6e_tpt_df_test = no.noise : an.mth_octave_analyzer6e_tpt_df(fi.tpt_df_fmin, 2, 10000, 12);
analyzer_tpt_df_test = no.noise : an.analyzer_tpt_df(fi.tpt_df_fmin, 3, (50, 500, 4000));
analyzer_tpt_df_slider_test = no.noise : an.analyzer_tpt_df(fi.tpt_df_fmin, 3, (hslider("f1", 500, 20, 10000, 1), hslider("f2", 4000, 20, 20000, 1)));
analyzer_tpt_df_modulated_test = no.noise : an.analyzer_tpt_df(0, 3, (f1, 4*f1)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); f1 = 2500*pow(2, tri); };
analyzer_tpt_df_jump_test = no.noise : an.analyzer_tpt_df(ma.MAX, 3, (f1, 4*f1)) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; f1 = 100*pow(10, sq); };
c_magsq_test = (3*os.tosc(220), 4*os.tosc(220)), (os.tosc(330), 0-os.tosc(330)) : an.c_magsq(2);
c_magdb_test = (3*(2 + os.tosc(220)), 4*(2 + os.tosc(220))), (1, 1) : an.c_magdb(2);
c_magdb_floor_test = (0, 0) : an.c_magdb(1) : ==(10*log10(ma.EPSILON));
c_select_pos_freqs_test = par(i, 8, (i+1)*os.tosc(220)) : an.c_select_pos_freqs(4);
c_select_pos_freqs_real_test = par(i, 4, (i+1)*os.tosc(220)) : an.select_pos_freqs(4);
c_select_pos_freqs_two_test = par(i, 4, (i+1)*os.tosc(220)) : an.c_select_pos_freqs(2);
bit_reverse_shuffle_test = par(i, 8, (i+1)*os.tosc(220)) : an.bit_reverse_shuffle(8);
c_bit_reverse_shuffle_test = par(i, 8, (i+1)*os.tosc(220)) : an.c_bit_reverse_shuffle(4);
bit_reverse_selector_test = par(i, 8, an.bit_reverse_selector(8, i));
rfft_spectral_level_test = os.tosc(220) : an.rfft_spectral_level(8, 0.05, 0);
band_powers_test = 0.5*(1 + os.tosc(3))*(os.tosc(300) + os.tosc(700) + os.tosc(1400) + os.tosc(2800) + os.tosc(5600) + os.tosc(12000)) : an.band_powers(3, 1, 8000, 6, 0.01);
band_center_test = an.band_center(1, 8000, 6, 1), an.band_center(1, 8000, 6, 2), an.band_center(1, 8000, 6, 3), an.band_center(1, 8000, 6, 4), an.band_center(1, 8000, 6, 5);
band_center_top_test = an.band_center(1, 8000, 6, 0)/sqrt(ma.SR);
moment_test = 0, par(i, 5, 1 + 0.5*os.tosc(110*(i+1))) : an.moment(1, 8000, 6, 1);
safe_div_test = an.safe_div(os.tosc(220), 2 + os.tosc(330));
safe_div_zero_test = an.safe_div(1, 0) == 1/ma.EPSILON;
loudness_meansquare_test = os.tosc(997), os.tosc(997) : an.loudness_meansquare(0.4, 2);
loudness_meansquare_quiet_test = os.tosc(997)*ba.if(ba.period(Q) < Q/10, 1.0, 0.01) <: an.loudness_meansquare(0.1, 2) : an.meansquare2lufs with { Q = int(ma.SR); };
meansquare2lufs_test = 0.5 + 0.4*os.tosc(220) : an.meansquare2lufs;
meansquare2lufs_floor_test = 0 : an.meansquare2lufs;
mth_octave_analyzer3_test = no.noise : an.mth_octave_analyzer3(2, 10000, 6);
mth_octave_analyzer5_test = no.noise : an.mth_octave_analyzer5(2, 10000, 6);
mth_octave_analyzer_default_test = no.noise : an.mth_octave_analyzer_default(2, 10000, 6);
octave_analyzer_test = no.noise : an.octave_analyzer(6);
half_octave_analyzer_test = no.noise : an.half_octave_analyzer(6);
third_octave_analyzer_test = no.noise : an.third_octave_analyzer(6);
rvtocv_test = par(i, 8, (i+1)*os.tosc(220)) : an.rvtocv(8);
spectralTendencyLog_test = os.tosc(440) + os.tosc(880) : an.spectralTendencyLog(1, 0.01);
spectralTendencyLog_slider_test = os.tosc(440) + os.tosc(880) : an.spectralTendencyLog(hslider("spectralTendencyLog:nonlinearity", 1, 1, 3, 0.01), hslider("spectralTendencyLog:t", 0.01, 0.001, 1, 0.001));
spectralTendencyLog_modulated_test = os.tosc(440) + os.tosc(880) : an.spectralTendencyLog(1, 0.002*pow(50, tri)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
spectralTendencyLog_jump_test = ba.if(sq, os.tosc(200), os.tosc(5000)) : an.spectralTendencyLog(1, 0.01) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
spectralTendencyLog_windup_test = ba.if(ba.time < int(ma.SR/4), 1, os.tosc(1000)) : an.spectralTendencyLog(1, 0.01);
spectralTendencyLog_hold_test = 0.01*os.tosc(5000)*(ba.time < int(3*ma.SR/4)) : an.spectralTendencyLog(1, 0.01);
