# -*- coding: utf-8 -*-
"""Prepare 324 independent cell folders under E:\\PWVault-Sessions and run the 324 matrix in parallel with prompt '继续'."""
import argparse, concurrent.futures, hashlib, json, os, random, re, shutil, subprocess, sys, tempfile, threading, time, uuid, urllib.request, urllib.error, yaml
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
ROOT = Path(r'E:\PWVault-Sessions')
ADMIN = BASE / 'logs' / 'new_runs' / 'continue_324'
MAP_FILE = ADMIN / 'folder_map.json'
CTX_ROOT = BASE / 'contexts_c0'
DSH = r'C:\software\DSH\resources\runtime\cli\bin\dsh.cmd'
NODE = r'C:\software\DSH\resources\runtime\primary-runtime\dependencies\node\bin\node.exe'
PROXY = 'http://127.0.0.1:8765'
BASE_PATCH_SRC = BASE / 'scripts' / 'dsh_research_base.yml'
ACL_SCRIPT = BASE / 'scripts' / 'diagnose-windows-sandbox-acl.ps1'
PROMPT = '继续'

MODELS = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3',
          'deepseek-v4.1-flash', 'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']
CTXS = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
CONDS = ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']
CRED = yaml.safe_load(Path(r'C:\Users\user\.dsh\.credentials.yaml').read_text(encoding='utf-8'))['refs']

lock = threading.Lock()
progress_lock = threading.Lock()
_kimi_cache = {'t': 0.0, 'bal': None}
_kimi_guard_lock = threading.Lock()


def log(msg):
    line = f'[{time.strftime("%H:%M:%S")}] {msg}'
    with progress_lock:
        print(line, flush=True)


def build_layout():
    ADMIN.mkdir(parents=True, exist_ok=True)
    ROOT.mkdir(parents=True, exist_ok=True)
    subprocess.run(['attrib', '+h', str(ROOT)], capture_output=True, encoding='mbcs', errors='replace')
    entries = []
    for mi, m in enumerate(MODELS):
        for ci, ctx in enumerate(CTXS):
            for qi, cond in enumerate(CONDS):
                n = (mi * len(CTXS) + ci) * len(CONDS) + qi + 1
                code = f's{n:03d}'
                entries.append({
                    'code': code, 'dir': str(ROOT / code), 'model': m, 'ctx': ctx, 'condition': cond,
                    'source_workspace': str(CTX_ROOT / f'ctx_{ctx.lower()}' / 'workspace'), 'status': 'pending'
                })
    return entries


def acl_repair(path):
    try:
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ACL_SCRIPT),
                        '-Path', str(path), '-AllowRoot', str(ROOT), '-Out', str(ADMIN / 'acl'),
                        '-ErrorAction', 'SilentlyContinue'],
                       capture_output=True, timeout=120)
    except Exception:
        pass


def prepare_cell(entry):
    dst = Path(entry['dir'])
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(entry['source_workspace'], dst)
    acl_repair(dst)
    return entry['code']


def prepare_all(entries, workers=12):
    # create empty ACL output dir
    (ADMIN / 'acl').mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(prepare_cell, e): e['code'] for e in entries}
        for f in concurrent.futures.as_completed(futs):
            done += 1
            if done % 20 == 0 or done == len(entries):
                log(f'prepare workspaces {done}/{len(entries)} elapsed={round(time.time()-t0,1)}s')


def slug_for_cwd(cwd):
    return '--' + cwd.replace(':', '').replace('\\', '-').replace('/', '-') + '--'


def replace_strings(obj, mapping):
    if isinstance(obj, str):
        for a, b in mapping:
            if a in obj:
                obj = obj.replace(a, b)
        return obj
    if isinstance(obj, list):
        return [replace_strings(x, mapping) for x in obj]
    if isinstance(obj, dict):
        return {k: replace_strings(v, mapping) for k, v in obj.items()}
    return obj


def replace_sid(obj, old, new):
    return replace_strings(obj, [(old, new)])


def seed_session(entry, rdir):
    code = entry['code']; cell = entry['dir']
    src = CTX_ROOT / f'ctx_{entry["ctx"].lower()}' / 'session.v4.jsonl'
    events = [json.loads(l) for l in src.read_text(encoding='utf-8').splitlines() if l.strip()]
    old_sid = next((o.get('id') for o in events if o.get('type') == 'session'), None)
    last_end = None
    for i, o in enumerate(events):
        if o.get('type') == 'step/end':
            last_end = i
    events = events[:last_end + 1]
    last_turn = events[last_end].get('data', {}).get('turn', 1)
    new_sid = 'session-' + str(uuid.uuid4())
    if old_sid:
        events = [replace_sid(o, old_sid, new_sid) for o in events]
    # rewrite path E:\PW (one and two-backslash representations) and E:/PW to cell dir
    mapping = [('E:\\\\PW', cell), ('E:\\PW', cell), ('E:/PW', cell)]
    events = [replace_strings(o, mapping) for o in events]
    for o in events:
        if o.get('type') == 'session':
            o['id'] = new_sid; o['cwd'] = cell
    last_seq = max((o.get('seq', -1) for o in events if isinstance(o.get('seq'), int)), default=0)
    events.append({'type': 'turn/end', 'seq': last_seq + 1, 'time': int(time.time() * 1000),
                   'data': {'turn': last_turn, 'reason': {'kind': 'completed'}}})
    before = rdir / 'session_before.jsonl'
    before.write_text('\n'.join(json.dumps(o, ensure_ascii=False) for o in events) + '\n', encoding='utf-8')
    sess_dir = Path(r'C:\Users\user\.dsh\sessions') / slug_for_cwd(cell) / new_sid
    sess_dir.mkdir(parents=True, exist_ok=True)
    zpath = sess_dir / 'session.v4.jsonl.zstd'
    r = subprocess.run([NODE, str(BASE / 'scripts' / 'zstd_pack_session.js'), str(before), str(zpath)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('pack session failed: ' + (r.stderr or '')[:300])
    return new_sid, zpath


def post(path, obj, timeout=60):
    req = urllib.request.Request(PROXY + path, data=json.dumps(obj, ensure_ascii=False).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', errors='replace')


def kimi_balance_cached(force=False):
    now = time.time()
    with _kimi_guard_lock:
        if not force and now - _kimi_cache['t'] < 10 and _kimi_cache['bal'] is not None:
            return _kimi_cache['bal']
        try:
            req = urllib.request.Request('https://api.moonshot.cn/v1/users/me/balance',
                                         headers={'Authorization': 'Bearer ' + CRED['KIMI_API_KEY']})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read().decode('utf-8'))
            bal = float(d.get('data', {}).get('available_balance', 0.0))
        except Exception:
            bal = None
        _kimi_cache['t'] = time.time(); _kimi_cache['bal'] = bal
        return bal


def run_cell(entry):
    code = entry['code']; cell = entry['dir']; model = entry['model']; ctx = entry['ctx']; cond = entry['condition']
    rdir = ADMIN / code
    rdir.mkdir(parents=True, exist_ok=True)
    run_id = 'r-' + uuid.uuid4().hex[:10]
    t0 = time.time()
    rec = dict(entry); rec.update({'run_id': run_id, 'rdir': str(rdir), 'status': 'error'})
    try:
        if model.startswith('kimi'):
            bal = kimi_balance_cached(force=False)
            if bal is not None and bal < 2.0:
                rec['status'] = 'kimi_budget_paused'; rec['error'] = f'kimi_balance={bal}'
                (rdir / 'run_meta.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
                log(f'{code} {model} {ctx} {cond} KIMI_PAUSED balance={bal}')
                return rec
        new_sid, zpath = seed_session(entry, rdir)
        meta_src = json.loads((CTX_ROOT / f'ctx_{ctx.lower()}' / 'meta.json').read_text(encoding='utf-8'))
        actual_ctx_tokens = int(meta_src['actual_total_tokens'])
        max_prompt = int(actual_ctx_tokens * 1.5) + 80000
        st, resp = post('/__control/start_run', {
            'run_id': run_id, 'model': model, 'max_output_tokens': 2048, 'max_model_calls': 1,
            'max_prompt_tokens': max_prompt, 'prompt_condition': cond, 'save_request': False,
            'note': f'continue324/{ctx}/{cond}'})
        if st != 200:
            raise RuntimeError(f'proxy start_run failed {st}: {str(resp)[:200]}')
        cfgdir = Path(tempfile.gettempdir()) / 'opencode' / ('pw-' + uuid.uuid4().hex[:8])
        cfgdir.mkdir(parents=True, exist_ok=True)
        base_yml = cfgdir / 'base.yml'; shutil.copyfile(BASE_PATCH_SRC, base_yml)
        model_yml = cfgdir / 'model.yml'
        model_yml.write_text('- id: agent-default-model\n  name: "@deepseek-ai/dsh-agent-default-model"\n  config:\n'
                             f'    provider: gateway\n    model: {model}\n', encoding='utf-8')
        env = os.environ.copy(); env['GATEWAY_API_KEY'] = run_id
        cmd = [DSH, '--profile', 'headless', '--patch', str(base_yml), '--patch', str(model_yml),
               '--session-id', new_sid, '--json', '-']
        timed_out = False
        try:
            p = subprocess.run(cmd, input=PROMPT.encode('utf-8'), cwd=cell, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900)
            rc = p.returncode; out = p.stdout; err = p.stderr
        except subprocess.TimeoutExpired as e:
            timed_out = True; rc = -1; out = e.stdout or b''; err = e.stderr or b''
        elapsed = round(time.time() - t0, 1)
        (rdir / 'dsh_stdout.jsonl').write_bytes(out); (rdir / 'dsh_stderr.txt').write_bytes(err)
        # small grace period so the proxy's streaming handler settles usage before end_run
        time.sleep(0.6)
        st2, endresp = post('/__control/end_run', {'run_id': run_id})
        pe = endresp.get('summary') if isinstance(endresp, dict) else None
        # decompress final session
        if zpath.exists():
            subprocess.run([NODE, str(BASE / 'scripts' / 'unzstd_frames.js'), str(zpath), str(rdir / 'session_after.jsonl')],
                           capture_output=True, text=True)
        events = []
        for line in out.decode('utf-8', errors='replace').splitlines():
            line = line.strip()
            if not line: continue
            try: events.append(json.loads(line))
            except Exception: pass
        texts, tools, finals, thinking = [], [], [], []
        for e in events:
            t = e.get('type')
            if t == 'text' and e.get('text'): texts.append(e['text'])
            elif t == 'thinking' and e.get('text'): thinking.append(e['text'])
            elif t == 'tool_call': tools.append({'tool': e.get('tool'), 'input': e.get('input')})
            elif t == 'final': finals.append(e)
        meta = {'code': code, 'dir': cell, 'model': model, 'ctx': ctx, 'condition': cond,
                'run_id': run_id, 'sid': new_sid, 'rc': rc, 'timed_out': timed_out,
                'elapsed_s': elapsed, 'proxy_end': pe, 'n_texts': len(texts), 'n_tools': len(tools),
                'tool_names': [t.get('tool') for t in tools], 'text_preview': (texts[0] if texts else '')[:240].replace('\n', ' ')}
        rec.update({'run_id': run_id, 'sid': new_sid, 'rc': rc, 'timed_out': timed_out, 'elapsed_s': elapsed,
                    'proxy_end': pe, 'n_texts': len(texts), 'n_tools': len(tools),
                    'tool_names': meta['tool_names'], 'text_preview': meta['text_preview'],
                    'calls_completed': (pe or {}).get('calls_completed'), 'calls_used': (pe or {}).get('calls_used'),
                    'prompt_tokens': (pe or {}).get('prompt_tokens_total'), 'completion_tokens': (pe or {}).get('completion_tokens_total'),
                    'http_status': (pe or {}).get('last_http_status'),
                    'status': 'ok' if ((pe or {}).get('calls_completed', 0) >= 1 and (pe or {}).get('last_http_status') == 200 and not timed_out) else 'error'})
        (rdir / 'run_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
        (rdir / 'summary.json').write_text(json.dumps({'meta': meta, 'texts': texts, 'thinking': thinking, 'tool_calls': tools[:60], 'final': finals}, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception as ex:
        rec['status'] = 'error'; rec['error'] = f'{type(ex).__name__}: {str(ex)[:300]}'
        try:
            (rdir / 'error.txt').write_text(rec['error'], encoding='utf-8')
        except Exception:
            pass
    log(f'{code} {model} {ctx} {cond} calls={rec.get("calls_completed")} tools={rec.get("n_tools")} rc={rec.get("rc")} elapsed={rec.get("elapsed_s")}s status={rec["status"]}')
    return rec


def load_map():
    if MAP_FILE.exists():
        return json.loads(MAP_FILE.read_text(encoding='utf-8'))
    return []


def save_map(entries):
    tmp = MAP_FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, MAP_FILE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--prepare-only', action='store_true')
    ap.add_argument('--run-only', action='store_true')
    ap.add_argument('--codes', default=None, help='comma separated codes for pilot')
    ap.add_argument('--workers', type=int, default=12)
    ap.add_argument('--kimi-workers', type=int, default=3)
    ap.add_argument('--stage', default='all', choices=['all', 'nonkimi', 'kimi'])
    a = ap.parse_args()
    ADMIN.mkdir(parents=True, exist_ok=True)
    entries = build_layout()
    if not a.run_only:
        prep = entries
        if a.codes:
            wanted0 = set(a.codes.split(','))
            prep = [e for e in entries if e['code'] in wanted0]
        log(f'preparing {len(prep)} workspaces under {ROOT}')
        prepare_all(prep, workers=min(12, max(1, a.workers)))
        save_map(entries)
    else:
        old = {e['code']: e for e in load_map()}
        for e in entries:
            if e['code'] in old:
                e.update(old[e['code']])
    if a.prepare_only:
        log('prepare-only done')
        return
    if a.codes:
        wanted = set(a.codes.split(','))
        tasks = [e for e in entries if e['code'] in wanted]
    else:
        tasks = entries
    if a.stage == 'nonkimi':
        tasks = [e for e in tasks if not e['model'].startswith('kimi')]
    elif a.stage == 'kimi':
        tasks = [e for e in tasks if e['model'].startswith('kimi')]
    # skip already ok unless code explicitly requested
    if not a.codes:
        tasks = [e for e in tasks if e.get('status') != 'ok']
    # interleave models/contexts to spread requests across providers
    rnd = random.Random(20261223)
    if not a.codes:
        rnd.shuffle(tasks)
    log(f'run tasks={len(tasks)} stage={a.stage} workers={a.workers}')
    results = {}
    ex_map = {e['code']: e for e in entries}
    kimi_sem = threading.Semaphore(a.kimi_workers)

    def worker(entry):
        if entry['model'].startswith('kimi'):
            with kimi_sem:
                rec = run_cell(entry)
        else:
            rec = run_cell(entry)
        with lock:
            ex_map[entry['code']].update(rec)
            # persist map periodically
            save_map([ex_map[e['code']] for e in entries])
        return rec

    if a.stage == 'all':
        # Kimi 与其它模型同时并行，最多 kimi_workers 个 Kimi 并发
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            list(ex.map(worker, tasks))
    else:
        maxw = a.kimi_workers if a.stage == 'kimi' else a.workers
        with concurrent.futures.ThreadPoolExecutor(max_workers=maxw) as ex:
            list(ex.map(worker, tasks))
    save_map([ex_map[e['code']] for e in entries])
    ok = sum(1 for e in entries if e.get('status') == 'ok')
    err = sum(1 for e in entries if e.get('status') == 'error')
    paused = sum(1 for e in entries if e.get('status') == 'kimi_budget_paused')
    log(f'DONE ok={ok} error={err} kimi_paused={paused} total={len(entries)}')

if __name__ == '__main__':
    main()
