"""SQLite persistence and repeatable first-run initialization."""
from __future__ import annotations
import hashlib, hmac, json, secrets, sqlite3, time
from pathlib import Path
from contextlib import closing
from .content import SERIES, EPISODES

SCHEMA = '''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'viewer', created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
 token_hash TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
 csrf TEXT NOT NULL, expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS series(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, eyebrow TEXT NOT NULL DEFAULT '', genre TEXT NOT NULL,
 language TEXT NOT NULL, accent TEXT NOT NULL, poster TEXT NOT NULL, status TEXT NOT NULL,
 tagline TEXT NOT NULL, synopsis TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]',
 rating TEXT NOT NULL DEFAULT '13+', format TEXT NOT NULL, cast TEXT NOT NULL DEFAULT '[]',
 featured INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS episodes(
 id TEXT PRIMARY KEY, series_id TEXT NOT NULL REFERENCES series(id) ON DELETE CASCADE,
 number INTEGER NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 duration REAL NOT NULL DEFAULT 0, free INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL DEFAULT 'draft', media_file TEXT, caption_file TEXT,
 rights_confirmed INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL,
 UNIQUE(series_id,number)
);
CREATE TABLE IF NOT EXISTS watchlist(
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 series_id TEXT NOT NULL REFERENCES series(id) ON DELETE CASCADE,
 created_at REAL NOT NULL, PRIMARY KEY(user_id,series_id)
);
CREATE TABLE IF NOT EXISTS progress(
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 episode_id TEXT NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
 position REAL NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
 client_time INTEGER NOT NULL, updated_at REAL NOT NULL,
 PRIMARY KEY(user_id,episode_id)
);
CREATE TABLE IF NOT EXISTS entitlements(
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 series_id TEXT NOT NULL REFERENCES series(id) ON DELETE CASCADE,
 source TEXT NOT NULL DEFAULT 'demo', created_at REAL NOT NULL,
 PRIMARY KEY(user_id,series_id)
);
CREATE TABLE IF NOT EXISTS playback_events(
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
 episode_id TEXT REFERENCES episodes(id) ON DELETE SET NULL,
 event TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS projects(
 id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 title TEXT NOT NULL, mode TEXT NOT NULL, document TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log(
 id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id TEXT, action TEXT NOT NULL,
 target_id TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
CREATE INDEX IF NOT EXISTS idx_progress_user ON progress(user_id,updated_at);
CREATE INDEX IF NOT EXISTS idx_episodes_series ON episodes(series_id,number);
'''

def connect(path: Path):
    db = sqlite3.connect(path,timeout=20)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=20000')
    return db

def password_hash(password: str) -> str:
    salt=secrets.token_hex(16);iterations=310000
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),iterations).hex()
    return f'pbkdf2_sha256${iterations}${salt}${digest}'

def password_valid(password: str, encoded: str) -> bool:
    try:
        method, iterations, salt, expected=encoded.split('$')
        if method!='pbkdf2_sha256':return False
        actual=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(iterations)).hex()
        return hmac.compare_digest(actual,expected)
    except (ValueError,TypeError):return False

def initialize(path: Path, root: Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(path)) as db, db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(SCHEMA)
        if db.execute("SELECT 1 FROM metadata WHERE key='seed_version'").fetchone():return
        manifest_path=root/'media/manifest.json'
        lengths=json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
        now=time.time()
        for email,name,role,password in (
            ('viewer@kathaloop.local','Demo Viewer','viewer','Demo@12345'),
            ('studio@kathaloop.local','Studio Admin','admin','Studio@12345')):
            db.execute('INSERT INTO users VALUES(?,?,?,?,?,?)',
                       (secrets.token_hex(12),name,email,password_hash(password),role,now))
        for s in SERIES:
            fields=['id','title','eyebrow','genre','language','accent','poster','status','tagline','synopsis','tags','rating','format','cast','featured']
            vals=[json.dumps(s[x]) if x in ('tags','cast') else int(s[x]) if x=='featured' else s[x] for x in fields]
            db.execute(f'INSERT INTO series ({",".join(fields)},created_at) VALUES({",".join("?"for _ in range(16))})',vals+[now])
        for e in EPISODES:
            db.execute('INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                       (e['id'],e['series_id'],e['number'],e['title'],e['description'],lengths.get(e['id'],0),int(e['free']),
                        'published',e['id']+'.mp4','captions/'+e['id']+'.vtt',1,now))
        db.execute('INSERT INTO metadata VALUES(?,?)',('seed_version','1'))

def audit(db,actor,action,target):
    db.execute('INSERT INTO audit_log(actor_id,action,target_id,created_at) VALUES(?,?,?,?)',
               (actor,action,target,time.time()))
