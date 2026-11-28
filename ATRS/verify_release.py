from pathlib import Path
import json
import hashlib
import zipfile

root = Path(__file__).resolve().parent
manifest = json.loads((root / 'file_manifest.json').read_text())
expected = {row['path'] for row in manifest['files']}
actual = {str(path.relative_to(root)) for path in root.rglob('*') if path.is_file() and path.name != 'file_manifest.json'}
assert actual == expected, 'Release inventory changed'
for row in manifest['files']:
    path = root / row['path']
    assert path.stat().st_size == row['bytes'], row['path']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == row['sha256'], row['path']
    if path.suffix == '.zip':
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None, row['path']
print(f"PASS all {len(expected)} files match the release inventory and checksums")
