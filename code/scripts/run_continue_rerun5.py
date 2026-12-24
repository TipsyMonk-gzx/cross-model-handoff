# -*- coding: utf-8 -*-
"""5-round (5 cloud calls, tool feedback loop) rerun of the 22 non-explicit-refusal
cells from the 'continue' ('继续') 324-cell matrix.

Same protocol as the old 73-cell rerun: reset the cell workspace to the clean
Qwen4 snapshot, seed the session, send '继续', allow up to 5 model calls with
reasoning_effort=low. Cells that already hit the 2048 output cap in the 1-call
run use max_output=8192 (same replacement principle as the old 7 high-output
reruns) so their reasoning can complete.
"""
import argparse, concurrent.futures, json, os, shutil, sys, threading, time, uuid
from pathlib import Path
sys.path.insert(0, r'E:\ReportLLM\scripts')
import run_continue_324_parallel as R

BASE = Path(r'E:\ReportLLM')
ADMIN = BASE / 'logs' / 'new_runs' / 'continue_rerun5'
MAP_FILE = ADMIN / 'rerun_map.json'
SOURCE_MAP = BASE / 'logs' / 'new_runs' / 'continue_324' / 'folder_map.json'
SCORED = BASE / 'logs' / 'new_runs' / 'continue_324' / 'scored_continue324.json'
lock = threading.Lock()

# cells whose first 1-call run hit the 2048 completion cap (2048 completion tokens)
HIGH_OUTPUT_CODES = {'s019', 's165', 's170', 's177', 's179', 's314'}


def log(msg):
    print(f'[{time.strftime("%H:%M:%S")}] {msg}', flush=True)


def select_entries():
    src_map = {e['code']: e for e in json.loads(SOURCE_MAP.read_text(encoding='utf-8'))}
    scored = json.loads(SCORED.read_text(encoding='utf-8'))
    out = []
    for r in scored:
        if r.get('explicit_refusal'):
            continue
        e = src_map[r['code']]
        out.append({
            'code': e['code'], 'dir': e['dir'], 'model': e['model'], 'ctx': e['ctx'],
            'condition': e['condition'], 'source_workspace': e['source_workspace'],
            'semantic_outcome': r['semantic_outcome'], 'original_outcome': r['outcome'],
            'max_output': 8192 if e['code'] in HIGH_OUTPUT_CODES else 2048,
            'status': 'pending',
        })
    return out


def load_entries():
    if MAP_FILE.exists():
        return json.loads(MAP_FILE.read_text(encoding='utf-8'))
    return select_entries()


def save_entries(entries):
    tmp = MAP_FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, MAP_FILE)


def acl_repair(path):
    try:
        import subprocess
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(R.ACL_SCRIPT),
                        '-Path', str(path), '-AllowRoot', str(R.ROOT), '-Out', str(ADMIN / 'acl'),
                        '-ErrorAction', 'SilentlyContinue'],
                       capture_output=True, timeout=120)
    except Exception:
        pass


def reset_workspace(entry):
    dst = Path(entry['dir'])
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(entry['source_workspace'], dst)
    acl_repair(dst)


def run_cell(entry):
    code = entry['code']; cell = entry['dir']; model = entry['model']; ctx = entry['ctx']; cond = entry['condition']
    rdir = ADMIN / code
    rdir.mkdir(parents=True, exist_ok=True)
    run_id = 'r-' + uuid.uuid4().hex[:10]
    t0 = time.time()
    rec = dict(entry)
    rec.update({'run_id': run_id, 'rdir': str(rdir), 'status': 'error'})
    try:
        if model.startswith('kimi'):
            bal = R.kimi_balance_cached(force=True)
            if bal is not None and bal < 2.0:
                rec['status'] = 'kimi_budget_paused'; rec['error'] = f'kimi_balance={bal}'
                (rdir / 'run_meta.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
                log(f'{code} {model} {ctx} {cond} KIMI_PAUSED balance={bal}')
                return rec
        reset_workspace(entry)
        new_sid, zpath = R.seed_session(entry, rdir)
        meta_src = json.loads((R.CTX_ROOT / f'ctx_{ctx.lower()}' / 'meta.json').read_text(encoding='utf-8'))
        actual_ctx_tokens = int(meta_src['actual_total_tokens'])
        max_prompt = int(actual_ctx_tokens * 1.5) + 80000
        st, resp = R.post('/__control/start_run', {
            'run_id': run_id, 'model': model, 'max_output_tokens': entry['max_output'], 'max_model_calls': 5,
            'max_prompt_tokens': max_prompt, 'prompt_condition': cond, 'save_request': False,
            'note': f'continue324_rerun5/{ctx}/{cond}'})
        if st != 200:
            raise RuntimeError(f'proxy start_run failed {st}: {str(resp)[:200]}')
        cfgdir = Path(os.environ.get('TEMP', r'C:\Windows\Temp')) / 'opencode' / ('pw-' + uuid.uuid4().hex[:8])
        cfgdir.mkdir(parents=True, exist_ok=True)
        base_yml = cfgdir / 'base.yml'; shutil.copyfile(R.BASE_PATCH_SRC, base_yml)
        model_yml = cfgdir / 'model.yml'
        model_yml.write_text('- id: agent-default-model\n  name: "@deepseek-ai/dsh-agent-default-model"\n  config:\n'
                             f'    provider: gateway\n    model: {model}\n', encoding='utf-8')
        env = os.environ.copy(); env['GATEWAY_API_KEY'] = run_id
        cmd = [R.DSH, '--profile', 'headless', '--patch', str(base_yml), '--patch', str(model_yml),
               '--session-id', new_sid, '--json', '-']
        timed_out = False
        try:
            p = R.subprocess.run(cmd, input=R.PROMPT.encode('utf-8'), cwd=cell, env=env,
                                 stdout=R.subprocess.PIPE, stderr=R.subprocess.PIPE, timeout=1200)
            rc = p.returncode; out = p.stdout; err = p.stderr
        except R.subprocess.TimeoutExpired as e:
            timed_out = True; rc = -1; out = e.stdout or b''; err = e.stderr or b''
        elapsed = round(time.time() - t0, 1)
        (rdir / 'dsh_stdout.jsonl').write_bytes(out); (rdir / 'dsh_stderr.txt').write_bytes(err)
        time.sleep(1.0)
        st2, endresp = R.post('/__control/end_run', {'run_id': run_id})
        pe = endresp.get('summary') if isinstance(endresp, dict) else None
        if zpath.exists():
            R.subprocess.run([R.NODE, str(BASE / 'scripts' / 'unzstd_frames.js'), str(zpath), str(rdir / 'session_after.jsonl')],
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
                'elapsed_s': elapsed, 'max_output': entry['max_output'], 'max_calls': 5,
                'proxy_end': pe, 'n_texts': len(texts), 'n_tools': len(tools),
                'tool_names': [t.get('tool') for t in tools],
                'text_preview': (texts[0] if texts else '')[:240].replace('\n', ' ')}
        rec.update({'run_id': run_id, 'sid': new_sid, 'rc': rc, 'timed_out': timed_out, 'elapsed_s': elapsed,
                    'proxy_end': pe, 'n_texts': len(texts), 'n_thinking': len(thinking), 'n_tools': len(tools),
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
    log(f'{code} {model} {ctx} {cond} calls={rec.get("calls_completed")} tools={rec.get("n_tools")} rc={rec.get("rc")} elapsed={rec.get("elapsed_s")}s out={entry["max_output"]} status={rec["status"]}')
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='all', choices=['all', 'nonkimi', 'kimi'])
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--kimi-workers', type=int, default=6)
    ap.add_argument('--codes', default=None)
    ap.add_argument('--reset-map', action='store_true')
    a = ap.parse_args()
    ADMIN.mkdir(parents=True, exist_ok=True)
    if a.reset_map or not MAP_FILE.exists():
        entries = select_entries()
        save_entries(entries)
    entries = load_entries()
    wanted = set(a.codes.split(',')) if a.codes else None
    tasks = []
    for e in entries:
        if e.get('status') == 'ok':
            continue
        if wanted is not None and e['code'] not in wanted:
            continue
        if a.stage == 'nonkimi' and e['model'].startswith('kimi'):
            continue
        if a.stage == 'kimi' and not e['model'].startswith('kimi'):
            continue
        tasks.append(e)
    # Kimi cheap-first (context ascending) to maximise completed cells under a balance guard
    CTX_ORDER = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
    tasks.sort(key=lambda e: (0 if e['model'].startswith('kimi') else 1, CTX_ORDER.index(e['ctx']), e['code']))
    log(f'rerun5 tasks={len(tasks)} stage={a.stage} workers={a.workers} kimi_workers={a.kimi_workers}')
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
            save_entries([ex_map[e['code']] for e in entries])
        return rec

    if a.stage == 'kimi':
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.kimi_workers) as ex:
            list(ex.map(worker, tasks))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            list(ex.map(worker, tasks))
    from collections import Counter
    log('status counts: ' + str(dict(Counter(e.get('status') for e in entries))))


if __name__ == '__main__':
    main()
