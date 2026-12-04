'''
OTB+ File Reader for OT Bioelettronica Data.

This module provides a class-based interface for reading and analyzing OTB+
biosignal files. The class automatically loads signal data and metadata,
applies calibrations, and provides access to the resulting data and methods.
'''

import shutil
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt


class _InfoDict(dict):
    '''Custom dictionary subclass for formatted display of recording info.'''

    def __repr__(self):
        '''Return formatted string representation with all keys.'''

        lines = ['Recording Information:']
        for key, value in self.items():
            if isinstance(value, list):
                lines.append(f'  {key}: list with {len(value)} items')
            elif isinstance(value, float):
                lines.append(f'  {key}: {value:.2f}')
            else:
                lines.append(f'  {key}: {value}')
        return '\n'.join(lines)


class OTBplus:
    '''Class for loading and analyzing OTB+ biosignal files.'''

    def __init__(self, file_path):
        '''Initialize and load an OTB+ file.'''

        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f'File not found: {file_path}')
        self._load_file()

    def _load_file(self):
        '''Extract the archive, parse metadata, and load calibrated signal data.'''

        with tempfile.TemporaryDirectory() as tmp_dir:
            self._extract_archive(tmp_dir)
            sig_files = list(Path(tmp_dir).glob('*.sig'))

            if not sig_files:
                raise FileNotFoundError('No .sig file found in archive')

            sig_file = sig_files[0]
            xml_file = sig_file.with_suffix('.xml')
            self._parse_metadata(xml_file)
            self._load_signal_data(sig_file)
            self._apply_calibration()

    def _extract_archive(self, tmp_dir):
        '''Extract the archive to a temporary directory.'''

        if self.file_path.suffix.lower() == '.zip':
            shutil.unpack_archive(self.file_path, tmp_dir)
        else:
            with tarfile.open(self.file_path, 'r') as tar:
                tar.extractall(path=tmp_dir)

    def _parse_metadata(self, xml_file):
        '''Parse XML metadata from an OTB+ recording.'''

        tree = ET.parse(xml_file)
        root = tree.getroot()
        self._device_name = root.get('Name')
        self.sfreq = float(root.get('SampleFrequency'))
        self._ad_bits = int(root.get('ad_bits'))
        channels_elem = root.find('Channels')
        adapters = channels_elem.findall('Adapter')
        self._adapters = adapters
        self._parse_channels(adapters)
        self._raw_xml = tree

    def _parse_channels(self, adapters):
        '''Parse channel names, gains, adapter IDs, and channel metadata.'''

        self.ch_names = []
        self._gains = []
        self._adapter_ids = []
        self._ch_metadata = []

        for adapter in adapters:
            gain = float(adapter.get('Gain'))
            start_idx = int(adapter.get('ChannelStartIndex'))
            adapter_id = adapter.get('ID')
            adapter_desc = adapter.get('Description', '')
            adapter_hpf = adapter.get('HighPassFilter', '')
            adapter_lpf = adapter.get('LowPassFilter', '')

            for channel in adapter.findall('Channel'):
                idx = int(channel.get('Index'))
                pos = start_idx + idx
                name = channel.get('Name', f'Ch{pos:03d}')

                while len(self._gains) <= pos:
                    self._gains.append(0)
                    self.ch_names.append(f'Ch{len(self.ch_names):03d}')
                    self._adapter_ids.append('')
                    self._ch_metadata.append({})

                self._gains[pos] = gain
                self.ch_names[pos] = name
                self._adapter_ids[pos] = adapter_id
                self._ch_metadata[pos] = {
                    'description': channel.get('Description', ''),
                    'muscle': channel.get('Muscle', ''),
                    'side': channel.get('Side', ''),
                    'adapter_id': adapter_id,
                    'adapter_description': adapter_desc,
                    'adapter_gain': gain,
                    'high_pass_filter': adapter_hpf,
                    'low_pass_filter': adapter_lpf,
                    'prefix': channel.get('Prefix', ''),
                    'channel_id': channel.get('ID', '')
                }

        self.n_channels = len([gain for gain in self._gains if gain != 0])

    def _load_signal_data(self, sig_file):
        '''Load binary signal data and create the time vector.'''

        dtype = np.int16 if self._ad_bits == 16 else np.int32
        raw_data = np.fromfile(sig_file, dtype=dtype)
        self.data = raw_data.reshape((self.n_channels, -1), order='F').astype(np.float64)
        self.n_samples = self.data.shape[1]
        self.times = np.arange(self.n_samples) / self.sfreq

    def _apply_calibration(self):
        '''Apply device-specific calibration to convert values to physical units.'''

        gains = np.array(self._gains[:self.n_channels])
        for ch_idx in range(self.n_channels):
            adapter_id = self._adapter_ids[ch_idx]
            scale_factor = self._get_scale_factor(adapter_id, gains[ch_idx])
            self.data[ch_idx, :] *= scale_factor

    def _get_scale_factor(self, adapter_id, gain):
        '''Return a device- and adapter-specific scaling factor.'''

        device = self._device_name
        ad_bits = self._ad_bits

        if device in ['QUATTROCENTO', 'QUATTRO']:
            if adapter_id == 'Direct connection':
                return 0.1526
            elif adapter_id == 'AdapterControl':
                return 1.0
            else:
                return 0.00050863
        elif device in ['DUE+', 'QUATTRO+']:
            if adapter_id in ['AdapterControl', 'AdapterQuaternions']:
                return 1.0
            else:
                return 0.00024928
        elif device == 'DUE':
            if adapter_id in ['AdapterControl', 'AdapterQuaternions']:
                return 1.0
            else:
                return 0.00025177
        elif device in ['SESSANTAQUATTRO', 'SESSANTAQUATTRO+']:
            if adapter_id in ['AdapterControl', 'AdapterQuaternions']:
                return 1.0
            elif adapter_id == 'Direct connection to Auxiliary Input':
                return 0.00014648 if ad_bits == 16 else 0.00000057220
            else:
                gain_val = gain
                if ad_bits == 16:
                    gain_val = {256: 1, 128: 0.5, 64: 0.75}.get(gain_val, gain_val)
                elif ad_bits == 24:
                    gain_val = {1: 1, 0.5: 2, 0.25: 3, 0.125: 4}.get(gain_val, gain_val)
                return 4.8 / (2 ** 24) * 1000 / gain_val
        elif device == 'SYNCSTATION':
            if adapter_id in ['Due+', 'Quattro+']:
                return 0.00024928
            elif adapter_id == 'Direct connection to Syncstation Input':
                return 0.1526
            elif adapter_id == 'AdapterLoadCell':
                return 0.00037217
            elif adapter_id in ['AdapterControl', 'AdapterQuaternions']:
                return 1.0
            else:
                return 0.00028610
        else:
            if adapter_id == 'Direct connection to Auxiliary Input':
                return 0.00000057220
            elif adapter_id in ['AdapterControl', 'AdapterQuaternions']:
                return 1.0
            else:
                return 4.8 / (2 ** 24) * 1000 / gain

    @property
    def info(self):
        '''Return metadata information as a dictionary.'''

        return _InfoDict({
            'device_name': self._device_name,
            'sfreq': self.sfreq,
            'n_channels': self.n_channels,
            'n_samples': self.n_samples,
            'duration': self.times[-1],
            'ch_names': self.ch_names,
            'ad_bits': self._ad_bits,
            'ch_metadata': self._ch_metadata[:self.n_channels],
        })

    def _normalize_for_plot(self, channels, mode='per_channel'):
        '''Normalize channels for plotting with vertical separation.'''

        n_channels = len(channels)
        normalized = np.zeros((n_channels, self.n_samples))
        if mode == 'raw':
            global_max = np.max(np.abs(self.data[channels, :]))
            scale = 2 * global_max if global_max > 0 else 1.0
            for plot_idx, ch_idx in enumerate(channels):
                normalized[plot_idx, :] = self.data[ch_idx, :] / scale - plot_idx
        else:
            for plot_idx, ch_idx in enumerate(channels):
                ch_data = self.data[ch_idx, :]
                ch_max = np.max(np.abs(ch_data))
                if ch_max > 0:
                    normalized[plot_idx, :] = ch_data / (2 * ch_max) - plot_idx
                else:
                    normalized[plot_idx, :] = ch_data - plot_idx
        return normalized

    def _format_tooltip_text(self, ch_idx):
        '''Format tooltip text for a channel.'''

        metadata = self._ch_metadata[ch_idx]
        tooltip_lines = [f'Channel {ch_idx}: {self.ch_names[ch_idx]}']
        if metadata.get('description'):
            tooltip_lines.append(f'Description: {metadata["description"]}')
        if metadata.get('muscle') and metadata['muscle'] != 'Not defined':
            tooltip_lines.append(f'Muscle: {metadata["muscle"]}')
        if metadata.get('side') and metadata['side'] != 'Not Defined':
            tooltip_lines.append(f'Side: {metadata["side"]}')
        if metadata.get('adapter_id'):
            tooltip_lines.append(f'Adapter: {metadata["adapter_id"]}')
        if metadata.get('adapter_gain'):
            tooltip_lines.append(f'Gain: {metadata["adapter_gain"]}')
        if metadata.get('high_pass_filter'):
            high_pass_filter = metadata['high_pass_filter']
            suffix = '' if high_pass_filter.strip().lower().endswith('hz') else ' Hz'
            tooltip_lines.append(f'HPF: {high_pass_filter}{suffix}')
        if metadata.get('low_pass_filter'):
            low_pass_filter = metadata['low_pass_filter']
            suffix = '' if low_pass_filter.strip().lower().endswith('hz') else ' Hz'
            tooltip_lines.append(f'LPF: {low_pass_filter}{suffix}')
        for label, value in metadata.get('details', {}).items():
            if value:
                tooltip_lines.append(f'{label}: {value}')
        return '\n'.join(tooltip_lines)

    def _setup_interactive_tooltips(self, fig, ax, channels):
        '''Set up interactive tooltip functionality for the plot.'''

        annot = ax.annotate('',
                            xy=(0, 0),
                            xytext=(10, 10),
                            textcoords='offset points',
                            bbox=dict(boxstyle='round', fc='yellow', alpha=0.9),
                            fontsize=9,
                            visible=False,
                            animated=True)
        fig.canvas.draw()
        background = fig.canvas.copy_from_bbox(ax.bbox)
        hover_state = {
            'current_channel': None,
            'background': background,
            'enabled': True
        }

        def update_background(event=None):
            '''Update cached background after zoom or pan.'''

            annot.set_visible(False)
            fig.canvas.draw()
            hover_state['background'] = fig.canvas.copy_from_bbox(ax.bbox)
            hover_state['current_channel'] = None

        def toggle_tooltips(event):
            '''Toggle tooltips on or off with the 't' key.'''

            if event.key == 't':
                hover_state['enabled'] = not hover_state['enabled']
                hover_state['current_channel'] = None
                annot.set_visible(False)
                fig.canvas.draw()
                hover_state['background'] = fig.canvas.copy_from_bbox(ax.bbox)
                status = 'enabled' if hover_state['enabled'] else 'disabled'
                print(f'Tooltips {status} (press \'t\' to toggle)')

        def on_key_release(event):
            '''Update background after keyboard zoom operations.'''

            if event.key != 't':
                update_background(event)

        def on_hover(event):
            '''Handle mouse hover events to show or hide tooltips.'''

            if not hover_state['enabled'] or event.inaxes != ax or event.ydata is None:
                return
            for plot_idx, ch_idx in enumerate(channels):
                if abs(event.ydata - (-plot_idx)) < 0.3:
                    if hover_state['current_channel'] != ch_idx:
                        hover_state['current_channel'] = ch_idx
                        fig.canvas.restore_region(hover_state['background'])
                        annot.xy = (event.xdata, event.ydata)
                        annot.set_text(self._format_tooltip_text(ch_idx))
                        annot.set_visible(True)
                        ax.draw_artist(annot)
                        fig.canvas.blit(ax.bbox)
                    return
            if hover_state['current_channel'] is not None:
                hover_state['current_channel'] = None
                fig.canvas.restore_region(hover_state['background'])
                annot.set_visible(False)
                fig.canvas.blit(ax.bbox)

        fig.canvas.mpl_connect('motion_notify_event', on_hover)
        fig.canvas.mpl_connect('button_release_event', update_background)
        fig.canvas.mpl_connect('key_press_event', toggle_tooltips)
        fig.canvas.mpl_connect('key_release_event', on_key_release)
        fig.canvas.mpl_connect('resize_event', update_background)
        print('Press \'t\' to toggle tooltips on/off')

    def plot(self, mode='per_channel', n_channels=None, channels=None, tooltips=True):
        '''Plot the signal data with optional interactive hover tooltips.'''

        if channels is not None:
            channels = [idx for idx in channels if 0 <= idx < self.n_channels]
            if not channels:
                raise ValueError('No valid channel indices provided')
        else:
            if n_channels is None:
                n_channels = self.n_channels
            n_channels = min(n_channels, self.n_channels)
            channels = list(range(n_channels))

        plt.ion()
        fig, ax = plt.subplots(figsize=(14, min(10, len(channels) * 0.5 + 2)))
        plot_data = self._normalize_for_plot(channels, mode=mode)
        for plot_idx, ch_idx in enumerate(channels):
            ax.plot(self.times, plot_data[plot_idx, :],
                    linewidth=0.5,
                    label=self.ch_names[ch_idx])

        ax.set_yticks(-np.arange(len(channels)))
        ax.set_yticklabels([self.ch_names[i] for i in channels])
        ax.set_ylabel('Channel', fontsize=11)
        ax.set_xlabel('Time (s)', fontsize=11)
        ax.set_xlim(self.times[0], self.times[-1])
        ax.grid(alpha=0.3)
        title = (f'{self._device_name} Recording\n'
                 f'{self.sfreq:.0f} Hz | {self.n_channels} channels | '
                 f'{self.times[-1]:.2f} s duration')
        ax.set_title(title, fontsize=12, fontweight='bold')
        plt.tight_layout()
        plt.show()
        if tooltips:
            self._setup_interactive_tooltips(fig, ax, channels)
        return fig, ax

    def __repr__(self):
        '''Return a concise recording summary.'''

        return (f'OTBplus("{self.file_path.name}" | '
                f'{self._device_name} | '
                f'{self.n_channels} channels, '
                f'{self.sfreq:.0f} Hz, '
                f'{self.times[-1]:.2f} s)')


def load(file_path):
    '''Load an OTB recording using the class matching its file extension.'''

    file_path = Path(file_path)
    if file_path.suffix.lower() == '.otb4':
        from otb4 import OTB4
        return OTB4(file_path)
    if file_path.suffix.lower() in {'.otb+', '.zip'}:
        return OTBplus(file_path)
    raise ValueError(f'Unsupported OTB file extension: {file_path.suffix}')
