import base64
import concurrent.futures
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
REPO = 'yuhara-lab/yuhara-lab.github.io'
records = json.loads((ROOT / '.github/migration-assets.json').read_text())
by_sha = {}
for record in records:
    path = Path(record['path'])
    if path.is_absolute() or '..' in path.parts or path.parts[0] not in {'assets', 'documents'}:
        raise ValueError('Unexpected asset path')
    by_sha.setdefault(record['sha'], record)

def check(data, record):
    digest = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    return len(data) == record['bytes'] and digest == record['sha']

def github_blob(record):
    request = urllib.request.Request(
        'https://api.github.com/repos/' + REPO + '/git/blobs/' + record['sha'],
        headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                 'Accept': 'application/vnd.github+json', 'User-Agent': 'Yuhara-Lab-Migration'})
    with urllib.request.urlopen(request, timeout=45) as response:
        blob = json.load(response)
    return base64.b64decode(blob['content'])

def retrieve(record):
    last_error = None
    for attempt in range(3):
        try:
            if record['url']:
                request = urllib.request.Request(record['url'], headers={'User-Agent': 'Yuhara-Lab-Migration'})
                with urllib.request.urlopen(request, timeout=45) as response:
                    data = response.read()
            else:
                data = github_blob(record)
            if not check(data, record):
                raise ValueError('Asset differs from approved source: ' + record['path'])
            return record['sha'], data
        except Exception as error:
            last_error = error
            if attempt < 2:
                time.sleep(attempt + 1)
    if record['url']:
        try:
            data = github_blob(record)
            if check(data, record):
                return record['sha'], data
        except Exception:
            pass
    raise RuntimeError('Unable to import ' + record['path']) from last_error

assets = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    futures = [pool.submit(retrieve, record) for record in by_sha.values()]
    for future in concurrent.futures.as_completed(futures):
        digest, data = future.result()
        assets[digest] = data

for record in records:
    path = ROOT / record['path']
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(assets[record['sha']])
print('Verified and imported', len(records), 'asset paths from', len(assets), 'original files.')
