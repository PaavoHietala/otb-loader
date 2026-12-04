'''
Unified entry point: otb.load(filename) returns the reader matching the file type.
'''

from pathlib import Path

from otb4 import OTB4
from otbbase import OTBBase
from otbplus import OTBplus

# Add new formats here.
READERS = {
    '.otb+': OTBplus,
    '.zip': OTBplus,
    '.otb4': OTB4,
}


def load(file_path):
    '''
    Load a recording with the reader matching its file extension.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to a ``.otb+``, ``.zip`` or ``.otb4`` file.

    Returns
    -------
    OTBBase
        An `OTBplus` or `OTB4` instance.

    Raises
    ------
    ValueError
        If the extension is not in `READERS`.
    FileNotFoundError
        If the file does not exist.
    '''

    file_path = Path(file_path)
    reader = READERS.get(file_path.suffix.lower())
    if reader is None:
        raise ValueError(f'Unsupported OTB file extension: {file_path.suffix}')
    return reader(file_path)


__all__ = ['OTBBase', 'OTBplus', 'OTB4', 'load', 'READERS']
