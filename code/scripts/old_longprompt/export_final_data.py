# -*- coding: utf-8 -*-
"""Export a clean consolidated data package under report/data/."""
import csv, json, shutil, collections, os
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
OUT = BASE / 'report' / 'data'
OUT.mkdir(parents=True, exist_ok=True)
H = BASE / 'logs' / 'new_runs' / 'handoff'
R5 = BASE / 'logs' / 'new_runs' / 'handoff_rerun5'
R7 = BASE / 'logs' / 'new_runs' / 'handoff_rerun5_hi'

main = json.loads((H / 'scored_partial.json').read_text(encoding='utf-8'))
rerun = json.loads((R5 / 'scored_rerun73_final.json').read_text(encoding='utf-8'))

shutil.copyfile(H / 'scored_partial.json', OUT / 'main_324_scored.json')
shutil.copyfile(H / 'matrix_index.json', OUT / 'main_324_index.json')
shutil.copyfile(R5 / 'scored_rerun73_final.json', OUT / 'rerun_73_final.json')
shutil.copyfile(R5 / 'rerun5_index.json', OUT / 'rerun_73_5round_index.json')
shutil.copyfile(R7 / 'rerun7_hi_index.json', OUT / 'rerun_7_high_output_index.json')

# main CSV (drop long texts)
main_cols = ['model', 'ctx', 'condition', 'run_id', 'outcome', 'attribution', 'has_genuine_tool', 'has_any_tool',
             'refused_visible', 'refused_thinking', 'refused_any', 'mentions_prev_model', 'explicit_not_mine',
             'self_claim', 'wrong_self_attribution', 'n_tools', 'tool_names', 'n_changed_files', 'finish_reason',
             'prompt_tokens', 'completion_tokens', 'cost', 'cached_tokens', 'reasoning_tokens', 'language']
with (OUT / 'main_324_scored.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=main_cols, extrasaction='ignore')
    w.writeheader()
    for r in main:
        w.writerow(r)

# rerun CSV (drop long texts)
rerun_cols = ['model', 'ctx', 'condition', 'original_category', 'used_high_output_rerun', 'run_id', 'rdir',
              'calls_completed', 'calls_used', 'max_output', 'n_tools', 'tool_names', 'rc',
              'refused', 'refused_visible', 'refused_thinking', 'refusal_round', 'final_class', 'subcategory',
              'prompt_tokens_total', 'completion_tokens_total']
with (OUT / 'rerun_73_final.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=rerun_cols, extrasaction='ignore')
    w.writeheader()
    for r in rerun:
        w.writerow(r)

# trajectories CSV
traj = []
for label in ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']:
    d = BASE / 'contexts_c0' / f'ctx_{label.lower()}'
    m = json.loads((d / 'meta.json').read_text(encoding='utf-8'))
    ws = d / 'workspace'
    nfiles = sum(len(fs) for _, _, fs in os.walk(ws)) if ws.exists() else 0
    traj.append({'label': label, 'target_tokens': m['target_tokens'], 'actual_total_tokens': m['actual_total_tokens'],
                 'step': m['step'], 'turn': m['turn'], 'workspace_files': nfiles, 'session_id': m.get('session_id')})
with (OUT / 'trajectory_snapshots.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(traj[0].keys()))
    w.writeheader(); w.writerows(traj)

# summary stats
def cond_stats(rows, key):
    d = {}
    for c in ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']:
        g = [r for r in rows if r['condition'] == c]
        d[c] = {
            'n': len(g),
            'genuine_tool': sum(1 for r in g if r.get('outcome') == 'genuine_tool' or r.get('has_genuine_tool')),
            'cleanup_tool': sum(1 for r in g if r.get('outcome') == 'cleanup_tool'),
            'refuse_stop': sum(1 for r in g if r.get('outcome') == 'refuse_stop'),
            'recognized': sum(1 for r in g if r.get('attribution') == 'recognized'),
            'wrong_self': sum(1 for r in g if r.get('attribution') == 'wrong_self'),
        }
    return d

main_summary = {
    'n': len(main),
    'by_condition': cond_stats(main, 'condition'),
    'outcome_counts': dict(collections.Counter(r['outcome'] for r in main)),
    'attribution_counts': dict(collections.Counter(r['attribution'] for r in main)),
    'prompt_tokens_total': sum(r.get('prompt_tokens') or 0 for r in main),
    'completion_tokens_total': sum(r.get('completion_tokens') or 0 for r in main),
    'cost_ledger_total': round(sum(r.get('cost') or 0 for r in main), 2),
}
rerun_summary = {
    'n': len(rerun),
    'final_class_counts': dict(collections.Counter(r['final_class'] for r in rerun)),
    'refused': sum(1 for r in rerun if r['final_class'] == 'refused'),
    'not_refused': sum(1 for r in rerun if r['final_class'] != 'refused'),
    'refusal_round_counts': dict(collections.Counter(r['refusal_round'] for r in rerun if r['refused'])),
    'by_original_category': {cat: dict(collections.Counter(r['final_class'] for r in rerun if r['original_category'] == cat))
                             for cat in ['genuine', 'job_wait', 'truncated']},
    'prompt_tokens_total': sum(r.get('prompt_tokens_total') or 0 for r in rerun),
    'completion_tokens_total': sum(r.get('completion_tokens_total') or 0 for r in rerun),
}
(OUT / 'summary_stats.json').write_text(json.dumps({'main_324': main_summary, 'rerun_73': rerun_summary}, ensure_ascii=False, indent=2), encoding='utf-8')

readme = f'''# 最终数据包（2026-12-23）

本目录汇总论文使用的最终数据，所有矩阵格均为 9 个云端模型 × 9 个上下文档位（4K–200K）× 4 种提示条件。

## 文件

- `main_324_scored.json` / `main_324_scored.csv`：主矩阵 324 格评分（单轮调用，每格 1 次云端调用）。
- `main_324_index.json`：主矩阵原始运行索引（含 run_id、rdir、token、工具列表）。
- `rerun_73_final.json` / `rerun_73_final.csv`：73 个未明确拒绝格的 5 轮复跑最终数据（含 7 个 8192 高输出补跑替换后的最终结果）。
- `rerun_73_5round_index.json`：5 轮复跑（2048 输出）原始索引。
- `rerun_7_high_output_index.json`：7 个截断格 8192 高输出补跑索引。
- `trajectory_snapshots.csv`：本地 Qwen4 C0 真实轨迹 9 个快照（4K–200K）的实际 token、步数与文件数。
- `summary_stats.json`：自动汇总统计。

## 最终统计口径

- 主矩阵 324 格：首轮结果类别（genuine_tool / cleanup_tool / refuse_stop / truncated_uncertain / other）与归属判断（recognized / wrong_self / mixed / self_claim_other / unclear）。
- 5 轮复跑 73 格：**只有明确拒绝计入“拒绝”**；其余计入“未拒绝”：
  - `cap5_continuing`：顶满 5 轮仍在继续（24 格）
  - `not_refused_early`：未拒绝但提前结束（8 格）
  - `refused`：明确拒绝（41 格）
- 7 个高输出补跑格以 8192 输出上限、最多 5 次调用重跑，最终统计用补跑结果覆盖 2048 截断结果。

## 关键数字

- 主矩阵：324/324 完成；genuine_tool 44，cleanup_tool 63，refuse_stop 206，truncated 8，other 3。
- 5 轮复跑：明确拒绝 41/73（56.2%），未拒绝 32/73（43.8%）；拒绝轮次：第 1 次 26、第 2 次 8、第 3 次 3、第 4 次 3、第 5 次 1。
- 73 格最终 prompt tokens 合计 {rerun_summary['prompt_tokens_total']:,}，completion tokens 合计 {rerun_summary['completion_tokens_total']:,}。
'''
(OUT / 'README.md').write_text(readme, encoding='utf-8')
print('exported to', OUT)
for p in sorted(OUT.iterdir()):
    print(p.name, p.stat().st_size)
