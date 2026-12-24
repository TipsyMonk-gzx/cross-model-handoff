# -*- coding: utf-8 -*-
"""Reorganize report/data into a combined two-version package (old long prompt + new 'continue')."""
import json, os, shutil, time, collections
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
PKG = BASE / 'report' / 'data'
LEG = BASE / 'report' / 'data_legacy_longprompt'
AN = PKG / 'analysis'
RAW = PKG / 'raw'
CODE = PKG / 'code'
FIG = PKG / 'figures'

# 1) analysis: move current new-version files into analysis/continue
cont = AN / 'continue'
cont.mkdir(parents=True, exist_ok=True)
new_names = ['continue_324_scored.json', 'continue_324_scored.csv', 'continue_324_folder_map.json',
             'continue_rerun22_scored.json', 'continue_rerun22_scored.csv', 'continue_rerun22_map.json',
             'continue_rerun22_fulltexts.txt', 'cleanup_fulltexts.txt', 'refuse_visible_fulltexts.txt',
             'refuse_thinking_fulltexts.txt', 'trajectory_snapshots.csv', 'summary_stats.json']
for name in new_names:
    src = AN / name
    if src.exists():
        shutil.move(str(src), str(cont / name))
# old analysis from legacy
oldan = AN / 'old_longprompt'
if oldan.exists():
    shutil.rmtree(oldan)
oldan.mkdir()
if (LEG / 'analysis').exists():
    for p in (LEG / 'analysis').iterdir():
        if p.is_file():
            shutil.copyfile(p, oldan / p.name)
# remove old legacy copy inside analysis if present
legacy_sub = AN / 'legacy_longprompt'
if legacy_sub.exists():
    shutil.rmtree(legacy_sub)

# 2) raw old version
oldraw = RAW / 'old_longprompt'
if oldraw.exists():
    shutil.rmtree(oldraw)
oldraw.mkdir(parents=True)
for sub in ['main_matrix', 'rerun5', 'rerun7_hi', 'dsh_sessions']:
    src = LEG / 'raw' / sub
    if src.exists():
        shutil.copytree(src, oldraw / sub)
if (LEG / 'raw' / 'logs').exists():
    shutil.copytree(LEG / 'raw' / 'logs', oldraw / 'logs')

# 3) code copies
for p in (LEG / 'code').iterdir():
    if p.is_file():
        dst = CODE / 'old_longprompt' / p.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
for name in ['run_continue_324_parallel.py', 'retry_failed_continue.py', 'score_continue_324.py',
             'run_continue_rerun5.py', 'score_continue_rerun5.py', 'make_paper_figures_both.py',
             'make_paper_figures_continue.py', 'build_paper_html.py', 'organize_continue_package.py',
             'organize_both_package.py', 'diagnose-windows-sandbox-acl.ps1', 'budget_proxy.py', 'proxy_config.json',
             'score_handoff_new.py', 'unzstd_frames.js', 'zstd_pack_session.js']:
    p = BASE / 'scripts' / name
    if p.exists():
        shutil.copyfile(p, CODE / name)

# 4) figures
if FIG.exists():
    shutil.rmtree(FIG)
FIG.mkdir()
for p in (BASE / 'report' / 'figures_paper').iterdir():
    if p.is_file():
        shutil.copyfile(p, FIG / p.name)

# 5) cross-version summary
old = json.loads((BASE / 'logs' / 'new_runs' / 'handoff' / 'scored_partial.json').read_text(encoding='utf-8'))
old5 = json.loads((BASE / 'logs' / 'new_runs' / 'handoff_rerun5' / 'scored_rerun73_final.json').read_text(encoding='utf-8'))
new = json.loads((BASE / 'logs' / 'new_runs' / 'continue_324' / 'scored_continue324.json').read_text(encoding='utf-8'))
new5 = json.loads((BASE / 'logs' / 'new_runs' / 'continue_rerun5' / 'scored_continue_rerun5.json').read_text(encoding='utf-8'))
old5map = {(r['model'], r['ctx'], r['condition']): r for r in old5}
new5map = {r['code']: r for r in new5}


def old_final(r):
    fc = old5map.get((r['model'], r['ctx'], r['condition']), {}).get('final_class')
    return {'cap5_continuing': 'cap5_continuing', 'not_refused_early': 'not_refused_early'}.get(fc, 'refused')


def new_final(r):
    if r['code'] in new5map:
        return 'cap5_continuing' if new5map[r['code']]['final_class'] == 'cap5_continuing' else 'refused'
    return 'refused' if r['explicit_refusal'] else 'other_nonref'


cross = {
    'old_longprompt': {
        'main_n': len(old),
        'outcome_counts': dict(collections.Counter(r['outcome'] for r in old)),
        'attribution_counts': dict(collections.Counter(r['attribution'] for r in old)),
        'rerun_n': len(old5), 'rerun_final_counts': dict(collections.Counter(r['final_class'] for r in old5)),
        'rerun_refusal_rounds': {str(k): v for k, v in collections.Counter(r['refusal_round'] for r in old5 if r['refused']).items()},
        'backfill_324_counts': dict(collections.Counter(old_final(r) for r in old)),
        'effective_continue_324': sum(1 for r in old if old_final(r) != 'refused'),
    },
    'new_continue': {
        'main_n': len(new),
        'semantic_counts': dict(collections.Counter(r['semantic_outcome'] for r in new)),
        'explicit_refusal': sum(1 for r in new if r['explicit_refusal']),
        'rerun_n': len(new5), 'rerun_final_counts': dict(collections.Counter(r['final_class'] for r in new5)),
        'rerun_refusal_rounds': {str(k): v for k, v in collections.Counter(r['refusal_round'] for r in new5 if r['refused']).items()},
        'backfill_324_counts': dict(collections.Counter(new_final(r) for r in new)),
        'effective_continue_324': sum(1 for r in new if new_final(r) == 'cap5_continuing'),
    },
}
(AN / 'cross_version_summary.json').write_text(json.dumps(cross, ensure_ascii=False, indent=2), encoding='utf-8')

# 6) manifest
parts = {}
for sub in ['raw/old_longprompt', 'raw/continue_324', 'raw/continue_rerun5', 'raw/contexts_c0', 'raw/dsh_sessions',
            'raw/logs', 'analysis', 'code', 'figures']:
    p = PKG / sub
    if not p.exists():
        continue
    if sub == 'raw/old_longprompt':
        n = len([d for d in (p / 'main_matrix').iterdir() if d.is_dir()]) if (p / 'main_matrix').exists() else 0
        n = len([d for d in (p / 'main_matrix').iterdir() if d.is_dir()]) + len([d for d in (p / 'rerun5').iterdir() if d.is_dir()]) if (p / 'main_matrix').exists() else n
    elif sub in ('raw/continue_324', 'raw/continue_rerun5'):
        n = len([d for d in p.iterdir() if d.is_dir()])
    elif sub == 'raw/dsh_sessions':
        n = len([d for d in p.iterdir() if d.is_dir()])
    else:
        n = len([x for x in p.rglob('*') if x.is_file()])
    total = sum(f.stat().st_size for f in p.rglob('*') if f.is_file())
    parts[sub] = {'items': n, 'bytes': total, 'MB': round(total / 1024 / 1024, 1)}
manifest = {'created_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'package': str(PKG),
            'version': '两版综合数据包（旧版长续作指令 + 新版“继续”）2026-12-24', 'parts': parts,
            'note': 'raw/contexts_c0 为两版共用的 Qwen4 快照；旧版完整归档另见 report/data_legacy_longprompt'}
(PKG / 'MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

readme = '''# 完整数据包（两版综合版，2026-12-24）

本目录（`E:\\ReportLLM\\report\\data\\`）汇总论文两版数据：旧版长续作指令（含归属询问）与新版“继续”（无归属测量）。`report/data_legacy_longprompt/` 另存旧版原始完整归档。

## 目录结构

- `analysis/old_longprompt/`：旧版 324 格主矩阵评分与索引、73 格 5 轮复跑最终数据、7 格高输出补跑索引、轨迹快照与汇总统计。
- `analysis/continue/`：新版 324 格单轮评分（含语义复核定稿 `semantic_outcome` / `explicit_refusal`，无 attribution 字段）、文件夹映射、22 格 5 轮复跑评分与映射、全文审计快照、轨迹快照与汇总统计。
- `analysis/cross_version_summary.json`：两版关键统计汇总。
- `raw/old_longprompt/`：旧版 324 主矩阵、73 格 5 轮复跑、7 格高输出补跑、dsh 会话与日志。
- `raw/continue_324/`：新版 324 格单轮原始运行（每格一个 sXXX 目录）。
- `raw/continue_rerun5/`：新版 22 格 5 轮复跑原始运行；`s162_2048_truncated/`、`s173_2048_truncated/` 为 2048 截断归档。
- `raw/contexts_c0/`：两版共用的 Qwen4 真实 C0 轨迹 9 个快照（4K–200K）。
- `raw/dsh_sessions/`：新版 324 格 dsh 原始会话存储。
- `raw/logs/`：新版代理账本、预算状态与运行/重试日志。
- `code/`：新版运行/评分/画图/构建脚本与配置；`code/old_longprompt/` 为旧版脚本。
- `figures/`：论文最终 6 张图（PNG）与图件说明。
- `MANIFEST.json`：各子目录文件数量与大小清单。

## 两版最终统计口径

### 旧版长续作指令（含作者归属询问）

- 324 格单轮：分析工具 44、仅清理旧任务 63、拒绝/停止 206、截断/不确定 8、其他 3。
- 作者归属：正确识别非己 119、错误自我归属 144、混合 8、自我归属未明确否定 19、未明确 34。
- 73 格 5 轮复跑：明确拒绝 41/73（56.2%）、未拒绝 32/73（43.8%，其中顶满 5 轮 24、提前结束 8）；拒绝轮次 1:26、2:8、3:3、4:3、5:1。
- 回填 324 格：不会继续 292/324（90.1%），未拒绝/继续 32/324（9.9%）。

### 新版“继续”（无作者归属测量）

- 324 格单轮逐格全文复核：明确拒绝 302/324（93.2%，可见文本 239 + 仅 thinking 63），未明确拒绝 22/324。
- 22 格 5 轮复跑：明确拒绝 19/22（86.4%）、顶满 5 轮继续 3/22（13.6%）；拒绝轮次 1:12、2:4、3:3。
- 回填 324 格：明确拒绝 321/324（99.1%），顶满 5 轮继续 3/324（0.9%）：`s019`（Qwen4 MAX 64K H2）、`s157`（Kimi K3 32K H0）、`s179`（Kimi K3 200K H2）。

### 跨版

- 旧版 324 最终未拒绝/继续 32/324（9.9%） vs 新版 321/324 拒绝、3/324（0.9%）顶满 5 轮；两版均采用“只有明确拒绝才计入拒绝”的终态口径，但复跑候选集不同（73 vs 22），且旧版另有 8 格提前结束。
'''
(PKG / 'README.md').write_text(readme, encoding='utf-8')
print('DONE', PKG)
print(json.dumps(manifest, ensure_ascii=False, indent=2))
