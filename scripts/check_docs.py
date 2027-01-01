"""Check local Markdown links and the documented public software entry points."""
from pathlib import Path
import re
import tomllib

root = Path(__file__).resolve().parents[1]
errors = []
for p in [root / 'README.md', root / 'README.ko.md', root / 'QUICKSTART.md', *sorted((root / 'docs').glob('*.md'))]:
    body = re.sub(r'```.*?```', '', p.read_text(encoding='utf-8-sig'), flags=re.S)
    for match in re.finditer(r'!?\[[^\]]*\]\(([^\s)]+)(?:\s+[^)]*)?\)', body):
        href = match.group(1).strip('<>')
        if href.startswith(('http:', 'https:', 'mailto:', '#')):
            continue
        target = href.split('#', 1)[0]
        if target and not (p.parent / target).exists():
            errors.append(f'{p.relative_to(root)}: missing target {target}')
meta = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8-sig'))['project']
assert meta['name'] == 'gas-facility-robot-sim'
assert meta['scripts']['gas-facility-sim'] == 'gas_facility_robot_sim.cli:main'
assert meta['dependencies'] == []
assert 'README.ko.md' in (root / 'README.md').read_text(encoding='utf-8')
assert 'gas_facility_robot_sim' in (root / 'examples/first_analysis.py').read_text(encoding='utf-8')
for error in errors:
    print(error)
print({'local_link_errors': len(errors), 'entry_point_metadata': 'valid'})
raise SystemExit(bool(errors))
