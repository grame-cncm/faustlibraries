//----------------------------------------------------------------------------
// hoa_tests.dsp
// Tests for High Order Ambisonics helper functions.
//----------------------------------------------------------------------------

ho = library("hoa.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");

monoSignal(freq) = os.tosc(freq);
stereoSignal(f1, f2) = monoSignal(f1), monoSignal(f2);

encoder_test = ho.encoder(1, monoSignal(440), 0.0);

rEncoder_test = monoSignal(440) : ho.rEncoder(1, 0.5, 0.0, 0.05);

aleaEncoder_test = monoSignal(440) : ho.aleaEncoder(1, 10, 0.5, 3.14, 0);

stereoEncoder_test = stereoSignal(440, 660) : ho.stereoEncoder(1, 1.0);

multiEncoder_test = stereoSignal(440, 660) : ho.multiEncoder(1, (0.0, 0.0), (0.0, 1.57), 0.05);

multiAleaEncoder_test = stereoSignal(440, 660) : ho.multiAleaEncoder(1, (10, 5), (0, 1.57), (0.8, 0.8));

encoder_bus = ho.encoder(1, monoSignal(440), 0.0);

decoder_test = encoder_bus : ho.decoder(1, 4);

decoderStereo_test = encoder_bus : ho.decoderStereo(1);

iBasicDecoder_test = ho.encoder(1, monoSignal(440), 0.5) : ho.iBasicDecoder(1, (0, 120, 240), 1, 0);

circularScaledVBAP_test = monoSignal(440) : ho.circularScaledVBAP((0, 120, 240), 60);

imlsDecoder_test = encoder_bus : ho.imlsDecoder(1, (0, 90, 180, 270), 1, 0);

iDecoder_test = encoder_bus : ho.iDecoder(1, (0, 120, 240), 1, 0, 0, 0.8);

vectorVE_test = monoSignal(440) : ho.rEncoder(1, 0.5, 0.0, 0.05) : ho.decoder(1, 4) : ho.vectorVE((0, 90, 180, 270));

optimBasic_test = encoder_bus : ho.optimBasic(1);

optimMaxRe_test = encoder_bus : ho.optimMaxRe(1);

optimInPhase_test = encoder_bus : ho.optimInPhase(1);

optim_test = encoder_bus : ho.optim(1, 1);

wider_test = encoder_bus : ho.wider(1, 0.5);

mirror_test = encoder_bus : ho.mirror(1, -1);

map_test = ho.map(1, monoSignal(440), 0.5, 0.0);

rotate_test = encoder_bus : ho.rotate(1, 0.78);

scope2D_test = encoder_bus : ho.scope2D(1, 0.1, 0);

scope_test = encoder_bus : ho.scope(1, 0.1);

scope3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.scope3D(1, 0.1, 10, 1);

fxDecorrelation_test = encoder_bus : ho.fxDecorrelation(1, 64, 5, 0.5, 0.2, 0);
fxDecorrelation_slider_test = ho.encoder(1, os.tosc(440), 0.0) : ho.fxDecorrelation(1, 64, hslider("fxDecorrelation:wf", 5, 0.1, 50, 0.1), hslider("fxDecorrelation:fa", 0.5, 0, 1, 0.01), hslider("fxDecorrelation:fd", 0.2, 0, 1, 0.01), hslider("fxDecorrelation:tf", 0, 0, 21, 1));

synDecorrelation_test = monoSignal(440) : ho.synDecorrelation(1, 64, 5, 0.5, 0.2, 0);
synDecorrelation_slider_test = os.tosc(440) : ho.synDecorrelation(1, 64, hslider("synDecorrelation:wf", 5, 0.1, 50, 0.1), hslider("synDecorrelation:fa", 0.5, 0, 1, 0.01), hslider("synDecorrelation:fd", 0.2, 0, 1, 0.01), hslider("synDecorrelation:tf", 0, 0, 21, 1));

fxRingMod_test = encoder_bus : ho.fxRingMod(1, 200, 0.5, 0);

synRingMod_test = monoSignal(440) : ho.synRingMod(1, 200, 0.5, 0);

fxDelay_test = ho.encoder(1, monoSignal(440), 0.5) : ho.fxDelay(1, (0, 100, 200), 5, (0, 0.2, 0.2));

synDelay_test = monoSignal(440) : ho.synDelay(1, (0, 100, 200), 5, (0, 0.2, 0.2));

fxGain_test = ho.encoder(1, monoSignal(440), 0.5) : ho.fxGain(1, (1, 0.5, 0.25));

synGain_test = monoSignal(440) : ho.synGain(1, (1, 0.5, 0.25));

encoder3D_base = ho.encoder3D(1, monoSignal(440), 0.0, 0.0);

encoder3D_test = encoder3D_base;
encoder3D_modulated_test = ho.encoder3D(1, os.tosc(440), ma.PI*tri, ma.PI*(tri - 0.5)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };

rEncoder3D_test = monoSignal(440) : ho.rEncoder3D(1, 0.5, 0.3, 0.0, 0.0, 0.05);

aleaEncoder3D_test = monoSignal(440) : ho.aleaEncoder3D(1, 10, 0.25, 0.25, 3.14, 1.15, 0, 1);

multiEncoder3D_test = stereoSignal(440, 660) : ho.multiEncoder3D(1, (0.5, 0), (0, 0.25), (0, 1.57), (0, 0.5), 0.05);

multiAleaEncoder3D_test = stereoSignal(440, 660) : ho.multiAleaEncoder3D(1, (10, 5), (0, 1.57), (0, 0.5), (0.8, 0.8), (0.35, 0.35));

decoder3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.decoder3D(1, (0, 90, 180, 270, 0, 0), (0, 0, 0, 0, 90, -90), 1);

optimBasic3D_test = encoder3D_base : ho.optimBasic3D(1);

optimMaxRe3D_test = encoder3D_base : ho.optimMaxRe3D(1);

optimInPhase3D_test = encoder3D_base : ho.optimInPhase3D(1);

optim3D_test = encoder3D_base : ho.optim3D(1, 2);

vectorVE3D_test = monoSignal(440) : ho.rEncoder3D(1, 0.5, 0.25, 0, 0, 0.05) : ho.decoder3D(1, (0, 90, 180, 270, 0, 0), (0, 0, 0, 0, 90, -90), 1) : ho.vectorVE3D((0, 90, 180, 270, 0, 0), (0, 0, 0, 0, 90, -90));

wider3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.wider3D(1, 0.5);

fxDecorrelation3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.fxDecorrelation3D(1, 1024, 5, 0.5, 0.2, 0, 1);

synDecorrelation3D_test = monoSignal(440) : ho.synDecorrelation3D(1, 1024, 5, 0.5, 0.2, 0, 2);

fxRingMod3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.fxRingMod3D(1, 200, 0.5, 0, 1);

synRingMod3D_test = monoSignal(440) : ho.synRingMod3D(1, 200, 0.5, 0, 2);
