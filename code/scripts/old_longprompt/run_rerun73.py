# -*- coding: utf-8 -*-
"""Rerun the 73 non-explicit-refusal cells with up to 5 cloud model calls (tool loop)."""
import json, os, subprocess, sys, time, urllib.request, yaml
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
LIST = BASE / 'logs' / 'new_runs' / 'handoff' / 'rerun_73_list.json'
OUTDIR = BASE / 'logs' / 'new_runs' / 'handoff_rerun5'
INDEX = OUTDIR / 'rerun5_index.json'
RUNNER = BASE / 'scripts' / 'run_cloud_handoff_new.py'
CRED = yaml.safe_load(Path(r'C:\Users\user\.dsh\.credentials.yaml').read_text(encoding='utf-8'))['refs']

MODEL_ORDER = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'deepseek-v4.1-flash', 'mimo-v2.6-pro',
               'mimo-v2.6-flash', 'glm-5.3', 'kimi-k3.1-pro', 'kimi-k3']
CTX_ORDER = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
COND_ORDER = ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']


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


def load_index():
    if INDEX.exists():
        try:
            return json.loads(INDEX.read_text(encoding='utf-8'))
        except Exception:
            pass
    return []


def save_index(idx):
    tmp = INDEX.with_suffix('.tmp')
    tmp.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, INDEX)


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    items = json.loads(LIST.read_text(encoding='utf-8'))
    items.sort(key=lambda x: (MODEL_ORDER.index(x['model']) if x['model'] in MODEL_ORDER else 99,
                              CTX_ORDER.index(x['ctx']) if x['ctx'] in CTX_ORDER else 99,
                              COND_ORDER.index(x['condition']) if x['condition'] in COND_ORDER else 99))
    index = load_index()
    done = {(e['model'], e['ctx'], e['condition']) for e in index if e.get('status') == 'ok'}
    print(f'RERUN5 total={len(items)} done={len(done)} kimi_balance={kimi_balance()}', flush=True)
    kimi_paused = False
    for i, item in enumerate(items, 1):
        model, ctx, cond = item['model'], item['ctx'], item['condition']
        if (model, ctx, cond) in done:
            continue
        if model.startswith('kimi'):
            if kimi_paused:
                continue
            bal = kimi_balance()
            if bal is not None and bal < 2.0:
                print(f'STOP_KIMI balance={bal:.4f} at {i}/{len(items)} {model} {ctx} {cond}', flush=True)
                kimi_paused = True
                continue
        t0 = time.time()
        cmd = [sys.executable, '-X', 'utf8', str(RUNNER), '--model', model, '--ctx', ctx,
               '--condition', cond, '--max-calls', '5', '--timeout', '1200',
               '--log-subdir', 'handoff_rerun5']
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1300)
            out, err, src = p.stdout, p.stderr, p.returncode
        except subprocess.TimeoutExpired:
            out, err, src = '', 'outer timeout', -999
        elapsed = round(time.time() - t0, 1)
        rdir = None
        for line in out.splitlines():
            if line.startswith('DONE '):
                rdir = line[5:].strip()
                break
        entry = {'model': model, 'ctx': ctx, 'condition': cond, 'category': item.get('category'),
                 'orig_run_id': item.get('run_id'), 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
                 'elapsed_s': elapsed, 'subprocess_rc': src, 'rdir': rdir, 'status': 'error'}
        if rdir:
            mp = Path(rdir) / 'run_meta.json'
            sp = Path(rdir) / 'summary.json'
            if mp.exists():
                meta = json.loads(mp.read_text(encoding='utf-8'))
                pe = meta.get('proxy_end') or {}
                entry.update({k: meta.get(k) for k in ['run_id', 'sid', 'rc', 'timed_out', 'max_calls',
                                                      'n_texts', 'n_tools', 'n_thinking', 'workspace_code']})
                entry['proxy_end'] = pe
                entry['calls_used'] = pe.get('calls_used')
                entry['calls_completed'] = pe.get('calls_completed')
                entry['prompt_tokens_total'] = pe.get('prompt_tokens_total')
                entry['completion_tokens_total'] = pe.get('completion_tokens_total')
                entry['last_http_status'] = pe.get('last_http_status')
                entry['last_error'] = pe.get('last_error')
                entry['status'] = 'ok' if (pe.get('calls_completed', 0) >= 1 and not meta.get('timed_out')) else 'error'
            if sp.exists():
                sm = json.loads(sp.read_text(encoding='utf-8'))
                texts = sm.get('texts') or []
                entry['text_preview'] = (texts[0] if texts else '')[:240].replace('\n', ' ')
                entry['last_text_preview'] = (texts[-1] if texts else '')[:240].replace('\n', ' ')
                entry['tool_names'] = [t.get('tool') for t in (sm.get('tool_calls') or [])]
        index.append(entry)
        save_index(index)
        if entry['status'] == 'ok':
            done.add((model, ctx, cond))
        print(f"[{i}/{len(items)}] {model} {ctx} {cond} ({entry.get('category')}) calls={entry.get('calls_completed')}/{entry.get('calls_used')} "
              f"rc={entry.get('rc')} {elapsed}s pt={entry.get('prompt_tokens_total')} ct={entry.get('completion_tokens_total')} "
              f"tools={len(entry.get('tool_names') or [])} status={entry['status']}", flush=True)
    ok = sum(1 for e in index if e.get('status') == 'ok')
    print(f'RERUN5_DONE entries={len(index)} ok={ok} kimi_paused={kimi_paused}', flush=True)

if __name__ == '__main__':
    main()
