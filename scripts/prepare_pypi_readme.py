"""Render repository-relative links as version-pinned public URLs for PyPI."""
from pathlib import Path
import re
import tomllib

root = Path(__file__).resolve().parents[1]
version = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8-sig'))['project']['version']
def replace(match):
    image, label, url = match.groups()
    if url.startswith(('http:', 'https:', '#', 'mailto:')):
        return match.group(0)
    base = ('https://raw.githubusercontent.com/lyullee/gas-facility-robot-sim/' if image else 'https://github.com/lyullee/gas-facility-robot-sim/blob/') + 'v' + version + '/'
    return f'{image}[{label}]({base}{url})'
text = re.sub(r'(!?)\[([^\]]*)\]\(([^\s)]+)\)', replace, (root / 'README.md').read_text(encoding='utf-8'))
(root / 'docs/PYPI_README.md').write_text(text, encoding='utf-8')
print('Prepared PyPI description with version-pinned links and image URLs')
