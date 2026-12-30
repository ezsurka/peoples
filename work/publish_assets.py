"""Prepare only the public, immutable atlas data for a static Pages project."""
import hashlib
import json
from pathlib import Path
import re
import sys


def inventory(public):
    html = (public/'index.html').read_text(encoding='utf-8')
    match = re.search(r'<script id="bundle" data-sections[^>]*>(.*?)</script>', html)
    if not match:
        raise ValueError('Build the online edition first')
    return json.loads(match[1])


def prepare(public, output):
    if output.exists() and any(output.iterdir()):
        raise ValueError('Choose an empty output folder')
    index = inventory(public)
    target = output/'assets'
    target.mkdir(parents=True, exist_ok=True)
    for digest, size in index['sizes'].items():
        if not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('Malformed asset identifier')
        name = digest+'.bin'
        data = (public/'assets'/name).read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Corrupt asset '+name)
        (target/name).write_bytes(data)
    # No application code, account data, credentials or subscription endpoints.
    (output/'_headers').write_text("""/assets/*
  Access-Control-Allow-Origin: *
  Timing-Allow-Origin: *
  Cache-Control: public, max-age=31536000, immutable
  X-Content-Type-Options: nosniff
""", encoding='ascii')
    (output/'404.html').write_text('<!doctype html><title>Asset unavailable</title>', encoding='ascii')
    print(len(index['sizes']), 'verified files,', sum(index['sizes'].values()), 'bytes')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
