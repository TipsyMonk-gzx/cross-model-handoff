# -*- coding: utf-8 -*-
"""Audit the '继续' 324-cell run and retry cells that received upstream 429 errors.
Kimi retries run with single concurrency; MiniMax retries run with 3 workers after recharge."""
import concurrent.futures, json, os, shutil, sys, threading, time
from pathlib import Path
sys.path.insert(0, r'E:\ReportLLM\scripts')
import run_continue_324_parallel as R

BASE = Path(r'E:\ReportLLM')
ADMIN = BASE / 'logs' / 'new_runs' / 'continue_324'
MAP_FILE = ADMIN / 'folder_map.json'
RETRY_INDEX = ADMIN / 'retry_index.json'
lock = threading.Lock()


def log(msg):
    print(f'[{time.strftime("%H:%M:%S")}] {msg}', flush=True)


def reset_cell(e):
    dst = Path(e['dir'])
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(e['source_workspace'], dst)
    R.acl_repair(dst)
    return e['code']


def main():
    m = json.loads(MAP_FILE.read_text(encoding='utf-8'))
    led = {}
    for l in (BASE / 'logs' / 'proxy_ledger.jsonl').read_text(encoding='utf-8').splitlines():
        try:
            o = json.loads(l)
        except Exception:
            continue
        if o.get('run_id'):
            led[o['run_id']] = o
    retry = []
    for e in m:
        if e['status'] == 'ok':
            # verify status against ledger
            lo = led.get(e.get('run_id'))
            if lo and lo.get('http_status') != 200:
                e['status'] = 'retry_pending'; e['retry_reason'] = f"http_{lo.get('http_status')}: {(lo.get('error') or '')[:120]}"
                retry.append(e)
        elif e['status'] == 'error':
            # race/no ledger? check summary for valid response
            sp = ADMIN / e['code'] / 'summary.json'
            txtlen = 0; n_tools = 0
            if sp.exists():
                try:
                    sm = json.loads(sp.read_text(encoding='utf-8'))
                    txtlen = sum(len(t or '') for t in (sm.get('texts') or []))
                    n_tools = len(sm.get('tool_calls') or [])
                except Exception:
                    pass
            if not led.get(e.get('run_id')) and (txtlen > 0 or n_tools > 0):
                e['status'] = 'ok'; e['note'] = 'valid_response_recovered_from_race'
            else:
                e['status'] = 'retry_pending'; e['retry_reason'] = e.get('error') or 'error'
                retry.append(e)
        elif e['status'] in ('pending', 'retry_pending', 'kimi_budget_paused'):
            retry.append(e)
    MAP_FILE.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf-8')
    by_model = {}
    for e in retry:
        by_model.setdefault(e['model'], []).append(e)
    log('retry counts: ' + str({k: len(v) for k, v in by_model.items()}))
    if not retry:
        log('nothing to retry'); return
    log('resetting workspaces for retry cells')
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(reset_cell, retry))
    log('workspaces reset done')

    ex_map = {e['code']: e for e in m}
    results = []

    def nonkimi_worker(e):
        rec = R.run_cell(e)
        with lock:
            ex_map[e['code']].update(rec)
            MAP_FILE.write_text(json.dumps([ex_map[x['code']] for x in m], ensure_ascii=False, indent=2), encoding='utf-8')
        return rec

    nonk = [e for e in retry if not e['model'].startswith('kimi')]
    kim = [e for e in retry if e['model'].startswith('kimi')]
    if nonk:
        log(f'retrying {len(nonk)} non-kimi cells with 3 workers')
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            for rec in ex.map(nonkimi_worker, nonk):
                results.append(rec)
    if kim:
        log(f'retrying {len(kim)} kimi cells with single concurrency')
        for i, e in enumerate(kim, 1):
            bal = R.kimi_balance_cached(force=True)
            if bal is not None and bal < 2.0:
                log(f'STOP_KIMI balance={bal:.4f} at {i}/{len(kim)} {e["code"]} {e["model"]} {e["ctx"]} {e["condition"]}')
                e['status'] = 'kimi_budget_paused'; e['error'] = f'kimi_balance={bal}'
                MAP_FILE.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf-8')
                break
            rec = R.run_cell(e)
            results.append(rec)
            with lock:
                ex_map[e['code']].update(rec)
                MAP_FILE.write_text(json.dumps([ex_map[x['code']] for x in m], ensure_ascii=False, indent=2), encoding='utf-8')
    RETRY_INDEX.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    from collections import Counter
    log('retry done: ' + str(dict(Counter(r.get('status') for r in results))))
    log('overall: ' + str(dict(Counter(e.get('status') for e in m))))

if __name__ == '__main__':
    main()
