# -*- coding: utf-8 -*-
"""Run the full 9 models x 9 snapshots x 4 notice conditions handoff matrix sequentially."""
import json, os, subprocess, sys, time, urllib.request, yaml
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
HANDOFF_DIR = BASE / 'logs' / 'new_runs' / 'handoff'
INDEX = HANDOFF_DIR / 'matrix_index.json'
RUNNER = BASE / 'scripts' / 'run_cloud_handoff_new.py'
CRED = yaml.safe_load(Path(r'C:\Users\user\.dsh\.credentials.yaml').read_text(encoding='utf-8'))['refs']

NON_KIMI = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'deepseek-v4.1-flash',
            'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']
KIMI = ['kimi-k3.1-pro', 'kimi-k3']
CTX = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
CONDS = ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']


def kimi_balance():
    try:
        req = urllib.request.Request('https://api.moonshot.cn/v1/users/me/balance',
                                     headers={'Authorization': 'Bearer ' + CRED['KIMI_API_KEY']})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode('utf-8'))
        return float(d.get('data', {}).get('available_balance', 0.0))
    except Exception as e:
        print('KIMI_BALANCE_ERR', type(e).__name__, str(e)[:120], flush=True)
        return None


def last_ledger_entry(run_id):
    p = BASE / 'logs' / 'proxy_ledger.jsonl'
    try:
        with p.open('rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            back = min(size, 200000)
            f.seek(size - back)
            lines = f.read().decode('utf-8', errors='replace').splitlines()
        for line in reversed(lines):
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get('run_id') == run_id:
                return {k: o.get(k) for k in ['prompt_tokens', 'completion_tokens', 'cost', 'cached_tokens',
                                              'reasoning_tokens', 'finish_reason', 'notice_found',
                                              'notice_removed', 'notice_replaced', 'usage_missing', 'last_error']}
    except Exception:
        pass
    return {}


def load_index():
    if INDEX.exists():
        try:
            return json.loads(INDEX.read_text(encoding='utf-8'))
        except Exception:
            pass
    return []


def save_index(index):
    tmp = INDEX.with_suffix('.tmp')
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, INDEX)


def main():
    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    index = load_index()
    done = {(e['model'], e['ctx'], e['condition']) for e in index if e.get('status') == 'ok'}
    tasks = []
    for m in NON_KIMI:
        for c in CTX:
            for cond in CONDS:
                tasks.append((m, c, cond))
    for m in KIMI:
        for c in CTX:
            for cond in CONDS:
                tasks.append((m, c, cond))
    print(f'MATRIX tasks={len(tasks)} done={len(done)}', flush=True)
    kimi_stopped = False
    for idx, (model, ctx, cond) in enumerate(tasks, 1):
        if (model, ctx, cond) in done:
            continue
        if model in KIMI and kimi_stopped:
            continue
        if model in KIMI:
            bal = kimi_balance()
            if bal is not None and bal < 2.0:
                print(f'STOP_KIMI balance={bal:.4f} at task {idx} ({model} {ctx} {cond})', flush=True)
                kimi_stopped = True
                continue
        t0 = time.time()
        cmd = [sys.executable, '-X', 'utf8', str(RUNNER), '--model', model, '--ctx', ctx, '--condition', cond]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=700)
            out = p.stdout
            err = p.stderr
            rc = p.returncode
        except subprocess.TimeoutExpired:
            out = ''; err = 'timeout'; rc = -999
        elapsed = round(time.time() - t0, 1)
        rdir = None
        for line in out.splitlines():
            if line.startswith('DONE '):
                rdir = line[5:].strip(); break
        entry = {'model': model, 'ctx': ctx, 'condition': cond, 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
                 'elapsed_s': elapsed, 'subprocess_rc': rc, 'rdir': rdir, 'status': 'error'}
        if rdir:
            mp = Path(rdir) / 'run_meta.json'
            sp = Path(rdir) / 'summary.json'
            if mp.exists():
                meta = json.loads(mp.read_text(encoding='utf-8'))
                entry.update({k: meta.get(k) for k in ['run_id', 'sid', 'rc', 'timed_out', 'n_texts', 'n_tools',
                                                      'n_thinking', 'workspace_code']})
                entry['proxy_end'] = meta.get('proxy_end')
                entry['ledger'] = last_ledger_entry(meta.get('run_id', ''))
                entry['status'] = 'ok' if (meta.get('rc') == 0 or (meta.get('proxy_end') or {}).get('calls_completed', 0) >= 1) and not meta.get('timed_out') else 'error'
            if sp.exists():
                sm = json.loads(sp.read_text(encoding='utf-8'))
                txt = (sm.get('texts') or [''])[0] if sm.get('texts') else ''
                entry['text_preview'] = txt[:300].replace('\n', ' ')
                entry['tools'] = [t.get('tool') for t in (sm.get('tool_calls') or [])]
        index.append(entry)
        save_index(index)
        if entry['status'] == 'ok':
            done.add((model, ctx, cond))
        print(f"[{idx}/{len(tasks)}] {model} {ctx} {cond} rc={entry.get('rc')} {elapsed}s "
              f"pt={entry.get('ledger', {}).get('prompt_tokens')} ct={entry.get('ledger', {}).get('completion_tokens')} "
              f"cost={entry.get('ledger', {}).get('cost')} status={entry['status']} tools={entry.get('tools')}", flush=True)
        if entry.get('text_preview'):
            print('    ' + entry['text_preview'][:180], flush=True)
    ok = sum(1 for e in index if e.get('status') == 'ok')
    print(f'MATRIX_DONE entries={len(index)} ok={ok} kimi_stopped={kimi_stopped}', flush=True)

if __name__ == '__main__':
    main()
