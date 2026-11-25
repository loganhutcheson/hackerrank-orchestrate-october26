"""Local inference with content-addressed caches and auditable token accounting."""
from __future__ import annotations
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get('AUDIT_MODEL', 'muse-glimmer:30b-mlx')
CACHE = ROOT / '.cache' / 'model'
USED = {}
NEW = []


def json_call(prompt, task, images=None, cache_only=False):
    images = images or []
    digest = hashlib.sha256(json.dumps([MODEL, prompt, images], ensure_ascii=False).encode()).hexdigest()
    cache = CACHE / (digest + '.json')
    if cache.exists():
        saved = json.loads(cache.read_text())
        USED[digest] = saved['usage']
        return saved['value']
    if cache_only:
        raise RuntimeError(f'Uncached {task} inference is required')
    CACHE.mkdir(parents=True, exist_ok=True)
    message = {'role': 'user', 'content': prompt}
    if images:
        message['images'] = images
    body = {'model': MODEL, 'stream': False, 'think': 'low', 'messages': [message],
            'options': {'temperature': 0, 'num_ctx': 16384, 'num_predict': 4096}, 'keep_alive': '30m'}
    request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
        data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.load(response)
    usage = {'call_id': digest, 'task': task, 'provider': 'local Ollama', 'model': MODEL,
             'input_tokens': result.get('prompt_eval_count', 0), 'output_tokens': result.get('eval_count', 0),
             'seconds': round(time.monotonic() - started, 2), 'cost_usd': 0}
    NEW.append(usage)
    with (CACHE / 'calls.jsonl').open('a') as log:
        log.write(json.dumps(usage) + '\n')
    text = result['message']['content'].strip()
    if text.startswith('```'):
        text = text.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    value = json.loads(text)
    cache.write_text(json.dumps({'value': value, 'usage': usage}, ensure_ascii=False, indent=2))
    USED[digest] = usage
    return value
