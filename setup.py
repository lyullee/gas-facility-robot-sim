"""Bundle only hash-reviewed public files; never fetch external dependencies."""
import hashlib
import json
from pathlib import Path
import shutil
from setuptools import setup
from setuptools.command.build_py import build_py


class ReviewedBuild(build_py):
    def run(self):
        super().run()
        root = Path(__file__).resolve().parent
        manifest = json.loads((root / 'release-manifest.json').read_text(encoding='utf-8-sig'))
        target = Path(self.build_lib) / 'gas_facility_robot_sim' / '_bundle'
        for item in manifest['files']:
            source = root / item['path']
            if not source.resolve().is_relative_to(root) or source.is_symlink():
                raise ValueError('Invalid reviewed source path')
            if hashlib.sha256(source.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('Unreviewed file change: ' + item['path'])
            dest = target / item['path']
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        shutil.copyfile(root / 'release-manifest.json', target / 'release-manifest.json')

    def get_outputs(self, include_bytecode=1):
        outputs = super().get_outputs(include_bytecode)
        target = Path(self.build_lib) / 'gas_facility_robot_sim' / '_bundle'
        return outputs + [str(p) for p in target.rglob('*') if p.is_file()]


setup(cmdclass={'build_py': ReviewedBuild})
