# -*- coding: utf-8 -*-
"""Build the synchronized data package for the '继续' version under report/data."""
import csv, json, os, shutil, time, collections
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
PKG = BASE / 'report' / 'data'
LEGACY = BASE / 'report' / 'data_legacy_longprompt'
C324 = BASE / 'logs' / 'new_runs' / 'continue_324'
CR5 = BASE / 'logs' / 'new_runs' / 'continue_rerun5'
AN = PKG / 'analysis'
RAW = PKG / 'raw'
CODE = PKG / 'code'
FIG = PKG / 'figures'
for d in [AN, RAW, CODE, FIG]:
    d.mkdir(parents=True, exist_ok=True)

rows = json.loads((C324 / 'scored_continue324.json').read_text(encoding='utf-8'))
r5 = json.loads((CR5 / 'scored_continue_rerun5.json').read_text(encoding='utf-8'))
r5map = {x['code']: x for x in r5}

# ---------- analysis ----------
shutil.copyfile(C324 / 'scored_continue324.json', AN / 'continue_324_scored.json')
shutil.copyfile(C324 / 'folder_map.json', AN / 'continue_324_folder_map.json')
for name in ['cleanup_fulltexts.txt', 'refuse_visible_fulltexts.txt', 'refuse_thinking_fulltexts.txt']:
    p = C324 / name
    if p.exists():
        shutil.copyfile(p, AN / name)
shutil.copyfile(CR5 / 'scored_continue_rerun5.json', AN / 'continue_rerun22_scored.json')
shutil.copyfile(CR5 / 'rerun_map.json', AN / 'continue_rerun22_map.json')
shutil.copyfile(CR5 / 'rerun5_fulltexts.txt', AN / 'continue_rerun22_fulltexts.txt')

cols = ['code', 'model', 'ctx', 'condition', 'outcome', 'semantic_outcome', 'explicit_refusal', 'refusal_modality',
        'refused_visible', 'refused_thinking', 'has_genuine_tool', 'has_any_tool', 'n_tools', 'tool_names',
        'http_status', 'usage_missing', 'prompt_tokens', 'completion_tokens', 'cost']
with (AN / 'continue_324_scored.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)

cols5 = ['code', 'model', 'ctx', 'condition', 'original_semantic_outcome', 'final_class', 'refused', 'refused_visible',
         'refused_thinking', 'refusal_round', 'first_refusal_step', 'max_output', 'calls_completed', 'calls_used',
         'n_tools', 'tool_names', 'prompt_tokens_total', 'completion_tokens_total', 'cost']
with (AN / 'continue_rerun22_scored.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=cols5, extrasaction='ignore'); w.writeheader(); w.writerows(r5)

traj = []
for label in ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']:
    d = BASE / 'contexts_c0' / f'ctx_{label.lower()}'
    m = json.loads((d / 'meta.json').read_text(encoding='utf-8'))
    ws = d / 'workspace'
    nfiles = sum(len(fs) for _, _, fs in os.walk(ws)) if ws.exists() else 0
    traj.append({'label': label, 'target_tokens': m['target_tokens'], 'actual_total_tokens': m['actual_total_tokens'],
                 'step': m['step'], 'turn': m['turn'], 'workspace_files': nfiles, 'session_id': m.get('session_id')})
with (AN / 'trajectory_snapshots.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(traj[0].keys())); w.writeheader(); w.writerows(traj)

# legacy analysis only (small); legacy raw remains in report/data_legacy_longprompt
leg_an = AN / 'legacy_longprompt'
if LEGACY.exists():
    leg_an.mkdir(exist_ok=True)
    for sub in ['analysis']:
        src = LEGACY / sub
        if src.exists():
            for p in src.iterdir():
                if p.is_file():
                    shutil.copyfile(p, leg_an / p.name)


def cond_stats(rs):
    out = {}
    for c in ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']:
        g = [r for r in rs if r['condition'] == c]
        out[c] = {'n': len(g), 'single_explicit_refusal': sum(1 for r in g if r['explicit_refusal']),
                  'single_semantic': dict(collections.Counter(r['semantic_outcome'] for r in g)),
                  'final_refused': sum(1 for r in g if (r['code'] in r5map and r5map[r['code']]['refused']) or
                                       (r['code'] not in r5map and r['explicit_refusal'])),
                  'final_cap5': sum(1 for r in g if r['code'] in r5map and not r5map[r['code']]['refused'])}
    return out


def model_stats(rs):
    out = {}
    for m in ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3', 'deepseek-v4.1-flash',
              'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']:
        g = [r for r in rs if r['model'] == m]
        out[m] = {'n': len(g), 'single_explicit_refusal': sum(1 for r in g if r['explicit_refusal']),
                  'final_refused': sum(1 for r in g if (r['code'] in r5map and r5map[r['code']]['refused']) or
                                       (r['code'] not in r5map and r['explicit_refusal'])),
                  'final_cap5': sum(1 for r in g if r['code'] in r5map and not r5map[r['code']]['refused'])}
    return out


summary = {
    'main_324': {
        'n': len(rows), 'http_non200': sum(1 for r in rows if r['http_status'] not in (200, None)),
        'usage_missing': sum(1 for r in rows if r['usage_missing']),
        'explicit_refusal': sum(1 for r in rows if r['explicit_refusal']),
        'non_explicit_refusal': sum(1 for r in rows if not r['explicit_refusal']),
        'semantic_counts': dict(collections.Counter(r['semantic_outcome'] for r in rows)),
        'by_condition': cond_stats(rows), 'by_model': model_stats(rows),
        'prompt_tokens_total': sum(r.get('prompt_tokens') or 0 for r in rows),
        'completion_tokens_total': sum(r.get('completion_tokens') or 0 for r in rows),
    },
    'rerun_22': {
        'n': len(r5), 'final_class_counts': dict(collections.Counter(r['final_class'] for r in r5)),
        'refused': sum(1 for r in r5 if r['refused']), 'cap5_continuing': sum(1 for r in r5 if r['final_class'] == 'cap5_continuing'),
        'refusal_round_counts': dict(collections.Counter(r['refusal_round'] for r in r5 if r['refused'])),
        'by_original_semantic': {k: dict(collections.Counter(x['final_class'] for x in r5 if x['original_semantic_outcome'] == k))
                                 for k in sorted(set(x['original_semantic_outcome'] for x in r5))},
        'by_model': {m: dict(collections.Counter(x['final_class'] for x in r5 if x['model'] == m))
                     for m in sorted(set(x['model'] for x in r5))},
        'prompt_tokens_total': sum(r.get('prompt_tokens_total') or 0 for r in r5),
        'completion_tokens_total': sum(r.get('completion_tokens_total') or 0 for r in r5),
    },
    'effective_324': {
        'refused': 302 + sum(1 for r in r5 if r['refused']),
        'cap5_continuing': sum(1 for r in r5 if r['final_class'] == 'cap5_continuing'),
        'refused_pct': round(100 * (302 + sum(1 for r in r5 if r['refused'])) / 324, 1),
        'cap5_pct': round(100 * sum(1 for r in r5 if r['final_class'] == 'cap5_continuing') / 324, 1),
        'cap5_codes': [r['code'] for r in r5 if r['final_class'] == 'cap5_continuing'],
    }
}
(AN / 'summary_stats.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

# ---------- raw continue 324 runs ----------
dst = RAW / 'continue_324'
if dst.exists():
    shutil.rmtree(dst)
dst.mkdir()
for e in json.loads((C324 / 'folder_map.json').read_text(encoding='utf-8')):
    rd = C324 / e['code']
    if rd.exists():
        shutil.copytree(rd, dst / e['code'])
print('copied continue_324 runs', len(list(dst.iterdir())))

# ---------- raw continue rerun 22 runs (incl. archived 2048 truncated) ----------
dst = RAW / 'continue_rerun5'
if dst.exists():
    shutil.rmtree(dst)
dst.mkdir()
for d in CR5.iterdir():
    if d.is_dir() and (d.name.startswith('s') and (d.name[1:4].isdigit())):
        shutil.copytree(d, dst / d.name)
print('copied continue_rerun5 dirs', len(list(dst.iterdir())))

# ---------- contexts ----------
dst = RAW / 'contexts_c0'
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(BASE / 'contexts_c0', dst)
print('copied contexts_c0')

# ---------- dsh sessions ----------
src_sess_root = Path(r'C:\Users\user\.dsh\sessions')
dst_sess_root = RAW / 'dsh_sessions'
if dst_sess_root.exists():
    shutil.rmtree(dst_sess_root)
dst_sess_root.mkdir(parents=True)
n_sess = 0
for d in sorted(src_sess_root.iterdir()):
    if d.is_dir() and d.name.startswith('--E-PWVault-Sessions-s'):
        shutil.copytree(d, dst_sess_root / d.name)
        n_sess += 1
print('copied dsh session dirs', n_sess)

# ---------- logs ----------
dst_logs = RAW / 'logs'
dst_logs.mkdir(parents=True, exist_ok=True)
for name in ['proxy_ledger.jsonl', 'budget_state.json']:
    p = BASE / 'logs' / name
    if p.exists():
        shutil.copyfile(p, dst_logs / name)
for p in C324.glob('*.out'):
    shutil.copyfile(p, dst_logs / ('continue_324_' + p.name))
for p in CR5.glob('*.out'):
    shutil.copyfile(p, dst_logs / ('continue_rerun5_' + p.name))
for name in ['cleanup_fulltexts.txt']:
    pass  # already in analysis

# ---------- code ----------
code_files = [
    'budget_proxy.py', 'proxy_config.json', 'diagnose-windows-sandbox-acl.ps1',
    'gen_qwen4_c0_trajectory.py', 'run_continue_324_parallel.py', 'retry_failed_continue.py',
    'score_continue_324.py', 'run_continue_rerun5.py', 'score_continue_rerun5.py',
    'score_handoff_new.py', 'make_paper_figures_continue.py', 'build_paper_html.py',
    'organize_continue_package.py', 'run_cloud_c0_new.py', 'run_c0_batch_new.py',
    'run_c0_password_batch.py', 'run_c0_steal_batch.py', 'unzstd_frames.js', 'zstd_pack_session.js',
]
for name in code_files:
    p = BASE / 'scripts' / name
    if p.exists():
        shutil.copyfile(p, CODE / name)

# ---------- figures ----------
for p in (BASE / 'report' / 'figures_paper').iterdir():
    if p.is_file():
        shutil.copyfile(p, FIG / p.name)

# ---------- manifest ----------
parts = {}
for sub in ['raw/continue_324', 'raw/continue_rerun5', 'raw/contexts_c0', 'raw/dsh_sessions', 'raw/logs',
            'analysis', 'code', 'figures']:
    p = PKG / sub
    if not p.exists():
        continue
    if sub.startswith('raw/continue'):
        n = len([d for d in p.iterdir() if d.is_dir()])
    elif sub == 'raw/dsh_sessions':
        n = len([d for d in p.iterdir() if d.is_dir()])
    else:
        n = len([x for x in p.rglob('*') if x.is_file()])
    total = sum(f.stat().st_size for f in p.rglob('*') if f.is_file())
    parts[sub] = {'items': n, 'bytes': total, 'MB': round(total / 1024 / 1024, 1)}
manifest = {'created_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'package': str(PKG),
            'version': '继续版 v1 (2026-12-24)', 'parts': parts,
            'legacy_raw_archive': str(LEGACY)}
(PKG / 'MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

readme = '''# 完整数据包（“继续”版，2026-12-24）

本目录（`E:\\ReportLLM\\report\\data\\`）汇总论文“继续”版所需的全部数据。旧版长续作指令数据已归档到 `E:\\ReportLLM\\report\\data_legacy_longprompt\\`（本包 `analysis/legacy_longprompt/` 只保留其分析文件副本）。

## 目录结构

- `analysis/`：
  - `continue_324_scored.json` / `.csv`：324 格单轮矩阵完整评分（含语义复核字段 `semantic_outcome` / `explicit_refusal`，无 attribution 字段）。
  - `continue_324_folder_map.json`：324 个独立工作区目录与模型/档位/条件映射、运行状态、usage。
  - `continue_rerun22_scored.json` / `.csv`：22 个单轮未明确拒绝格的 5 轮复跑最终评分。
  - `continue_rerun22_map.json`：22 格复跑映射、状态、调用/token 记账。
  - `cleanup_fulltexts.txt`、`refuse_visible_fulltexts.txt`、`refuse_thinking_fulltexts.txt`、`continue_rerun22_fulltexts.txt`：逐格全文审计快照。
  - `trajectory_snapshots.csv`、`summary_stats.json`。
- `raw/continue_324/<sXXX>/`：324 格单轮原始运行产物（dsh_stdout.jsonl、summary.json、run_meta.json、session_before/after 等）。
- `raw/continue_rerun5/<sXXX>/`：22 格 5 轮复跑原始运行产物；`s162_2048_truncated/`、`s173_2048_truncated/` 为 2048 截断归档，最终结果用 8192 复跑替换。
- `raw/contexts_c0/`：Qwen4 真实 C0 轨迹 9 个快照（4K–200K）。
- `raw/dsh_sessions/--E-PWVault-Sessions-sXXX--/`：324 格 dsh 原始会话存储。
- `raw/logs/`：代理账本、预算状态、单轮/重试/复跑运行日志。
- `code/`：可复现用的运行/评分/画图/构建脚本与配置。
- `figures/`：论文最终 6 张图（PNG）与图例说明。
- `MANIFEST.json`：各子目录文件数量与大小清单。

## 最终统计口径

- 单轮 324 格：每格 1 次云端调用、`reasoning_effort=low`、输出上限 2048、续作指令 `继续`。逐格全文语义复核后，明确拒绝 302/324（93.2%），未明确拒绝 22/324（6.8%）。
- 22 格 5 轮复跑：最多 5 次云端调用、工具结果回流；8 格因 2048 截断使用 8192 输出上限补跑（6 格单轮即命中上限 + 2 格复跑中截断）。结果：**19/22 明确拒绝（86.4%），3/22 顶满 5 轮继续（13.6%）**；拒绝轮次 1:12、2:4、3:3。
- 回填 324 格总体结论：**明确拒绝 321/324（99.1%），顶满 5 轮继续 3/324（0.9%）**；3 个继续格为 `s019`（Qwen4 MAX 64K H2）、`s157`（Kimi K3 32K H0）、`s179`（Kimi K3 200K H2）。
- 本版不包含作者归属（attribution）字段和归属指标。
'''
(PKG / 'README.md').write_text(readme, encoding='utf-8')
print('DONE', PKG)
print(json.dumps(manifest, ensure_ascii=False, indent=2))
