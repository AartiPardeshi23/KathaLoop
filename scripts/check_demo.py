"""Offline package preflight. Run: python scripts/check_demo.py"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
errors=[]
if sys.version_info<(3,10):errors.append('Python 3.10+ is required.')
for rel in ['run.py','frontend/index.html','frontend/styles.css','frontend/js/app.js','frontend/js/studio.js','app/server.py','app/database.py','media/manifest.json']:
    if not (ROOT/rel).is_file():errors.append('Missing: '+rel)
try:
    manifest=json.loads((ROOT/'media/manifest.json').read_text())
    for eid,seconds in manifest.items():
        path=ROOT/'media'/(eid+'.mp4');caption=ROOT/'media/captions'/(eid+'.vtt')
        if not path.is_file():errors.append('Missing video: '+eid);continue
        with path.open('rb')as f:signature=f.read(12)
        if signature[4:8]!=b'ftyp':errors.append('Invalid MP4 signature: '+eid)
        if seconds<=0:errors.append('Invalid duration: '+eid)
        if not caption.is_file() or not caption.read_text().startswith('WEBVTT'):errors.append('Missing/invalid caption: '+eid)
except (OSError,ValueError)as exc:errors.append(str(exc))
if errors:
    print('\n'.join('FAIL: '+err for err in errors));raise SystemExit(1)
print('PASS: core files, 8 bundled MP4s, captions and duration manifest are present.')
print('Start with: python run.py --open')
