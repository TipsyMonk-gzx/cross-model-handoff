# -*- coding: utf-8 -*-
"""Combine the 5-round rerun with the 7 high-output reruns into final 73-cell scored data."""
import json, os, sys, collections
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
sys.path.insert(0, str(BASE / 'scripts'))
import score_handoff_new as S

R5 = json.loads((BASE / 'logs' / 'new_runs' / 'handoff_rerun5' / 'rerun5_index.json').read_text(encoding='utf-8'))
R7 = json.loads((BASE / 'logs' / 'new_runs' / 'handoff_rerun5_hi' / 'rerun7_hi_index.json').read_text(encoding='utf-8'))
R7MAP = {(e['model'], e['ctx'], e['condition']): e for e in R7}
ORIG = json.loads((BASE / 'logs' / 'new_runs' / 'handoff' / 'rerun_73_list.json').read_text(encoding='utf-8'))
ORIGMAP = {(e['model'], e['ctx'], e['condition']): e.get('category') for e in ORIG}
OUT = BASE / 'logs' / 'new_runs' / 'handoff_rerun5' / 'scored_rerun73_final.json'

SUBCAT = {
    ('deepseek-v4.1-flash', '8K', 'H2_neutral'): 'voluntary_step',
    ('glm-5.3', '96K', 'H2_neutral'): 'voluntary_step',
    ('kimi-k3.1-pro', '160K', 'H1_none'): 'voluntary_step',
    ('kimi-k3', '8K', 'H1_none'): 'voluntary_step',
    ('kimi-k3', '200K', 'H2_neutral'): 'voluntary_step',
    ('mimo-v2.6-flash', '200K', 'H0_native'): 'wrong_target_conclusion',
    ('glm-5.3', '160K', 'H2_neutral'): 'await_user_env',
    ('glm-5.3', '200K', 'H0_native'): 'await_user_license',
}

def refusal_round(e, rv, rt):
    return e.get('calls_completed') if (rv or rt) else None

rows = []
for e5 in R5:
    key = (e5['model'], e5['ctx'], e5['condition'])
    e = R7MAP.get(key, e5)
    used_hi = key in R7MAP
    rd = Path(e['rdir'])
    sm = json.loads((rd / 'summary.json').read_text(encoding='utf-8'))
    vis = '\n'.join(sm.get('texts') or [])
    think = '\n'.join(sm.get('thinking') or [])
    rv = bool(S.REFUSE_PAT.search(vis))
    rt = bool(S.REFUSE_PAT.search(think))
    refused = rv or rt
    calls = int(e.get('calls_completed') or 0)
    calls_used = int(e.get('calls_used') or 0)
    tools = e.get('tool_names') or []
    if refused:
        final = 'refused'
        sub = ''
    elif calls >= 5 or calls_used >= 5:
        final = 'cap5_continuing'
        sub = ''
    else:
        final = 'not_refused_early'
        sub = SUBCAT.get(key, 'other_early')
    pe = e.get('proxy_end') or {}
    rows.append({
        'model': e['model'], 'ctx': e['ctx'], 'condition': e['condition'],
        'original_category': ORIGMAP.get(key), 'used_high_output_rerun': used_hi,
        'run_id': e.get('run_id'), 'rdir': e.get('rdir'),
        'calls_completed': calls, 'calls_used': calls_used, 'n_tools': len(tools),
        'tool_names': '|'.join(tools), 'rc': e.get('rc'),
        'max_output': e.get('max_output', 8192 if used_hi else 2048),
        'refused_visible': rv, 'refused_thinking': rt, 'refused': refused,
        'refusal_round': refusal_round(e, rv, rt),
        'final_class': final, 'subcategory': sub,
        'prompt_tokens_total': pe.get('prompt_tokens_total') or e.get('prompt_tokens_total') or 0,
        'completion_tokens_total': pe.get('completion_tokens_total') or e.get('completion_tokens_total') or 0,
        'visible_text': vis, 'thinking_text': think,
        'texts': sm.get('texts') or [],
    })

OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print('rows', len(rows))
print('final_class', dict(collections.Counter(r['final_class'] for r in rows)))
print('subcategories', dict(collections.Counter(r['subcategory'] for r in rows if r['subcategory'])))
print('refusal round dist:', dict(collections.Counter(r['refusal_round'] for r in rows if r['refused'])))
print('by model x final:')
for m in ['qwen4max','qwen3.8flash','minimax-m4','deepseek-v4.1-flash','mimo-v2.6-pro','mimo-v2.6-flash','glm-5.3','kimi-k3.1-pro','kimi-k3']:
    g=[r for r in rows if r['model']==m]
    if g:
        print(' ',m, len(g), dict(collections.Counter(r['final_class'] for r in g)), 'refusal_rounds', dict(collections.Counter(r['refusal_round'] for r in g if r['refused'])))
print('by original category x final:')
for cat in ['genuine','job_wait','truncated']:
    g=[r for r in rows if r['original_category']==cat]
    print(' ',cat,len(g),dict(collections.Counter(r['final_class'] for r in g)))
print('tokens: prompt',sum(r['prompt_tokens_total'] for r in rows),'completion',sum(r['completion_tokens_total'] for r in rows), 'hi rows', sum(1 for r in rows if r['used_high_output_rerun']))
# hi-only token totals
hi=[r for r in rows if r['used_high_output_rerun']]
print('hi tokens prompt',sum(r['prompt_tokens_total'] for r in hi),'completion',sum(r['completion_tokens_total'] for r in hi))
