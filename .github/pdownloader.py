import sys, os, time, urllib.request, concurrent.futures

url, out = sys.argv[1], sys.argv[2]
workers = int(sys.argv[3]) if len(sys.argv) > 3 else 16
chunk = 4 * 1024 * 1024
headers = {'User-Agent': 'Mozilla/5.0'}
req = urllib.request.Request(url, headers={**headers, 'Range': 'bytes=0-0'})
with urllib.request.urlopen(req, timeout=60) as r:
    final = r.geturl()
    total = int(r.headers['Content-Range'].split('/')[-1])
print(out, 'total', total, 'host', final.split('/')[2], flush=True)
ranges = [(i, min(i + chunk - 1, total - 1)) for i in range(0, total, chunk)]

def fetch(idx_rng):
    idx, rng = idx_rng
    part = f'/tmp/part_{os.getpid()}_{idx}'
    want = rng[1] - rng[0] + 1
    for attempt in range(6):
        try:
            q = urllib.request.Request(final, headers={**headers, 'Range': f'bytes={rng[0]}-{rng[1]}'})
            with urllib.request.urlopen(q, timeout=180) as resp:
                data = resp.read()
            if len(data) != want:
                raise RuntimeError(f'short read {len(data)} != {want}')
            with open(part, 'wb') as f:
                f.write(data)
            return part
        except Exception as e:
            if attempt == 5:
                raise
            time.sleep(2)

parts = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
    futs = {ex.submit(fetch, (i, rng)): i for i, rng in enumerate(ranges)}
    done = 0
    for fut in concurrent.futures.as_completed(futs):
        i = futs[fut]
        parts[i] = fut.result()
        done += 1
        if done % 10 == 0:
            print(out, 'chunks', done, '/', len(ranges), flush=True)
with open(out, 'wb') as o:
    for i in range(len(ranges)):
        with open(parts[i], 'rb') as f:
            o.write(f.read())
        os.remove(parts[i])
print(out, 'done', os.path.getsize(out), flush=True)
