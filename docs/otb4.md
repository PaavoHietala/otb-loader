# OTB4 format (`.otb4`)

Written by OTBioLab 4. An `.otb4` file is a renamed **tar archive**. Unlike OTB+, several `.sig` streams can be stored, and metadata is described per *track*.

## Contents

| File | Description |
|---|---|
| `Tracks_000.xml` | `ArrayOfTrackInfo`: one `TrackInfo` per track (signals, quaternions, buffer, ramp, control data). Main metadata file. |
| `<id>.sig` | Raw sample streams, no header. Each stream is interleaved by sample, and several tracks can share one stream. |
| `TrapezoidalTracks_010.xml` | Tracks for task-protocol data (for example a trapezoidal path). |
| `DeviceParameters.xml` | Acquisition settings (`AdBits`, `SamplingFrequency`, `Gain`, `ADC_Range`). |
| `DockPanel.xml` | GUI layout of the acquisition software. |

## `TrackInfo` fields used

| Field | Meaning |
|---|---|
| `Title` | Track name. Input tracks start with `IN`. |
| `Device` | Device name. |
| `SignalStreamPath` | `.sig` file holding the samples. |
| `TotalChannelsInFile` | Channels interleaved in that stream. |
| `ChannelOffsetInSubPacket` | First stream channel of this track. |
| `SamplingFrequency` | Sampling rate in Hz. |
| `ADC_Nbits`, `SampleSize` | ADC resolution and bytes per sample. `ADC_Nbits` is 0 for control data. |
| `ADC_Range`, `Gain`, `UnitOfMeasurement`, `UnitOfMeasurementFactor` | Conversion to physical units. |
| `StringsDescriptions` | Mode, firmware, adapter, filters, start and end dates. |
| `Channels/ChannelRapresentation` | Per-channel `Index` and `Label`. |

## Conversion to physical units

The metadata carries the scale, so no device table is needed:

$$
\text{value} = \text{raw} \cdot \frac{R}{2^{N}} \cdot \frac{F}{G}
$$

where $R$ is `ADC_Range`, $N$ is `ADC_Nbits`, $F$ is `UnitOfMeasurementFactor` and $G$ is `Gain`.

Tracks with `ADC_Nbits` of 0 are left unscaled.

## Reader behaviour

`OTB4` loads the stream of the first `IN` track and takes metadata for every track that shares that stream. Other streams are ignored.
