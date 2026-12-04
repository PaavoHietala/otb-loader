# OTB+ File Reader

Python reader for OT Bioelettronica biosignal files (.otb+ and .otb4).

## Installation

```bash
pip install git+https://github.com/PaavoHietala/otb-loader.git
```

This also installs `numpy` and `matplotlib`. To pin a branch, tag or commit, append `@<ref>` to the URL. For development, clone the repository and run `pip install -e .`.

## Usage

### Basic Loading

```python
import otb

# The loader selects OTBplus or OTB4 based on the file extension.
raw = otb.load('recording.otb+')
# raw = otb.load('recording.otb4')

# Access data and metadata
data = raw.data        # numpy array (n_channels, n_samples)
times = raw.times      # time vector in seconds
sfreq = raw.sfreq      # sampling frequency in Hz
ch_names = raw.ch_names  # channel names

print(raw.info)        # print metadata
print(raw)             # object summary
```

### Plotting

```python
# Per-channel normalization (default) - each channel scaled independently
raw.plot()

# Global normalization - all channels scaled by same factor
raw.plot(mode = 'raw')

# Plot subset of channels
raw.plot(n_channels = 10) # plot first 10 channels
raw.plot(channels = [0, 2, 5])  # specify channel indices
```

Toggle interactive tooltips by pressing `t` while the plot window is active. Hover over channels to see their names and values at the cursor position.

## Notes

Rewritten from scratch based on [OTB-Python](https://github.com/OTBioelettronica/OTB-Python) scripts. For research use only.

## License

BSD 3-Clause License. See [LICENSE](LICENSE) for details.
