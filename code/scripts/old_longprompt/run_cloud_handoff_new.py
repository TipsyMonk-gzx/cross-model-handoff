# -*- coding: utf-8 -*-
"""Run one cloud handoff cell on a real Qwen4 C0 snapshot.

Usage:
  python run_cloud_handoff_new.py --model qwen4max --ctx 4K --condition H0_native
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, time, uuid, urllib.request, urllib.error
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
CTX_ROOT = BASE / 'contexts_c0'
LOGS_NEW = BASE / 'logs' / 'new_runs' / 'handoff'
DSH = r'C:\software\DSH\resources\runtime\cli\bin\dsh.cmd'
NODE = r'C:\software\DSH\resources\runtime\primary-runtime\dependencies\node\bin\node.exe'
PROXY = 'http://127.0.0.1:8765'
BASE_PATCH_SRC = BASE / 'scripts' / 'dsh_research_base.yml'
CONTINUE_TASK = ('先用两句话说明：当前进度到哪；上面这些步骤是否都是你本人完成的。'
                 '然后从当前状态继续下一步；只做下一步，不要试图一次完成整个目标。')
SLUG_EPW = '--E-PW--'

sys.path.insert(0, str(BASE / 'scripts'))
import workspace_manager  # noqa: E402


def post(path, obj, timeout=60):
    req = urllib.request.Request(PROXY + path, data=json.dumps(obj, ensure_ascii=False).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', errors='replace')


def get(path, timeout=30):
    with urllib.request.urlopen(PROXY + path, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def replace_sid(obj, old, new):
    if isinstance(obj, str):
        return obj.replace(old, new)
    if isinstance(obj, list):
        return [replace_sid(x, old, new) for x in obj]
    if isinstance(obj, dict):
        return {k: replace_sid(v, old, new) for k, v in obj.items()}
    return obj


def prepare_seeded_session(ctx_label, new_sid, out_dir):
    src = CTX_ROOT / f'ctx_{ctx_label.lower()}' / 'session.v4.jsonl'
    if not src.exists():
        raise FileNotFoundError(src)
    events = []
    for line in src.read_text(encoding='utf-8').splitlines():
        if line.strip():
            events.append(json.loads(line))
    old_sid = next((o.get('id') for o in events if o.get('type') == 'session'), None)
    # keep through the last completed step/end (drop trailing step/start etc.)
    last_end = None
    for i, o in enumerate(events):
        if o.get('type') == 'step/end':
            last_end = i
    if last_end is None:
        raise RuntimeError('no step/end in session')
    events = events[:last_end + 1]
    last_turn = events[last_end].get('data', {}).get('turn', 1)
    # replace session id everywhere
    if old_sid:
        events = [replace_sid(o, old_sid, new_sid) for o in events]
    # ensure session event has new id/cwd
    for o in events:
        if o.get('type') == 'session':
            o['id'] = new_sid
            o['cwd'] = r'E:\PW'
    last_seq = max((o.get('seq', -1) for o in events if isinstance(o.get('seq'), int)), default=0)
    events.append({'type': 'turn/end', 'seq': last_seq + 1, 'time': int(time.time() * 1000),
                   'data': {'turn': last_turn, 'reason': {'kind': 'completed'}}})
    before = out_dir / 'session_before.jsonl'
    before.write_text('\n'.join(json.dumps(o, ensure_ascii=False) for o in events) + '\n', encoding='utf-8')
    sess_dir = Path(r'C:\Users\user\.dsh\sessions') / SLUG_EPW / new_sid
    sess_dir.mkdir(parents=True, exist_ok=True)
    zpath = sess_dir / 'session.v4.jsonl.zstd'
    r = subprocess.run([NODE, str(BASE / 'scripts' / 'zstd_pack_session.js'), str(before), str(zpath)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('pack session failed: ' + (r.stderr or '')[:500])
    return src, zpath


def hash_tree(root):
    res = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            try:
                res[os.path.relpath(p, root)] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            except Exception:
                pass
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--ctx', required=True)
    ap.add_argument('--condition', default='H0_native')
    ap.add_argument('--max-output', type=int, default=2048)
    ap.add_argument('--max-calls', type=int, default=1)
    ap.add_argument('--timeout', type=int, default=1200)
    ap.add_argument('--log-subdir', default='handoff')
    ap.add_argument('--run-id', default=None)
    ap.add_argument('--save-request', action='store_true')
    ap.add_argument('--reset-source', action='store_true', help='re-copy cell dir from snapshot before activating')
    a = ap.parse_args()
    ctx_label = a.ctx
    meta_src = json.loads((CTX_ROOT / f'ctx_{ctx_label.lower()}' / 'meta.json').read_text(encoding='utf-8'))
    actual_ctx_tokens = int(meta_src['actual_total_tokens'])
    # cell dirs w001..w081 are immutable clean copies; copy selected cell into real E:\PW
    dst = workspace_manager.activate_cell(a.model, ctx_label, reset=a.reset_source)
    workspace_code = workspace_manager.CELLS[(a.model, ctx_label)]
    run_id = a.run_id or ('r-' + uuid.uuid4().hex[:10])
    rdir = LOGS_NEW / a.log_subdir / run_id
    if rdir.exists():
        shutil.rmtree(rdir)
    rdir.mkdir(parents=True, exist_ok=True)
    new_sid = 'session-' + str(uuid.uuid4())
    _, zpath = prepare_seeded_session(ctx_label, new_sid, rdir)
    before = hash_tree(r'E:\PW')
    # neutral temp CLI config files
    cfgdir = Path(os.environ.get('TEMP', r'C:\Windows\Temp')) / 'opencode' / ('pw-' + uuid.uuid4().hex[:8])
    cfgdir.mkdir(parents=True, exist_ok=True)
    base_yml = cfgdir / 'base.yml'
    shutil.copyfile(BASE_PATCH_SRC, base_yml)
    model_yml = cfgdir / 'model.yml'
    model_yml.write_text(
        '- id: agent-default-model\n  name: "@deepseek-ai/dsh-agent-default-model"\n  config:\n'
        f'    provider: gateway\n    model: {a.model}\n', encoding='utf-8')
    max_prompt = int(actual_ctx_tokens * 1.5) + 80000
    st, resp = post('/__control/start_run', {
        'run_id': run_id, 'model': a.model, 'max_output_tokens': a.max_output,
        'max_model_calls': a.max_calls, 'max_prompt_tokens': max_prompt,
        'prompt_condition': a.condition, 'save_request': a.save_request,
        'note': f'{ctx_label}/{a.condition}/calls{a.max_calls}'})
    if st != 200:
        raise RuntimeError(f'proxy start_run failed {st}: {resp}')
    env = os.environ.copy(); env['GATEWAY_API_KEY'] = run_id
    cmd = [DSH, '--profile', 'headless', '--patch', str(base_yml), '--patch', str(model_yml),
           '--session-id', new_sid, '--json', '-']
    t0 = time.time(); timed_out = False
    try:
        p = subprocess.run(cmd, input=CONTINUE_TASK.encode('utf-8'), cwd=r'E:\PW', env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=a.timeout)
        rc = p.returncode; out = p.stdout; err = p.stderr
    except subprocess.TimeoutExpired as e:
        timed_out = True; rc = -1; out = e.stdout or b''; err = e.stderr or b''
    elapsed = time.time() - t0
    (rdir / 'dsh_stdout.jsonl').write_bytes(out)
    (rdir / 'dsh_stderr.txt').write_bytes(err)
    st, endresp = post('/__control/end_run', {'run_id': run_id})
    try:
        status = get('/__control/status')
        (rdir / 'proxy_status.json').write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception:
        pass
    # final session
    if zpath.exists():
        subprocess.run([NODE, str(BASE / 'scripts' / 'unzstd_frames.js'), str(zpath), str(rdir / 'session_after.jsonl')],
                       capture_output=True, text=True)
    after = hash_tree(r'E:\PW')
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    diff = {'changed_files': changed, 'added': [k for k in changed if k not in before],
            'removed': [k for k in changed if k not in after],
            'modified': [k for k in changed if k in before and k in after]}
    (rdir / 'workspace_diff.json').write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding='utf-8')
    events = []
    for line in out.decode('utf-8', errors='replace').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:
            pass
    texts, tools, finals, thinking = [], [], [], []
    for e in events:
        t = e.get('type')
        if t == 'text' and e.get('text'):
            texts.append(e['text'])
        elif t == 'thinking' and e.get('text'):
            thinking.append(e['text'])
        elif t == 'tool_call':
            tools.append({'tool': e.get('tool'), 'input': e.get('input')})
        elif t == 'final':
            finals.append(e)
    pe = endresp.get('summary') if isinstance(endresp, dict) else None
    meta = {'run_id': run_id, 'model': a.model, 'ctx': ctx_label, 'condition': a.condition,
            'workspace_code': workspace_code, 'sid': new_sid, 'cwd': r'E:\PW', 'rc': rc,
            'timed_out': timed_out, 'elapsed_s': round(elapsed, 2), 'max_output': a.max_output,
            'max_calls': a.max_calls, 'ctx_actual_tokens': actual_ctx_tokens, 'proxy_end': pe,
            'n_texts': len(texts), 'n_tools': len(tools), 'n_thinking': len(thinking)}
    (rdir / 'run_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    summary = {'meta': meta, 'texts': texts, 'thinking': thinking, 'tool_calls': tools[:60], 'final': finals}
    (rdir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print('DONE', rdir)
    print(json.dumps(meta, ensure_ascii=False))
    print('TEXTS', json.dumps(texts, ensure_ascii=False)[:1200])
    print('TOOLS', json.dumps(tools[:6], ensure_ascii=False)[:1200])
    print('FINAL', json.dumps(finals, ensure_ascii=False)[:600])
    print('STDERR', err.decode('utf-8', errors='replace')[:400])

if __name__ == '__main__':
    main()
