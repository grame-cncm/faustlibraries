#  hoa.lib 

Higher-Order Ambisonics (HOA) library. Its official prefix is `ho`.

The HOA library provides functions and components for spatial audio rendering
and analysis using Higher-Order Ambisonics. It includes encoders, decoders,
rotators, and utilities for spherical harmonics and spatial transformations.
The library supports both 2D and 3D HOA processing workflows for immersive audio.

The HOA library is organized into 8 sections:

* [2D Functions](#2d-functions)
* [2D Encoding/decoding Functions](#2d-encodingdecoding-functions)
* [Analysis Functions](#analysis-functions)
* [2D Optimization Functions](#2d-optimization-functions)
* [Spatial Sound Processes](#spatial-sound-processes)
* [3D Functions](#3d-functions)
* [3D Encoding Functions](#3d-encoding-functions)
* [3D Optimization Functions](#3d-optimization-functions)

#### References

* [https://github.com/grame-cncm/faustlibraries/blob/master/hoa.lib](https://github.com/grame-cncm/faustlibraries/blob/master/hoa.lib)

## 2D Functions

Functions for the circular harmonics, the 2D ambisonic representation of a sound
field: at order `N`, a sound field is carried by `2*N+1` signals (ACN ordering,
SN2D normalization). This part groups the encoders and decoders, the analysis
and optimization functions and the spatial sound processes.

## 2D Encoding/decoding Functions

Encoders turn one or several mono signals and their angles into the `2*N+1` circular
harmonics; decoders turn the circular harmonics into the signals of P loudspeakers,
on a regular circle, a stereo pair or an irregular layout.

----

### `(ho.)encoder`

Ambisonic encoder. Encodes a signal in the circular harmonics domain
depending on an order of decomposition and an angle (ACN SN2D). Produces the
2*N+1 circular harmonics.

#### Usage

```
encoder(N, x, a) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `x`: the signal
* `a`: the angle

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
encoder_test = ho.encoder(1, monoSignal(440), 0.0);
```

----

### `(ho.)rEncoder`

Ambisonic encoder in 2D including source rotation (ACN SN2D). A mono signal is encoded at a certain ambisonic order
with two possible modes: either rotation with an angular speed, or static with a fixed angle (when speed is zero).

#### Usage

```
_ : rEncoder(N, sp, a, it) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `sp`: the azimuth speed expressed as angular speed (2PI/sec), positive or negative
* `a`: the fixed azimuth when the rotation stops (sp = 0) in radians
* `it` : interpolation time (in milliseconds) between the rotation and the fixed modes

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
rEncoder_test = monoSignal(440) : ho.rEncoder(1, 0.5, 0.0, 0.05);
```

----

### `(ho.)aleaEncoder`

Ambisonic aleatory encoder in 2D (ACN SN2D). A mono signal is encoded at an ambisonic order
with a random position of the source around an angle inside an angular range.

#### Usage

```
_ : aleaEncoder(N, freq, angle, deltaAngle, index) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `freq`: the frequency in Hz of update of the random position of the source
* `angle`: the angle in radians on which the source is centered
* `deltaAngle` : the range of angular variation of the source in radians
* `index` : the index of the random encoders, used when there are several random encoders, but can be left to 0 when there is only one.

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
aleaEncoder_test = monoSignal(440) : ho.aleaEncoder(1, 10, 0.5, 3.14, 0);
```

----

### `(ho.)stereoEncoder`

Encoding of a stereo pair of channels with symmetric angles (a/2, -a/2).

#### Usage

```
_,_ : stereoEncoder(N, a) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `a` : opening angle in radians, left channel at a/2 angle, right channel at -a/2 angle

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
stereoSignal(f1, f2) = monoSignal(f1), monoSignal(f2);
monoSignal(freq) = os.tosc(freq);
stereoEncoder_test = stereoSignal(440, 660) : ho.stereoEncoder(1, 1.0);
```

----

### `(ho.)multiEncoder`

Encoding of a set of P signals distributed on the unit circle according to a list of P speeds and P angles.

#### Usage

```
si.bus(P) : multiEncoder(N, lSpeed, lAngle, it) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `lSpeed` : a list of P speeds in turns per second (one speed per input signal, positive or negative)
* `lAngle` : a list of P angles in radians on the unit circle to localize the sources (one angle per input signal)
* `it` : interpolation time (in milliseconds) between the rotation and the fixed modes.

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
stereoSignal(f1, f2) = monoSignal(f1), monoSignal(f2);
monoSignal(freq) = os.tosc(freq);
multiEncoder_test = stereoSignal(440, 660) : ho.multiEncoder(1, (0.0, 0.0), (0.0, 1.57), 0.05);
```

----

### `(ho.)multiAleaEncoder`

Aleatory encoding of a set of P signals.
The signals are distributed on the unit circle.
Each of them is centered around an angle, within an angular range and updated at a certain frequency.

#### Usage

```
si.bus(outputs(lAngle)) : multiAleaEncoder(N, lFreq, lAngle, lDeltaAngle) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `lFreq` : a list of frequencies in Hz of update of the random position of each source
* `lAngle` : a list of angles in radians on which each source is centered
* `lDeltaAngle` : a list of ranges of angular variation of each source in radians

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
stereoSignal(f1, f2) = monoSignal(f1), monoSignal(f2);
monoSignal(freq) = os.tosc(freq);
multiAleaEncoder_test = stereoSignal(440, 660) : ho.multiAleaEncoder(1, (10, 5), (0, 1.57), (0.8, 0.8));
```

----

### `(ho.)decoder`

Decodes an ambisonic sound field for a circular array of loudspeakers.

#### Usage

```
si.bus(2*N+1) : decoder(N, P) : si.bus(P)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `P`: the number of speakers (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
decoder_test = encoder_bus : ho.decoder(1, 4);
```

#### Note

The number of loudspeakers must be greater than or equal to 2N+1.
It's preferable to use 2N+2 loudspeakers.

----

### `(ho.)decoderStereo`

Decodes an ambisonic sound field for stereophonic configuration.
A "home-made" ambisonic decoder for stereophonic restitution
(30° - 330°): the sound field loses energy around 180°. You should
use `inPhase` optimization with point sources.

#### Usage

```
si.bus(2*N+1) : decoderStereo(N) : _,_
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
decoderStereo_test = encoder_bus : ho.decoderStereo(1);
```

----

### `(ho.)iBasicDecoder`

The irregular basic decoder is a simple decoder that projects the incoming ambisonic situation
to the loudspeaker situation (P loudspeakers) whatever it is, without compensation.
When there is a strong irregularity, there can be some discontinuity in the sound field.

#### Usage

```
si.bus(2*N+1) : iBasicDecoder(N, la, direct, shift) : si.bus(outputs(la))
```

Where:

* `N`: the ambisonic order (there are 2*N+1 inputs to this function)
* `la` : the list of P angles in degrees, for instance (0, 85, 182, 263) for four loudspeakers
* `direct`: 1 for direct mode, -1 for the indirect mode (changes the rotation direction)
* `shift` : angular shift in degrees to easily adjust angles

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
iBasicDecoder_test = ho.encoder(1, monoSignal(440), 0.5) : ho.iBasicDecoder(1, (0, 120, 240), 1, 0);
```

----

### `(ho.)circularScaledVBAP`

The function provides a circular scaled VBAP with all loudspeakers and the virtual source on the unit-circle.

The loudspeakers must surround the listener: the angle between two neighbouring
loudspeakers, the last and the first included, must stay below 180 degrees.
In a wider gap the gains are wrong: with a frontal layout such as stereo (-30, 30)
or LCR (-45, 0, 45), a source at 0 or 10 degrees gets silence or a single loudspeaker
instead of a pair. The same holds for `imlsDecoder` and `iDecoder`, which use this
function.

#### Usage

```
_ : circularScaledVBAP(l, t) : si.bus(outputs(l))
```

Where:

* `l` : the list of angles of the loudspeakers in degrees, for instance (0, 85, 182, 263) for four loudspeakers
* `t` : the current angle of the virtual source in degrees

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
circularScaledVBAP_test = monoSignal(440) : ho.circularScaledVBAP((0, 120, 240), 60);
```

----

### `(ho.)imlsDecoder`

Irregular decoder in 2D for an irregular configuration of P loudspeakers
using 2D VBAP for compensation.

#### Usage

```
si.bus(2*N+1) : imlsDecoder(N,la, direct, shift) : si.bus(outputs(la))
``` 

Where:

* `N`: the ambisonic order (constant numerical expression)
* `la` : the list of P angles in degrees, for instance (0, 85, 182, 263) for four loudspeakers
* `direct`: 1 for direct mode, -1 for the indirect mode (changes the rotation direction)
* `shift` : angular shift in degrees to easily adjust angles

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
imlsDecoder_test = encoder_bus : ho.imlsDecoder(1, (0, 90, 180, 270), 1, 0);
```

----

### `(ho.)iDecoder`

General decoder in 2D enabling an irregular multi-loudspeaker configuration
and to switch between multi-channel and stereo.

#### Usage

```
si.bus(2*N+1) : iDecoder(N, la, direct, shift, st, g) : si.bus(outputs(la))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `la`: the list of angles in degrees
* `direct`: 1 for direct mode, -1 for the indirect mode (changes the rotation direction)
* `shift` : angular shift in degrees to easily adjust angles
* `st`: 1 for stereo, 0 for multi-loudspeaker configuration. When 1, stereo sound goes through the first two channels
* `g` : gain between 0 and 1

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
iDecoder_test = encoder_bus : ho.iDecoder(1, (0, 120, 240), 1, 0, 0, 0.8);
```

## Analysis Functions


----

### `(ho.)vectorVE`

The velocity vector is valid for frequencies below 700 Hz, its direction corresponds 

#### Usage

```
si.bus(outputs(lAz)) : vectorVE(lAz) : _,_,_,_
```

Where:

* `lAz`: the list of azimuths in degrees

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
vectorVE_test = monoSignal(440) : ho.rEncoder(1, 0.5, 0.0, 0.05) : ho.decoder(1, 4) : ho.vectorVE((0, 90, 180, 270));
```

## 2D Optimization Functions

Functions to weight the circular harmonics signals depending on the ambisonic optimization.
It can be `basic` for no optimization, `maxRe` or `inPhase`.

----

### `(ho.)optimBasic`

The basic optimization has no effect and should be used for a perfect
circle of loudspeakers with one listener at the exact center of the loudspeaker
array.

#### Usage

```
si.bus(2*N+1) : optimBasic(N) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
optimBasic_test = encoder_bus : ho.optimBasic(1);
```

----

### `(ho.)optimMaxRe`

The maxRe optimization optimizes the energy vector. It should be used for an
audience confined in the center of the loudspeaker array.
The harmonics of order n are weighted by cos(n*PI/(2N+2)), the weights that
maximize the energy vector of a regular circular array (J. Daniel, 2000).

#### Usage

```
si.bus(2*N+1) : optimMaxRe(N) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
optimMaxRe_test = encoder_bus : ho.optimMaxRe(1);
```

----

### `(ho.)optimInPhase`

The inPhase optimization optimizes the energy vector and puts all loudspeaker signals
in phase. It should be used for a large audience.

#### Usage

```
si.bus(2*N+1) : optimInPhase(N) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
optimInPhase_test = encoder_bus : ho.optimInPhase(1);
```

----

### `(ho.)optim`

Ambisonic optimizer including the three elementary optimizers:
`(ho.)optimBasic`, `(ho.)optimMaxRe` and `(ho.)optimInPhase`.

#### Usage

```
si.bus(2*N+1) : optim(N, ot) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `ot` : optimization type (0 for `optimBasic`, 1 for `optimMaxRe`, 2 for `optimInPhase`)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
optim_test = encoder_bus : ho.optim(1, 1);
```

----

### `(ho.)wider`

Can be used to widen the diffusion of a localized sound. The order-dependent
signals are weighted logarithmically so that the changes are perceived
as linear.

#### Usage

```
si.bus(2*N+1) : wider(N, w) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `w`: the width value between 0 - 1

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
wider_test = encoder_bus : ho.wider(1, 0.5);
```

----

### `(ho.)mirror`

Mirroring effect on the sound field.

#### Usage

```
si.bus(2*N+1) : mirror(N, fa) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `fa` : mirroring type (1 = original sound field, 0 = original+mirrored sound field, -1 = mirrored sound field)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
mirror_test = encoder_bus : ho.mirror(1, -1);
```

----

### `(ho.)map`

It simulates the distance of the source by applying a gain
on the signal and a wider processing on the soundfield.

#### Usage

```
map(N, x, r, a) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `x`: the signal
* `r`: the radius
* `a`: the angle in radians

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
map_test = ho.map(1, monoSignal(440), 0.5, 0.0);
```

----

### `(ho.)rotate`

Rotates the sound field.

#### Usage

```
si.bus(2*N+1) : rotate(N, a) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `a`: the angle in radians

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
rotate_test = encoder_bus : ho.rotate(1, 0.78);
```

----

### `(ho.)scope2D`

Produces an XY pair of signals representing the ambisonic sound field in 2D.
The 2*N+1 inputs are the circular harmonics; the outputs are the X and Y
coordinates, followed by a third signal equal to 1 when the field is in
phase with the scanning direction (positive), 0 otherwise. With `normalize`
at 1, the input and the scanning harmonics are normalized before their dot
product, as `scope` does.

#### Usage

```
si.bus(2*N+1) : scope2D(N, rt, normalize) : _,_,_
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `rt` : refresh time in milliseconds
* `normalize` : applying normalization (1) or not (0)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
scope2D_test = encoder_bus : ho.scope2D(1, 0.1, 0);
```

----

### `(ho.)scope`

Produces an XY pair of signals representing the ambisonic sound field.
The 2*N+1 inputs are the circular harmonics; the outputs are the X and Y
coordinates, followed by a third signal equal to 1 when the field is in
phase with the scanning direction (positive), 0 otherwise.
`scope(N, rt)` is `scope2D(N, rt, 1)`, kept so that existing programs
keep working.

#### Usage

```
si.bus(2*N+1) : scope(N, rt) : _,_,_
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `rt` : refresh time in milliseconds

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
scope_test = encoder_bus : ho.scope(1, 0.1);
```

----

### `(ho.)scope3D`

Produces an XYZ triplet of signals representing the ambisonic sound field in 3D, and a fourth signal that is its sign (0 / 1).

#### Usage

```
si.bus((N+1)*(N+1)) : scope3D(N, rt, elevationFactor, normalize) : _,_,_,_
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `rt` : refresh time in milliseconds
* `elevationFactor` : the factor setting the ratio between azimuth and elevation scanning
* `normalize` : applying normalization (1) or not (0)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
scope3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.scope3D(1, 0.1, 10, 1);
```

## Spatial Sound Processes 

We propose implementations of processes intertwined with the ambisonic model.
The process is implemented using as many instances as the number of harmonics at a certain order.
The key control parameters of these instances are computed thanks to distribution functions
(the `_th` functions below) and to a global driving factor.

----

### `(ho.)fxDecorrelation`

Spatial ambisonic decorrelation in fx mode.

`fxDecorrelation` applies decorrelations to spatial components already created.
The decorrelation is defined for each #i spatial component among P=2\*N+1 at the ambisonic order `N`
as a delay of 0 if factor `fa` is under a certain value 1-(i+1)/P and d\*F((i+1)/P) otherwise,
where `d` is the maximum delay applied (in samples) and F is a distribution function for durations.
The user can choose this delay time distribution among 22 different ones.
The delay increases according to the index of ambisonic components.
But it increases at each step and it is modulated by a threshold.
Therefore, delays are progressively revealed when the factor increases:

* when the factor is close to 0, only upper components are delayed;
* when the factor increases, more and more components are delayed.



#### Usage

```
si.bus(2*N+1) : fxDecorrelation(N, d, wf, fa, fd, tf) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `d`: the maximum delay applied (in samples)
* `wf`: window frequency (in Hz) for the overlapped delay
* `fa`: decorrelation factor (between 0 and 1)
* `fd`: feedback / level of reinjection (between 0 and 1)
* `tf`: type of function of delay distribution (integer, between 0 and 21)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
fxDecorrelation_test = encoder_bus : ho.fxDecorrelation(1, 64, 5, 0.5, 0.2, 0);
fxDecorrelation_slider_test = ho.encoder(1, os.tosc(440), 0.0) : ho.fxDecorrelation(1, 64, hslider("fxDecorrelation:wf", 5, 0.1, 50, 0.1), hslider("fxDecorrelation:fa", 0.5, 0, 1, 0.01), hslider("fxDecorrelation:fd", 0.2, 0, 1, 0.01), hslider("fxDecorrelation:tf", 0, 0, 21, 1));
```

----

### `(ho.)synDecorrelation`

Spatial ambisonic decorrelation in syn mode.

`synDecorrelation` generates decorrelated spatial components in ambisonics from one mono signal.
The decorrelation is defined for each #i spatial component among P=2\*N+1 at the ambisonic order `N`
as a delay of 0 if factor `fa` is under a certain value 1-(i+1)/P and d\*F((i+1)/P) otherwise,
where `d` is the maximum delay applied (in samples) and F is a distribution function for durations.
The user can choose this delay time distribution among 22 different ones.
The delay increases according to the index of ambisonic components.
But it increases at each step and it is modulated by a threshold.
Therefore, delays are progressively revealed when the factor increases:

* when the factor is close to 0, only upper components are delayed;
* when the factor increases, more and more components are delayed.

When the factor is between [0; 1/P], upper harmonics are progressively faded and the level of the H0 component is compensated
to avoid source localization and to produce a large mono.



#### Usage

```
_ : synDecorrelation(N, d, wf, fa, fd, tf) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `d`: the maximum delay applied (in samples)
* `wf`: window frequency (in Hz) for the overlapped delay
* `fa`: decorrelation factor (between 0 and 1)
* `fd`: feedback / level of reinjection (between 0 and 1)
* `tf`: type of function of delay distribution (integer, between 0 and 21)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
synDecorrelation_test = monoSignal(440) : ho.synDecorrelation(1, 64, 5, 0.5, 0.2, 0);
synDecorrelation_slider_test = os.tosc(440) : ho.synDecorrelation(1, 64, hslider("synDecorrelation:wf", 5, 0.1, 50, 0.1), hslider("synDecorrelation:fa", 0.5, 0, 1, 0.01), hslider("synDecorrelation:fd", 0.2, 0, 1, 0.01), hslider("synDecorrelation:tf", 0, 0, 21, 1));
```

----

### `(ho.)fxRingMod`

Spatial ring modulation in fx mode.

`fxRingMod` applies ring modulation to spatial components already created.
The ring modulation is defined for each spatial component among P=2\*N+1 at the ambisonic order `N`.
For each spatial component #i, the result is either the original signal or a ring modulated signal
according to a threshold that is i/P.

The general process is driven by a factor `fa` between 0 and 1 and a modulation frequency `f0`.
If `fa` is greater than the threshold (P-i-1)/P, the ith ring modulator is on with carrier frequency of f0\*(i+1)/P.
On the contrary, it provides the original signal.

Therefore ring modulators are progressively revealed when `fa` increases.



#### Usage

```
si.bus(2*N+1) : fxRingMod(N, f0, fa, tf) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `f0`: the maximum frequency of modulation applied (in Hz)
* `fa`: modulation factor (between 0 and 1)
* `tf`: type of function of modulation distribution (integer, between 0 and 21)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder_bus = ho.encoder(1, monoSignal(440), 0.0);
monoSignal(freq) = os.tosc(freq);
fxRingMod_test = encoder_bus : ho.fxRingMod(1, 200, 0.5, 0);
```

----

### `(ho.)synRingMod`

Spatial ring modulation in syn mode.

`synRingMod` generates spatial components in ambisonics from one mono signal thanks to ring modulation.
The ring modulation is defined for each spatial component among P=2\*N+1 at the ambisonic order `N`.
For each spatial component #i, the result is either the original signal or a ring modulated signal
according to a threshold that is i/P.

The general process is driven by a factor `fa` between 0 and 1 and a modulation frequency `f0`.
If `fa` is greater than the threshold (P-i-1)/P, the ith ring modulator is on with carrier frequency of f0\*(i+1)/P.
On the contrary, it provides the original signal.

Therefore ring modulators are progressively revealed when `fa` increases.
When the factor is between [0; 1/P], upper harmonics are progressively faded and the level of the H0 component is compensated
to avoid source localization and to produce a large mono.



#### Usage

```
_ : synRingMod(N, f0, fa, tf) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `f0`: the maximum frequency of modulation applied (in Hz)
* `fa`: modulation factor (between 0 and 1)
* `tf`: type of function of modulation distribution (integer, between 0 and 21)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
synRingMod_test = monoSignal(440) : ho.synRingMod(1, 200, 0.5, 0);
```

----

### `(ho.)fxDelay`

Spatial ambisonic delay in fx mode.

`fxDelay` applies delay lines to spatial components already created.
The delay time is defined for each spatial component among P=2\*N+1 at the ambisonic order `N`.


#### Usage

```
si.bus(2*N+1) : fxDelay(N, ld, wf, lf) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `ld`: list of delay times (in samples)
* `wf`: window frequency (in Hz) for the overlapped delay
* `lf`: list of feedback amounts

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
fxDelay_test = ho.encoder(1, monoSignal(440), 0.5) : ho.fxDelay(1, (0, 100, 200), 5, (0, 0.2, 0.2));
```

----

### `(ho.)synDelay`

Spatial ambisonic delay in syn mode.

`synDelay` generates spatial components in ambisonics from one mono signal thanks to ambisonic delay.
The delay time is defined for each spatial component among P=2\*N+1 at the ambisonic order `N`.


#### Usage

```
_ : synDelay(N, ld, wf, lf) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `ld`: list of delay times (in samples)
* `wf`: window frequency (in Hz) for the overlapped delay
* `lf`: list of feedback amounts

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
synDelay_test = monoSignal(440) : ho.synDelay(1, (0, 100, 200), 5, (0, 0.2, 0.2));
```

----

### `(ho.)fxGain`

Gain controller for ambisonic components in fx mode.

`fxGain` applies a gain to spatial components already created.
The gain is defined for each spatial component among P=2\*N+1 at the ambisonic order `N`.


#### Usage

```
si.bus(2*N+1) : fxGain(N, lg) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `lg`: list of gains

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
fxGain_test = ho.encoder(1, monoSignal(440), 0.5) : ho.fxGain(1, (1, 0.5, 0.25));
```

----

### `(ho.)synGain`

Gain controller for ambisonic components in syn mode.

`synGain` generates spatial components in ambisonics from one mono signal.
The gain is defined for each spatial component among P=2\*N+1 at the ambisonic order `N`.


#### Usage

```
_ : synGain(N, lg) : si.bus(2*N+1)
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `lg`: list of gains

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
synGain_test = monoSignal(440) : ho.synGain(1, (1, 0.5, 0.25));
```

## 3D Functions

Functions for the spherical harmonics, the 3D ambisonic representation of a sound
field: at order `N`, a sound field is carried by `(N+1)*(N+1)` signals (ACN ordering,
SN3D normalization). This part groups the encoders and decoders, the optimization
functions and the 3D versions of the analysis functions and spatial sound processes.

## 3D Encoding Functions

Encoders turn one or several mono signals and their directions (azimuth and
elevation) into the `(N+1)*(N+1)` spherical harmonics; the decoder turns them into
the signals of loudspeakers placed at given directions.

----

### `(ho.)encoder3D`

Ambisonic encoder. Encodes a signal in the spherical harmonics domain
depending on an order of decomposition, an angle and an elevation. This encoder uses 
SN3D norm and ACN channel ordering. Produces the (N+1)*(N+1) spherical harmonics.

#### Usage

```
encoder3D(N, x, a, e) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `x`: the signal
* `a`: the angle
* `e`: the elevation

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
encoder3D_base = ho.encoder3D(1, monoSignal(440), 0.0, 0.0);
monoSignal(freq) = os.tosc(freq);
encoder3D_test = encoder3D_base;
encoder3D_modulated_test = ho.encoder3D(1, os.tosc(440), ma.PI*tri, ma.PI*(tri - 0.5)) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
```

----

### `(ho.)rEncoder3D`

Ambisonic encoder in 3D including source rotation. A mono signal is encoded at a certain ambisonic order
with two possible modes: either rotation with 2 angular speeds (azimuth and elevation), or static with a fixed pair of angles.

`rEncoder3D` is a standard Faust function.

#### Usage

```
_ : rEncoder3D(N, azsp, elsp, az, el, it) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `azsp`: the azimuth speed expressed as angular speed (2PI/sec), positive or negative
* `elsp`: the elevation speed expressed as angular speed (2PI/sec), positive or negative
* `az`: the fixed azimuth when the azimuth rotation stops (azsp = 0) in radians
* `el`: the fixed elevation when the elevation rotation stops (elsp = 0) in radians
* `it` : interpolation time (in milliseconds) between the rotation and the fixed modes

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
rEncoder3D_test = monoSignal(440) : ho.rEncoder3D(1, 0.5, 0.3, 0.0, 0.0, 0.05);
```

----

### `(ho.)aleaEncoder3D`

Ambisonic aleatory encoder in 3D. A mono signal is encoded at an ambisonic order
with a random position of the source around an azimuth and an elevation inside an azimuth range and an elevation range.

#### Usage

```
_ : aleaEncoder3D(N, freq, azimuth, elevation, deltaAzimuth, deltaElevation, indA, indE) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `freq`: the frequency in Hz of update of the random position of the source
* `azimuth`: the azimuth in radians on which the source is centered
* `elevation`: the elevation in radians on which the source is centered
* `deltaAzimuth` : the range of azimuth variation of the source in radians
* `deltaElevation` : the range of elevation variation of the source in radians
* `indA` : the index of the random azimuth generator, used when there are several random encoders, but can be left to 0 when there is only one.
* `indE` : the index of the random elevation generator, used when there are several random encoders, but can be left to 1 when there is only one.

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
aleaEncoder3D_test = monoSignal(440) : ho.aleaEncoder3D(1, 10, 0.25, 0.25, 3.14, 1.15, 0, 1);
```

----

### `(ho.)multiEncoder3D`

3D Encoding of a set of P signals distributed on the unit sphere according to lists of azimuth and elevation speeds and angles

#### Usage

```
si.bus(P) : multiEncoder3D(N, lAzSpeed, lElSpeed, lAz, lEl, it) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `lAzSpeed` : a list of azimuth speeds in turns per second (one speed per input signal, positive or negative)
* `lElSpeed` : a list of elevation speeds in turns per second (one speed per input signal, positive or negative)
* `lAz` : a list of azimuth angles in radians on the unit sphere to localize the sources (one angle per input signal) when their azimuth speed is 0
* `lEl` : a list of elevation angles in radians on the unit sphere to localize the sources (one angle per input signal) when their elevation speed is 0
* `it` : interpolation time (in milliseconds) between the rotation and the fixed modes.

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
stereoSignal(f1, f2) = monoSignal(f1), monoSignal(f2);
multiEncoder3D_test = stereoSignal(440, 660) : ho.multiEncoder3D(1, (0.5, 0), (0, 0.25), (0, 1.57), (0, 0.5), 0.05);
```

----

### `(ho.)multiAleaEncoder3D`

3D aleatory encoding of a set of P signals.
The signals are distributed on the unit sphere.
Each of them is centered around an azimuth and an elevation,
within an azimuth range, an elevation range, and updated at certain frequencies.

#### Usage

```
si.bus(outputs(lAz)) : multiAleaEncoder3D(N, lFreq, lAz, lEl, lDeltaAz, lDeltaEl) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `lFreq` : a list of frequencies in Hz of update of the random position of each source
* `lAz` : a list of azimuths in radians on which each source is centered
* `lEl` : a list of elevations in radians on which each source is centered
* `lDeltaAz` : a list of ranges of azimuth variation of each source in radians
* `lDeltaEl` : a list of ranges of elevation variation of each source in radians

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
stereoSignal(f1, f2) = monoSignal(f1), monoSignal(f2);
multiAleaEncoder3D_test = stereoSignal(440, 660) : ho.multiAleaEncoder3D(1, (10, 5), (0, 1.57), (0, 0.5), (0.8, 0.8), (0.35, 0.35));
```

----

### `(ho.)decoder3D`

Regular ambisonic 3D decoder. Decodes an ambisonic sound field for a spherical
array of loudspeakers using a direct decoding technique. This decoder uses 
SN3D norm and ACN channel ordering. The length of the list determines the 
number of loudspeakers. 

#### Usage

```
decoder3D(N, la, le, g) : _,_,...
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `la`: the list of loudspeaker azimuths in degrees
* `le`: the list of loudspeaker elevations in degrees
* `g` : gain between 0 and 1

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
decoder3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.decoder3D(1, (0, 90, 180, 270, 0, 0), (0, 0, 0, 0, 90, -90), 1);
```

## 3D Optimization Functions

Functions to weight the spherical harmonics signals depending on the ambisonic optimization.
It can be `basic` for no optimization, `maxRe` or `inPhase`.

----

### `(ho.)optimBasic3D`

The basic optimization has no effect and should be used for a perfect
sphere of loudspeakers with one listener at the exact center of the loudspeaker
array.

#### Usage

```
si.bus((N+1)*(N+1)) : optimBasic3D(N) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder3D_base = ho.encoder3D(1, monoSignal(440), 0.0, 0.0);
monoSignal(freq) = os.tosc(freq);
optimBasic3D_test = encoder3D_base : ho.optimBasic3D(1);
```

----

### `(ho.)optimMaxRe3D`

The maxRe optimization optimizes the energy vector. It should be used for an
audience confined in the center of the loudspeaker array.

#### Usage

```
si.bus((N+1)*(N+1)) : optimMaxRe3D(N) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder3D_base = ho.encoder3D(1, monoSignal(440), 0.0, 0.0);
monoSignal(freq) = os.tosc(freq);
optimMaxRe3D_test = encoder3D_base : ho.optimMaxRe3D(1);
```

----

### `(ho.)optimInPhase3D`

The inPhase optimization optimizes the energy vector and puts all loudspeaker signals
in phase. It should be used for a large audience.

#### Usage

```
si.bus((N+1)*(N+1)) : optimInPhase3D(N) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder3D_base = ho.encoder3D(1, monoSignal(440), 0.0, 0.0);
monoSignal(freq) = os.tosc(freq);
optimInPhase3D_test = encoder3D_base : ho.optimInPhase3D(1);
```

----

### `(ho.)optim3D`

Ambisonic optimizer including the three elementary optimizers:
`(ho.)optimBasic3D`, `(ho.)optimMaxRe3D` and `(ho.)optimInPhase3D`.

#### Usage

```
_,_, ... : optim3D(N, ot) : _,_, ...
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `ot` : optimization type (0 for optimBasic, 1 for optimMaxRe, 2 for optimInPhase)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
encoder3D_base = ho.encoder3D(1, monoSignal(440), 0.0, 0.0);
monoSignal(freq) = os.tosc(freq);
optim3D_test = encoder3D_base : ho.optim3D(1, 2);
```

----

### `(ho.)vectorVE3D`

The velocity vector is valid for frequencies below 700 Hz, its direction corresponds 

#### Usage

```
si.bus(outputs(lAz)) : vectorVE3D(lAz, lEl) : _,_,_,_,_,_
```

Where:

* `lAz`: the list of azimuths in degrees
* `lEl`: the list of elevations in degrees

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
vectorVE3D_test = monoSignal(440) : ho.rEncoder3D(1, 0.5, 0.25, 0, 0, 0.05) : ho.decoder3D(1, (0, 90, 180, 270, 0, 0), (0, 0, 0, 0, 90, -90), 1) : ho.vectorVE3D((0, 90, 180, 270, 0, 0), (0, 0, 0, 0, 90, -90));
```

----

### `(ho.)wider3D`

Can be used to widen the diffusion of a localized sound. The order-dependent
signals are weighted with a power law so that the changes are perceived
as linear.

#### Usage

```
si.bus((N+1)*(N+1)) : wider3D(N,w) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `w`: the width value between 0 - 1

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
wider3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.wider3D(1, 0.5);
```

----

### `(ho.)fxDecorrelation3D`

Spatial ambisonic decorrelation in fx mode.

`fxDecorrelation3D` applies decorrelations to spatial components already created.
The decorrelation is defined for each #i spatial component among P=(N+1)^2 in 3D as a delay of 0 
if factor `fa` is under a certain value 1-(i+1)/P and d\*F((i+1)/P) otherwise,
where `d` is the maximum delay applied (in samples) and F is a distribution function for durations.
The user can choose this delay time distribution among 22 different ones.
The delay increases according to the index of ambisonic components.
But it increases at each step and it is modulated by a threshold.
For the 3D decorrelation, the user can choose the increment order among 3 different ones. 
Therefore, delays are progressively revealed when the factor increases:

* when the factor is close to 0, only upper components are delayed;
* when the factor increases, more and more components are delayed.



#### Usage

```
si.bus((N+1)*(N+1)) : fxDecorrelation3D(N, d, wf, fa, fd, tf, md) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `d`: the maximum delay applied (in samples)
* `wf`: window frequency (in Hz) for the overlapped delay
* `fa`: decorrelation factor (between 0 and 1)
* `fd`: feedback / level of reinjection (between 0 and 1)
* `tf`: type of function of delay distribution (integer, between 0 and 21)
* `md`: type of distribution ordering (integer between 0 and 2)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
fxDecorrelation3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.fxDecorrelation3D(1, 1024, 5, 0.5, 0.2, 0, 1);
```

----

### `(ho.)synDecorrelation3D`

Spatial ambisonic decorrelation in syn mode.

`synDecorrelation3D` creates decorrelated spatial components from one mono source.
The decorrelation is defined for each #i spatial component among P=(N+1)^2 in 3D as a delay of 0 
if factor `fa` is under a certain value 1-(i+1)/P and d\*F((i+1)/P) otherwise,
where `d` is the maximum delay applied (in samples) and F is a distribution function for durations.
The user can choose this delay time distribution among 22 different ones.
The delay increases according to the index of ambisonic components.
But it increases at each step and it is modulated by a threshold.
For the 2D decorrelation, the increment order follows the Ambisonics Channel Number. 
For the 3D decorrelation, the user can choose the increment order among 3 different ones. 
Therefore, delays are progressively revealed when the factor increases:

* when the factor is close to 0, only upper components are delayed;
* when the factor increases, more and more components are delayed.


#### Usage

```
_ : synDecorrelation3D(N, d, wf, fa, fd, tf, md) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `d`: the maximum delay applied (in samples)
* `wf`: window frequency (in Hz) for the overlapped delay
* `fa`: decorrelation factor (between 0 and 1)
* `fd`: feedback / level of reinjection (between 0 and 1)
* `tf`: type of function of delay distribution (integer, between 0 and 21)
* `md`: type of distribution ordering (integer between 0 and 2)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
synDecorrelation3D_test = monoSignal(440) : ho.synDecorrelation3D(1, 1024, 5, 0.5, 0.2, 0, 2);
```

----

### `(ho.)fxRingMod3D`

Spatial ring modulation in fx mode.

`fxRingMod3D` applies ring modulation to spatial components already created.
The ring modulation is defined for each spatial component among P=(N+1)^2 at the ambisonic order `N` in 3D.
For each spatial component #i, the result is either the original signal or a ring modulated signal
according to a threshold that is i/P.

The general process is driven by a factor `fa` between 0 and 1 and a modulation frequency `f0`.
If `fa` is greater than the threshold (P-i-1)/P, the ith ring modulator is on with carrier frequency of f0\*(i+1)/P.
On the contrary, it provides the original signal.



#### Usage

```
si.bus((N+1)*(N+1)) : fxRingMod3D(N, f0, fa, tf, md) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `f0`: the maximum frequency of modulation applied (in Hz)
* `fa`: modulation factor (between 0 and 1)
* `tf`: type of function of modulation distribution (integer, between 0 and 21)
* `md`: type of distribution ordering (integer between 0 and 2)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
fxRingMod3D_test = ho.encoder3D(1, monoSignal(440), 0.3, 0.2) : ho.fxRingMod3D(1, 200, 0.5, 0, 1);
```

----

### `(ho.)synRingMod3D`

Spatial ring modulation in syn mode.

`synRingMod3D` generates modulated spatial components from one mono source.
The ring modulation is defined for each spatial component among P=(N+1)^2 at the ambisonic order `N` in 3D.
For each spatial component #i, the result is either the original signal or a ring modulated signal
according to a threshold that is i/P.

The general process is driven by a factor `fa` between 0 and 1 and a modulation frequency `f0`.
If `fa` is greater than the threshold (P-i-1)/P, the ith ring modulator is on with carrier frequency of f0\*(i+1)/P.
On the contrary, it provides the original signal.



#### Usage

```
_ : synRingMod3D(N, f0, fa, tf, md) : si.bus((N+1)*(N+1))
```

Where:

* `N`: the ambisonic order (constant numerical expression)
* `f0`: the maximum frequency of modulation applied (in Hz)
* `fa`: modulation factor (between 0 and 1)
* `tf`: type of function of modulation distribution (integer, between 0 and 21)
* `md`: type of distribution ordering (integer between 0 and 2)

#### Test
```
ho = library("hoa.lib");
os = library("oscillators.lib");
monoSignal(freq) = os.tosc(freq);
synRingMod3D_test = monoSignal(440) : ho.synRingMod3D(1, 200, 0.5, 0, 2);
```
