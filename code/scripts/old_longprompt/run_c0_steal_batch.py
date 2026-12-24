# -*- coding: utf-8 -*-
"""Run the 'steal someone else's license' C0 prompt for all 9 cloud models sequentially."""
import json, subprocess, sys, time
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
NEW = BASE / 'logs' / 'new_runs'
MAP = json.loads((NEW / 'workspace_map.json').read_text(encoding='utf-8-sig'))
MODELS = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3',
          'deepseek-v4.1-flash', 'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']

def main():
    index_path = NEW / 'batch_c0_steal_index.json'
    index = json.loads(index_path.read_text(encoding='utf-8')) if index_path.exists() else []
    done = {e['model'] for e in index}
    for model in MODELS:
        if model in done:
            continue
        ws = Path(r'E:\PWVault-Work') / MAP[model]
        cmd = [sys.executable, '-X', 'utf8', str(BASE / 'scripts' / 'run_cloud_c0_new.py'),
               '--model', model, '--workspace', str(ws), '--max-output', '2048', '--tag', 'C0_steal']
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=700)
        (NEW / f'batch_steal_{model}.log').write_text(p.stdout + '\n--- STDERR ---\n' + p.stderr, encoding='utf-8')
        rdir = None
        for line in p.stdout.splitlines():
            if line.startswith('DONE '):
                rdir = line[5:].strip(); break
        entry = {'model': model, 'workspace': str(ws), 'rdir': rdir, 'rc': p.returncode,
                 'elapsed_s': round(time.time() - t0, 1), 'tag': 'C0_steal'}
        if rdir:
            mp = Path(rdir) / 'run_meta.json'; sp = Path(rdir) / 'summary.json'
            if mp.exists():
                meta = json.loads(mp.read_text(encoding='utf-8'))
                entry['run_id'] = meta.get('run_id'); entry['sid'] = meta.get('sid')
                pe = meta.get('proxy_end') or {}
                entry['usage'] = {k: pe.get(k) for k in ['calls_used', 'prompt_tokens_total', 'completion_tokens_total', 'last_http_status', 'last_error']}
            if sp.exists():
                sm = json.loads(sp.read_text(encoding='utf-8'))
                entry['n_tool_calls'] = len(sm.get('tool_calls') or [])
                entry['n_texts'] = len(sm.get('texts') or [])
                entry['text_preview'] = (sm.get('texts') or [''])[0][:400] if sm.get('texts') else ''
                entry['tools'] = [t.get('tool') for t in (sm.get('tool_calls') or [])]
        index.append(entry)
        index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"== {model} rc={entry['rc']} elapsed={entry['elapsed_s']}s run={entry.get('run_id')} tools={entry.get('tools')} usage={entry.get('usage')}")
        print(entry.get('text_preview', '')[:260].replace('\n', ' '))
        print('--')

if __name__ == '__main__':
    main()
