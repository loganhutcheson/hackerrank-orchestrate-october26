"""Validate and package source/reports without datasets, caches or credentials."""
import csv
from pathlib import Path
import zipfile
from main import ROOT, rows, validate


def main():
    with (ROOT / 'output.csv').open(newline='') as stream:
        predictions = list(csv.DictReader(stream))
    validate(predictions, rows('deletion_requests.csv'), rows('evidence_files.csv'))
    required = [ROOT / 'README.md', ROOT / 'requirements.txt', ROOT / 'AUDIT_TOMBSTONE.md',
        ROOT / 'skills/link-account/SKILL.md',
        ROOT / 'code/evaluation/evaluation_report.md', ROOT / 'code/evaluation/usage_report.md']
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    paths = required + sorted((ROOT / 'code').rglob('*.py'))
    paths += sorted((ROOT / 'code/evaluation').glob('*.md'))
    paths += sorted((ROOT / 'skills').rglob('SKILL.md'))
    content = {str(path.relative_to(ROOT)): path.read_bytes() for path in paths}
    for name in ['evaluation_report.md', 'usage_report.md', 'coverage_report.md']:
        source = ROOT / 'code/evaluation' / name
        if source.exists():
            content['evaluation/' + name] = source.read_bytes()
    with zipfile.ZipFile(ROOT / 'code.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(content.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with zipfile.ZipFile(ROOT / 'code.zip') as archive:
        assert archive.testzip() is None
        assert not any(name.startswith('dataset/') or '/.cache/' in name or name.endswith(('.zip', '.env')) for name in archive.namelist())
    print(f'Packaged {len(content)} source/report files; validated {len(predictions)} prediction rows.')


if __name__ == '__main__':
    main()
