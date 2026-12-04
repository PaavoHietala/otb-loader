'''Reader for OTB4 archives with track-based metadata.'''

import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from otbplus import OTBplus


class OTB4(OTBplus):
    '''Load the first input track described by an OTB4 archive.'''

    def _load_file(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            self._extract_archive(tmp_dir)
            tracks_file = Path(tmp_dir) / 'Tracks_000.xml'

            if not tracks_file.is_file():
                raise FileNotFoundError('No Tracks_000.xml file found in OTB4 archive')

            tree = ET.parse(tracks_file)
            tracks = tree.getroot().findall('TrackInfo')
            track = next((item for item in tracks
                          if item.findtext('Title', '').startswith('IN')
                          and item.findtext('SignalStreamPath')),
                         None)

            if track is None:
                raise FileNotFoundError('No input track found in OTB4 archive')

            sig_file = Path(tmp_dir) / track.findtext('SignalStreamPath')
            if not sig_file.is_file():
                raise FileNotFoundError(f'Signal stream not found: {sig_file.name}')

            self._device_name = track.findtext('Device', 'Unknown')
            self.sfreq = float(track.findtext('SamplingFrequency'))
            self._ad_bits = int(track.findtext('ADC_Nbits'))
            self.n_channels = int(track.findtext('TotalChannelsInFile'))

            input_gain = float(track.findtext('Gain', '1'))
            self.ch_names = [f'Ch{idx:03d}' for idx in range(self.n_channels)]
            self._gains = [input_gain] * self.n_channels
            self._adapter_ids = [self._device_name] * self.n_channels
            self._ch_metadata = [{
                'description': '',
                'muscle': '',
                'side': '',
                'adapter_id': self._device_name,
                'adapter_description': '',
                'adapter_gain': input_gain,
                'high_pass_filter': '',
                'low_pass_filter': '',
                'prefix': '',
                'channel_id': ''
            } for _ in range(self.n_channels)]

            stream_tracks = [item for item in tracks
                             if item.findtext('SignalStreamPath') == track.findtext('SignalStreamPath')]
            for stream_track in stream_tracks:
                title = stream_track.findtext('Title', 'Signal')
                offset = int(stream_track.findtext('ChannelOffsetInSubPacket', '0'))
                gain = float(stream_track.findtext('Gain', '1'))
                descriptions = stream_track.find('StringsDescriptions')
                original_adapter = (descriptions.findtext('OriginalAdapter', '')
                                    if descriptions is not None else '')
                adapter_id = original_adapter or stream_track.findtext('Device', self._device_name)
                high_pass_filter = (descriptions.findtext('HighPassFilter', '')
                                    if descriptions is not None else '')
                low_pass_filter = (descriptions.findtext('LowPassFilter', '')
                                   if descriptions is not None else '')

                detail_values = {
                    'Track': title,
                    'Device': stream_track.findtext('Device', self._device_name),
                    'Sampling frequency': f'{stream_track.findtext("SamplingFrequency", "")} Hz',
                    'Mode': descriptions.findtext('Mode', '') if descriptions is not None else '',
                    'Firmware': descriptions.findtext('FirmwareVersion', '') if descriptions is not None else '',
                    'Original device': descriptions.findtext('OriginalDevice', '') if descriptions is not None else '',
                    'Original sensor': descriptions.findtext('OriginalSensor', '') if descriptions is not None else '',
                    'Accessory': descriptions.findtext('UsedAccessory', '') if descriptions is not None else '',
                    'File type': descriptions.findtext('FileType', '') if descriptions is not None else '',
                    'Start date': descriptions.findtext('StartDate', '') if descriptions is not None else '',
                    'End date': descriptions.findtext('EndDate', '') if descriptions is not None else '',
                    'ADC bits': stream_track.findtext('ADC_Nbits', ''),
                    'Sample size': stream_track.findtext('SampleSize', ''),
                    'Unit': stream_track.findtext('UnitOfMeasurement', '')
                }
                details = {label: value for label, value in detail_values.items() if value}

                for channel in stream_track.findall('./Channels/ChannelRapresentation'):
                    idx = offset + int(channel.findtext('Index'))
                    if not 0 <= idx < self.n_channels:
                        continue

                    label = channel.findtext('Label', '')
                    channel_title = title
                    if channel_title.startswith('Novecento+ '):
                        channel_title = channel_title[len('Novecento+ '):]
                    if channel_title == 'Quaternions':
                        channel_name = f'Quaternion {label}'
                    elif channel_title in ('Buffer', 'Ramp'):
                        channel_name = channel_title
                    else:
                        channel_name = label or self.ch_names[idx]

                    self.ch_names[idx] = channel_name
                    self._gains[idx] = gain
                    self._adapter_ids[idx] = adapter_id
                    self._ch_metadata[idx] = {
                        'description': f'{title} channel {label}' if label else title,
                        'muscle': '',
                        'side': '',
                        'adapter_id': adapter_id,
                        'adapter_description': stream_track.findtext('Device', self._device_name),
                        'adapter_gain': gain,
                        'high_pass_filter': high_pass_filter,
                        'low_pass_filter': low_pass_filter,
                        'prefix': '',
                        'channel_id': '',
                        'details': details
                    }

            self._raw_xml = tree
            self._load_signal_data(sig_file)
            self._apply_calibration()

    def __repr__(self):
        return (f'OTB4("{self.file_path.name}" | '
                f'{self._device_name} | '
                f'{self.n_channels} channels, '
                f'{self.sfreq:.0f} Hz, '
                f'{self.times[-1]:.2f} s)')
