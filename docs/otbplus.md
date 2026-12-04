# OTB+ format (`.otb+`)

Written by OTBioLab+. An `.otb+` file is a renamed **tar archive** (a `.zip` with the same contents is also accepted). It holds one recording.

## Contents

| File | Description |
|---|---|
| `<timestamp>.sig` | Raw samples, no header. Interleaved by sample (`order='F'` reshape to `(n_channels, n_samples)`). `int16` if `ad_bits` is 16, otherwise `int32`. |
| `<timestamp>.xml` | Metadata for the `.sig` file (same base name). |
| `patient.xml` | Subject and protocol information. |
| `markers_0.xml` | Event markers (may be empty). |
| `DockPanel.config`, `form_dock00.xml` | GUI layout of the acquisition software. |
| `*.pro`, `*.sip` | Optional task-protocol data (for example a trapezoidal path): `.pro` describes it, `.sip` holds its samples. |

The reader only uses the first `.sig` file and its `.xml`.

## `<timestamp>.xml`

```
Device  Name, SampleFrequency, ad_bits, DeviceTotalChannels, Firmware, ...
 └ Channels
    └ Adapter  ID, Description, Gain, HighPassFilter, LowPassFilter, ChannelStartIndex
       └ Channel  Index, Name, Description, Muscle, Side, ID, Prefix, Gain
```

- A channel's position in the `.sig` data is `Adapter.ChannelStartIndex + Channel.Index`.
- The XML stores **no conversion factor**. Samples are converted to physical units with a device- and adapter-specific table (`OTBplus._get_scale_factor`).

## Scaling factors

Each channel is multiplied by a factor chosen from `Device.Name` and the channel's `Adapter.ID`. The values come from the vendor's `OpenOTBplus.py` ([OTB-Python](https://github.com/OTBioelettronica/OTB-Python)). They are not derived from the file. Results are in mV for EMG channels, and control and quaternion channels are left unscaled (factor 1).

| `Device.Name` | `Adapter.ID` | Factor |
|---|---|---|
| `QUATTROCENTO`, `QUATTRO` | `Direct connection` | 0.1526 |
| | `AdapterControl` | 1 |
| | anything else | 0.00050863 |
| `DUE+`, `QUATTRO+` | `AdapterControl`, `AdapterQuaternions` | 1 |
| | anything else | 0.00024928 |
| `DUE` | `AdapterControl`, `AdapterQuaternions` | 1 |
| | anything else | 0.00025177 |
| `SESSANTAQUATTRO`, `SESSANTAQUATTRO+` | `AdapterControl`, `AdapterQuaternions` | 1 |
| | `Direct connection to Auxiliary Input` | 0.00014648 (16 bit), 0.00000057220 (24 bit) |
| | anything else | $4.8 / 2^{24} \cdot 1000 / g$ (see below) |
| `SYNCSTATION` | `AdapterControl`, `AdapterQuaternions` | 1 |
| | `Due+`, `Quattro+` | 0.00024928 |
| | `Direct connection to Syncstation Input` | 0.1526 |
| | `AdapterLoadCell` | 0.00037217 |
| | anything else | 0.00028610 |
| any other device | `AdapterControl`, `AdapterQuaternions` | 1 |
| | `Direct connection to Auxiliary Input` | 0.00000057220 |
| | anything else | $4.8 / 2^{24} \cdot 1000 / \text{Gain}$ |

For SESSANTAQUATTRO the gain $g$ is the adapter `Gain` remapped by ADC resolution:

| `ad_bits` | `Gain` → $g$ |
|---|---|
| 16 | 256 → 1, 128 → 0.5, 64 → 0.75 |
| 24 | 1 → 1, 0.5 → 2, 0.25 → 3, 0.125 → 4 |

Other gain values are used as is.

Notes:

- Device names are matched exactly. A name such as `QUATTROCENTO; ID=Unknown` (as in the example recording) does not match `QUATTROCENTO` and uses the "any other device" rows.
- `AdapterQuaternions` is only treated as unscaled for the devices that list it. QUATTROCENTO has no such rule.
