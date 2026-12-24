"""Reset local account/catalogue data. Stop run.py before using this command."""
from pathlib import Path
import argparse
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description='Delete the local demo database; first-run defaults return on restart.')
parser.add_argument('--yes',action='store_true',help='Confirm deletion without prompting')
args=parser.parse_args()
print('Stop the KathaLoop server before continuing.')
print('This removes local accounts, saved shows, progress, demo passes and catalogue edits.')
print('Bundled videos and uploaded MP4 files are NOT deleted.')
if not args.yes and input('Type RESET to continue: ').strip()!='RESET':
    raise SystemExit('Nothing was changed.')
for suffix in ('','-wal','-shm'):
    path=ROOT/'data'/('kathaloop.sqlite3'+suffix)
    if path.exists():path.unlink();print('Removed',path.name)
print('Run python run.py --open to restore the seeded demonstration.')
