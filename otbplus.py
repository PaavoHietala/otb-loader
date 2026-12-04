'''
Reader for OTB+ archives with adapter-based XML metadata.
'''

import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from otbbase import OTBBase


class OTBplus(OTBBase):
    '''
    Reader for OTB+ recordings (see ``docs/otbplus.md``).

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the ``.otb+`` (tar) or ``.zip`` file.

    Attributes
    ----------
    See `OTBBase`.
    '''

    def _load_file(self):
        '''
        Extract the archive, parse metadata and load calibrated signal data.

        Raises
        ------
        FileNotFoundError
            If the archive has no ``.sig`` file.
        '''

        with tempfile.TemporaryDirectory() as tmp_dir:
            self._extract_archive(tmp_dir)
            sig_files = list(Path(tmp_dir).glob('*.sig'))

            if not sig_files:
                raise FileNotFoundError('No .sig file found in archive')

            sig_file = sig_files[0]
            xml_file = sig_file.with_suffix('.xml')
            self._parse_metadata(xml_file)
            self._scale_factors = [
                self._get_scale_factor(adapter_id, gain)
                for adapter_id, gain in zip(self._adapter_ids[:self.n_channels],
                                            self._gains[:self.n_channels])
            ]
            self._load_signal_data(sig_file)
            self._apply_calibration()

    def _get_scale_factor(self, adapter_id, gain):
        '''
        Look up the scale factor for a channel in the device table.

        The OTB+ XML stores no conversion factor. Constants are from
        OpenOTBplus.py in github.com/OTBioelettronica/OTB-Python.

        Parameters
        ----------
        adapter_id : str
            Adapter ``ID`` attribute of the channel.
        gain : float
            Adapter gain.

        Returns
        -------
        float
            Multiplier converting raw values to physical units.
        '''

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

    def _parse_metadata(self, xml_file):
        '''
        Parse device-level attributes and the adapters of the XML file.

        Parameters
        ----------
        xml_file : str or pathlib.Path
            Metadata file next to the ``.sig`` file.
        '''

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
        '''
        Fill channel names, gains, adapter IDs and per-channel metadata.

        Parameters
        ----------
        adapters : list of xml.etree.ElementTree.Element
            ``Adapter`` elements of the metadata file.
        '''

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
