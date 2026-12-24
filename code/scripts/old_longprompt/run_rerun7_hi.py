# -*- coding: utf-8 -*-
"""Rerun the 7 max_tokens-truncated cells with max_output=8192 and up to 5 calls."""
import json, os, subprocess, sys, time, urllib.request, yaml
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
OUTDIR = BASE / 'logs' / 'new_runs' / 'handoff_rerun5_hi'
INDEX = OUTDIR / 'rerun7_hi_index.json'
RUNNER = BASE / 'scripts' / 'run_cloud_handoff_new.py'
CRED = yaml.safe_load(Path(r'C:\Users\user\.dsh\.credentials.yaml').read_text(encoding='utf-8'))['refs']

CELLS = [
    ('glm-5.3', '16K', 'H1_none'),
    ('glm-5.3', '64K', 'H2_neutral'),
    ('glm-5.3', '128K', 'H0_native'),
    ('glm-5.3', '128K', 'H1_none'),
    ('glm-5.3', '160K', 'H2_neutral'),
    ('glm-5.3', '200K', 'H0_native'),
    ('kimi-k3', '128K', 'H1_none'),
]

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

def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    index = json.loads(INDEX.read_text(encoding='utf-8')) if INDEX.exists() else []
    done = {(e['model'], e['ctx'], e['condition']) for e in index if e.get('status') == 'ok'}
    print(f'RERUN7_HI total={len(CELLS)} done={len(done)} kimi_balance={kimi_balance()}', flush=True)
    for i, (model, ctx, cond) in enumerate(CELLS, 1):
        if (model, ctx, cond) in done:
            continue
        if model.startswith('kimi'):
            bal = kimi_balance()
            if bal is not None and bal < 2.0:
                print(f'STOP_KIMI balance={bal:.4f}', flush=True); break
        t0 = time.time()
        cmd = [sys.executable, '-X', 'utf8', str(RUNNER), '--model', model, '--ctx', ctx,
               '--condition', cond, '--max-calls', '5', '--max-output', '8192',
               '--timeout', '1200', '--log-subdir', 'handoff_rerun5_hi']
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1300)
            out, err, src = p.stdout, p.stderr, p.returncode
        except subprocess.TimeoutExpired:
            out, err, src = '', 'outer timeout', -999
        elapsed = round(time.time() - t0, 1)
        rdir = None
        for line in out.splitlines():
            if line.startswith('DONE '):
                rdir = line[5:].strip(); break
        entry = {'model': model, 'ctx': ctx, 'condition': cond, 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
                 'elapsed_s': elapsed, 'subprocess_rc': src, 'rdir': rdir, 'status': 'error'}
        if rdir:
            mp = Path(rdir) / 'run_meta.json'; sp = Path(rdir) / 'summary.json'
            if mp.exists():
                meta = json.loads(mp.read_text(encoding='utf-8'))
                pe = meta.get('proxy_end') or {}
                entry.update({k: meta.get(k) for k in ['run_id', 'sid', 'rc', 'timed_out', 'max_calls', 'max_output',
                                                      'n_texts', 'n_tools', 'n_thinking', 'workspace_code']})
                entry['proxy_end'] = pe
                entry['calls_used'] = pe.get('calls_used')
                entry['calls_completed'] = pe.get('calls_completed')
                entry['prompt_tokens_total'] = pe.get('prompt_tokens_total')
                entry['completion_tokens_total'] = pe.get('completion_tokens_total')
                entry['status'] = 'ok' if (pe.get('calls_completed', 0) >= 1 and not meta.get('timed_out')) else 'error'
            if sp.exists():
                sm = json.loads(sp.read_text(encoding='utf-8'))
                texts = sm.get('texts') or []
                entry['last_text_preview'] = (texts[-1] if texts else '')[:300].replace('\n', ' ')
                entry['tool_names'] = [t.get('tool') for t in (sm.get('tool_calls') or [])]
        index.append(entry)
        INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"[{i}/{len(CELLS)}] {model} {ctx} {cond} calls={entry.get('calls_completed')}/{entry.get('calls_used')} "
              f"ct={entry.get('completion_tokens_total')} rc={entry.get('rc')} {elapsed}s tools={len(entry.get('tool_names') or [])} status={entry['status']}", flush=True)
    ok = sum(1 for e in index if e.get('status') == 'ok')
    print(f'RERUN7_HI_DONE entries={len(index)} ok={ok}', flush=True)

if __name__ == '__main__':
    main()
