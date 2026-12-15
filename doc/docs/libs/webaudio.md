#  webaudio.lib 

An implementation of the WebAudio API filters (https://www.w3.org/TR/webaudio/). Its official prefix is `wa`.

This library implements WebAudio filters, using their C++ version as a starting point, 
taken from the Mozilla Firefox implementation.

The cutoff, detune included, is kept between 0.01 and 0.99 times the Nyquist
frequency, a limit the Web Audio API does not have: no `f0` below 220.5 Hz at
44.1 kHz, 240 Hz at 48 kHz, 960 Hz at 192 kHz. Below it `fi.tf2`, which realizes
these filters, loses its precision in single precision. A sweep or a modulation
of `f0` stops at that frequency, which moves with the sample rate.

#### References

* [https://github.com/grame-cncm/faustlibraries/blob/master/webaudio.lib](https://github.com/grame-cncm/faustlibraries/blob/master/webaudio.lib)

----

### `BiquadFilter`

Environment holding the normalized biquad coefficient sets
(`b0,b1,b2,a1,a2`, ready for `fi.tf2`) of the Web Audio filters below,
computed from the Web Audio API specification formulas.

#### Usage

```
BiquadFilter(f0, dBgain, Q, aDetune).lowpass2 // or .highpass2, .bandpass2,
                   // .notch2, .allpass2, .peaking2, .lowshelf2, .highshelf2
```

Where:

* `f0`: center/cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `dBgain`: gain in dB (used by the peaking and shelving filters)
* `Q`: quality factor
* `aDetune`: detune amount in cents

#### Test
```
wa = library("webaudio.lib");
BiquadFilter_test = wa.BiquadFilter(1000, 6, 1, 0).lowpass2;
```

----

### `(wa.)lowpass2`

![lowpass2 — response plots](../img/wa_lowpass2.svg)

Standard second-order resonant lowpass filter with 12dB/octave rolloff.
Frequencies below the cutoff pass through, frequencies above it are attenuated.

#### Usage

```
_ : lowpass2(f0, Q, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `Q`: the quality factor
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
lowpass2_test = os.tosc(440) : wa.lowpass2(1000, 0.707, 0);
lowpass2_slider_test = os.tosc(440) : wa.lowpass2(hslider("lowpass2:f0", 1000, 20, 20000, 1), hslider("lowpass2:Q", 0.707, 0.1, 20, 0.001), hslider("lowpass2:dtune", 0, -1200, 1200, 1));
lowpass2_modulated_test = no.noise : wa.lowpass2(20*pow(250, tri), 0.707, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
lowpass2_jump_test = no.noise : wa.lowpass2(20*pow(250, sq), 0.707, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#98](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#98)

----

### `(wa.)highpass2`

![highpass2 — response plots](../img/wa_highpass2.svg)

Standard second-order resonant highpass filter with 12dB/octave rolloff.
Frequencies below the cutoff are attenuated, frequencies above it pass through.

#### Usage

```
_ : highpass2(f0, Q, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `Q`: the quality factor
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
highpass2_test = os.tosc(440) : wa.highpass2(1000, 0.707, 0);
highpass2_slider_test = os.tosc(440) : wa.highpass2(hslider("highpass2:f0", 1000, 20, 20000, 1), hslider("highpass2:Q", 0.707, 0.1, 20, 0.001), hslider("highpass2:dtune", 0, -1200, 1200, 1));
highpass2_modulated_test = no.noise : wa.highpass2(20*pow(250, tri), 0.707, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
highpass2_jump_test = no.noise : wa.highpass2(20*pow(250, sq), 0.707, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#127](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#127)

----

### `(wa.)bandpass2`

![bandpass2 — response plots](../img/wa_bandpass2.svg)

Standard second-order bandpass filter.
Frequencies outside the given range of frequencies are attenuated, the frequencies inside it pass through.

#### Usage

```
_ : bandpass2(f0, Q, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `Q`: the quality factor
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
bandpass2_test = os.tosc(440) : wa.bandpass2(1000, 1, 0);
bandpass2_slider_test = os.tosc(440) : wa.bandpass2(hslider("bandpass2:f0", 1000, 20, 20000, 1), hslider("bandpass2:Q", 1, 0.1, 20, 0.001), hslider("bandpass2:dtune", 0, -1200, 1200, 1));
bandpass2_modulated_test = no.noise : wa.bandpass2(20*pow(250, tri), 1, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
bandpass2_jump_test = no.noise : wa.bandpass2(20*pow(250, sq), 1, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#334](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#334)

----

### `(wa.)notch2`

![notch2 — response plots](../img/wa_notch2.svg)

Standard notch filter, also called a band-stop or band-rejection filter.
It is the opposite of a bandpass filter: frequencies outside the given range of frequencies 
pass through, frequencies inside it are attenuated.

#### Usage

```
_ : notch2(f0, Q, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `Q`: the quality factor
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
notch2_test = os.tosc(440) : wa.notch2(1000, 1, 0);
notch2_slider_test = os.tosc(440) : wa.notch2(hslider("notch2:f0", 1000, 20, 20000, 1), hslider("notch2:Q", 1, 0.1, 20, 0.001), hslider("notch2:dtune", 0, -1200, 1200, 1));
notch2_modulated_test = no.noise : wa.notch2(20*pow(250, tri), 1, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
notch2_jump_test = no.noise : wa.notch2(20*pow(250, sq), 1, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#301](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#301)

----

### `(wa.)allpass2`

![allpass2 — response plots](../img/wa_allpass2.svg)

Standard second-order allpass filter. It lets all frequencies through,
but changes the phase-relationship between the various frequencies.

#### Usage

```
_ : allpass2(f0, Q, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `Q`: the quality factor
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
allpass2_test = os.tosc(440) : wa.allpass2(1000, 1, 0);
allpass2_slider_test = os.tosc(440) : wa.allpass2(hslider("allpass2:f0", 1000, 20, 20000, 1), hslider("allpass2:Q", 1, 0.1, 20, 0.001), hslider("allpass2:dtune", 0, -1200, 1200, 1));
allpass2_modulated_test = no.noise : wa.allpass2(20*pow(250, tri), 1, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
allpass2_jump_test = no.noise : wa.allpass2(20*pow(250, sq), 1, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#268](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#268)

----

### `(wa.)peaking2`

![peaking2 — response plots](../img/wa_peaking2.svg)

Frequencies inside the range get a boost or an attenuation, frequencies outside it are unchanged.

#### Usage

```
_ : peaking2(f0, gain, Q, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `gain`: the gain in dB
* `Q`: the quality factor
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
peaking2_test = os.tosc(440) : wa.peaking2(1000, 3, 1, 0);
peaking2_slider_test = os.tosc(440) : wa.peaking2(hslider("peaking2:f0", 1000, 20, 20000, 1), hslider("peaking2:gain", 3, -24, 24, 0.1), hslider("peaking2:Q", 1, 0.1, 20, 0.001), hslider("peaking2:dtune", 0, -1200, 1200, 1));
peaking2_modulated_test = no.noise : wa.peaking2(20*pow(250, tri), 3, 1, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
peaking2_jump_test = no.noise : wa.peaking2(20*pow(250, sq), 3, 1, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#233](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#233)

----

### `(wa.)lowshelf2`

![lowshelf2 — response plots](../img/wa_lowshelf2.svg)

Standard second-order lowshelf filter.
Frequencies lower than the frequency get a boost, or an attenuation, frequencies over it are unchanged.

#### Usage

```
_ : lowshelf2(f0, gain, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `gain`: the gain in dB
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
lowshelf2_test = os.tosc(440) : wa.lowshelf2(500, 6, 0);
lowshelf2_slider_test = os.tosc(440) : wa.lowshelf2(hslider("lowshelf2:f0", 500, 20, 20000, 1), hslider("lowshelf2:gain", 6, -24, 24, 0.1), hslider("lowshelf2:dtune", 0, -1200, 1200, 1));
lowshelf2_modulated_test = no.noise : wa.lowshelf2(20*pow(250, tri), 6, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
lowshelf2_jump_test = no.noise : wa.lowshelf2(20*pow(250, sq), 6, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#169](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#169)

----

### `(wa.)highshelf2`

![highshelf2 — response plots](../img/wa_highshelf2.svg)

Standard second-order highshelf filter.
Frequencies higher than the frequency get a boost or an attenuation, frequencies lower than it are unchanged.

#### Usage

```
_ : highshelf2(f0, gain, dtune) : _
```

Where:

* `f0`: cutoff frequency in Hz, at least 0.005 times the sample rate, at most 0.495
* `gain`: the gain in dB
* `dtune`: detuning of the frequency in cents

#### Test
```
wa = library("webaudio.lib");
os = library("oscillators.lib");
ba = library("basics.lib");
ma = library("maths.lib");
no = library("noises.lib");
highshelf2_test = os.tosc(440) : wa.highshelf2(2000, -6, 0);
highshelf2_slider_test = os.tosc(440) : wa.highshelf2(hslider("highshelf2:f0", 2000, 20, 20000, 1), hslider("highshelf2:gain", -6, -24, 24, 0.1), hslider("highshelf2:dtune", 0, -1200, 1200, 1));
highshelf2_modulated_test = no.noise : wa.highshelf2(20*pow(250, tri), -6, 0) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
highshelf2_jump_test = no.noise : wa.highshelf2(20*pow(250, sq), -6, 0) with { P = int(ma.SR/10); sq = ba.period(2*P) < P; };
```

#### References

* [https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#201](https://searchfox.org/mozilla-central/source/dom/media/webaudio/blink/Biquad.cpp#201)
