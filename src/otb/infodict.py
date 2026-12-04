'''
Formatted metadata dictionary shared by the OTB readers.
'''


class InfoDict(dict):
    '''
    Dictionary of recording metadata with a readable ``repr``.
    '''

    def __repr__(self):
        '''
        Return one line per key; lists are shown as item counts.
        '''

        lines = ['Recording Information:']
        for key, value in self.items():
            if isinstance(value, list):
                lines.append(f'  {key}: list with {len(value)} items')
            elif isinstance(value, float):
                lines.append(f'  {key}: {value:.2f}')
            else:
                lines.append(f'  {key}: {value}')
        return '\n'.join(lines)
