# OTB+ File Reader

Python reader for OT Bioelettronica biosignal files (.otb+).

## Installation

```bash
pip install numpy matplotlib
```

## Usage

### Basic Loading

```python
from otb import OTBplus

# Load file
raw = OTBplus('recording.otb+')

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
raw.plot(n_channels = 10)
```

### Working with Data

```python
# Data shape: (n_channels, n_samples)
print(f'Shape: {raw.data.shape}')
print(f'Duration: {raw.info["duration"]:.2f} seconds')
print(f'Sampling rate: {raw.sfreq} Hz')

# Extract specific channels
ch_indices = [0, 5, 10]
subset = raw.data[ch_indices, :]
```

## Notes

Rewritten from scratch based on [OTB-Python](https://github.com/OTBioelettronica/OTB-Python) scripts. For research use only.

## License

BSD 3-Clause License. See [LICENSE](LICENSE) for details.
