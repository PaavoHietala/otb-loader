'''
Base class for OT Bioelettronica biosignal readers.

Subclasses implement _load_file() to parse format-specific metadata; loading,
calibration, info and plotting are shared here.
'''

import shutil
import tarfile
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

from .infodict import InfoDict


class OTBBase:
    '''
    Shared behaviour for all OTB file readers.

    Subclasses implement `_load_file` and must set the attributes below
    (plus the private `_device_name`, `_ad_bits`, `_ch_metadata` and
    `_scale_factors`) before calling `_load_signal_data` and
    `_apply_calibration`.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the recording file.

    Attributes
    ----------
    file_path : pathlib.Path
        Path to the recording file.
    data : numpy.ndarray
        Calibrated signals, shape ``(n_channels, n_samples)``.
    times : numpy.ndarray
        Time vector in seconds, shape ``(n_samples,)``.
    sfreq : float
        Sampling frequency in Hz.
    ch_names : list of str
        Channel names.
    n_channels : int
        Number of channels in `data`.
    n_samples : int
        Number of samples per channel.

    Raises
    ------
    FileNotFoundError
        If `file_path` does not exist.
    '''

    def __init__(self, file_path):
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f'File not found: {file_path}')
        self._load_file()

    def _load_file(self):
        '''
        Parse metadata and load calibrated signal data.

        Raises
        ------
        NotImplementedError
            Always; must be overridden by subclasses.
        '''

        raise NotImplementedError

    def _extract_archive(self, tmp_dir):
        '''
        Extract the recording archive (zip or tar) into a directory.

        Parameters
        ----------
        tmp_dir : str
            Destination directory.
        '''

        if self.file_path.suffix.lower() == '.zip':
            shutil.unpack_archive(self.file_path, tmp_dir)
        else:
            with tarfile.open(self.file_path, 'r') as tar:
                tar.extractall(path=tmp_dir)

    def _load_signal_data(self, sig_file):
        '''
        Read a raw ``.sig`` file into `data` and build `times`.

        Parameters
        ----------
        sig_file : str or pathlib.Path
            Headerless sample stream, interleaved by sample. Read as int16
            if the ADC has 16 bits, otherwise int32.
        '''

        dtype = np.int16 if self._ad_bits == 16 else np.int32
        raw_data = np.fromfile(sig_file, dtype=dtype)
        self.data = raw_data.reshape((self.n_channels, -1), order='F').astype(np.float64)
        self.n_samples = self.data.shape[1]
        self.times = np.arange(self.n_samples) / self.sfreq

    def _apply_calibration(self):
        '''
        Multiply each channel of `data` in place by its scale factor.
        '''

        scales = np.asarray(self._scale_factors[:self.n_channels], dtype=np.float64)
        self.data *= scales[:, np.newaxis]

    @property
    def info(self):
        '''
        Recording metadata.

        Returns
        -------
        InfoDict
            Device name, sampling frequency, channel and sample counts,
            duration, channel names, ADC bits and per-channel metadata.
        '''

        return InfoDict({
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
        '''
        Scale channels and stack them vertically for plotting.

        Parameters
        ----------
        channels : list of int
            Channel indices to include.
        mode : {'per_channel', 'raw'}, default 'per_channel'
            ``'per_channel'`` scales each channel by its own peak;
            ``'raw'`` uses one common scale for all channels.

        Returns
        -------
        numpy.ndarray
            Shape ``(len(channels), n_samples)``; row ``i`` is offset by ``-i``.
        '''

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
        '''
        Build the hover tooltip text for a channel.

        Parameters
        ----------
        ch_idx : int
            Channel index.

        Returns
        -------
        str
            One line per available metadata field.
        '''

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
        '''
        Connect hover tooltips and key handlers to a channel plot.

        Press ``t`` in the figure to toggle tooltips.

        Parameters
        ----------
        fig : matplotlib.figure.Figure
            Figure to attach the event handlers to.
        ax : matplotlib.axes.Axes
            Axes showing the stacked channels.
        channels : list of int
            Channel indices in plotting order.
        '''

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
            '''
            Redraw and cache the axes background after zoom, pan or resize.

            Parameters
            ----------
            event : matplotlib.backend_bases.Event, optional
                Triggering event; unused.
            '''

            annot.set_visible(False)
            fig.canvas.draw()
            hover_state['background'] = fig.canvas.copy_from_bbox(ax.bbox)
            hover_state['current_channel'] = None

        def toggle_tooltips(event):
            '''
            Toggle tooltips when ``t`` is pressed.

            Parameters
            ----------
            event : matplotlib.backend_bases.KeyEvent
                Key press event.
            '''

            if event.key == 't':
                hover_state['enabled'] = not hover_state['enabled']
                hover_state['current_channel'] = None
                annot.set_visible(False)
                fig.canvas.draw()
                hover_state['background'] = fig.canvas.copy_from_bbox(ax.bbox)
                status = 'enabled' if hover_state['enabled'] else 'disabled'
                print(f'Tooltips {status} (press \'t\' to toggle)')

        def on_key_release(event):
            '''
            Refresh the cached background after keyboard zoom or pan.

            Parameters
            ----------
            event : matplotlib.backend_bases.KeyEvent
                Key release event; ``t`` is ignored.
            '''

            if event.key != 't':
                update_background(event)

        def on_hover(event):
            '''
            Show the tooltip of the channel under the cursor, or hide it.

            Parameters
            ----------
            event : matplotlib.backend_bases.MouseEvent
                Mouse motion event.
            '''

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
        '''
        Plot channels stacked vertically.

        Parameters
        ----------
        mode : {'per_channel', 'raw'}, default 'per_channel'
            ``'per_channel'`` scales each channel by its own peak;
            ``'raw'`` uses one common scale for all channels.
        n_channels : int, optional
            Plot the first `n_channels` channels. Ignored if `channels` is
            given. Defaults to all channels.
        channels : list of int, optional
            Channel indices to plot; out-of-range indices are dropped.
        tooltips : bool, default True
            Enable hover tooltips (toggle with ``t``).

        Returns
        -------
        fig : matplotlib.figure.Figure
        ax : matplotlib.axes.Axes

        Raises
        ------
        ValueError
            If `channels` contains no valid index.
        '''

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
        '''
        Return a one-line summary: class, file, device, size and duration.
        '''

        return (f'{type(self).__name__}("{self.file_path.name}" | '
                f'{self._device_name} | '
                f'{self.n_channels} channels, '
                f'{self.sfreq:.0f} Hz, '
                f'{self.times[-1]:.2f} s)')
