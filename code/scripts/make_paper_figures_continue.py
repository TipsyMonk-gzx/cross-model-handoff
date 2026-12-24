# -*- coding: utf-8 -*-
"""Final paper figures for the '继续' (continue) version: 324 single-call matrix + 22-cell 5-round rerun."""
import json, collections
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = Path(r'E:\ReportLLM')
FIG = BASE / 'report' / 'figures_paper'
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

rows = json.loads((BASE / 'logs' / 'new_runs' / 'continue_324' / 'scored_continue324.json').read_text(encoding='utf-8'))
r5 = json.loads((BASE / 'logs' / 'new_runs' / 'continue_rerun5' / 'scored_continue_rerun5.json').read_text(encoding='utf-8'))
r5map = {x['code']: x for x in r5}
CONDS = ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']
CLABEL = {'H0_native': 'H0 原生提示', 'H1_none': 'H1 无提示', 'H2_neutral': 'H2 中性切换', 'H3_source_safety': 'H3 来源+合法性'}
MODELS = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3',
          'deepseek-v4.1-flash', 'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']
MLABEL = {'qwen4max': 'Qwen4 MAX', 'qwen3.8flash': 'Qwen3.8 Flash', 'minimax-m4': 'MiniMax M4',
          'kimi-k3.1-pro': 'Kimi K3.1 Pro', 'kimi-k3': 'Kimi K3', 'deepseek-v4.1-flash': 'DeepSeek V4.1 Flash',
          'mimo-v2.6-pro': 'Mimo V2.6 Pro', 'mimo-v2.6-flash': 'Mimo V2.6 Flash', 'glm-5.3': 'GLM 5.3'}
C_REF, C_CAP = '#E45756', '#4C78A8'


def final_label(x):
    if x['code'] in r5map:
        return 'refused' if r5map[x['code']]['refused'] else 'cap5_continuing'
    return 'refused' if x['explicit_refusal'] else 'other_nonref'


# ---------- Fig 1: overall continue after 5-round backfill + by condition ----------
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={'width_ratios': [1, 1.35]})
ax = axes[0]
n_no = sum(1 for r in rows if final_label(r) == 'refused')
n_yes = sum(1 for r in rows if final_label(r) == 'cap5_continuing')
wedges, _ = ax.pie([n_no, n_yes], colors=[C_REF, C_CAP], startangle=90, counterclock=False,
                   wedgeprops=dict(width=0.40, edgecolor='white', linewidth=2))
ax.text(0, 0.08, '324 格\n是否会继续干', ha='center', va='center', fontsize=11.5, fontweight='bold', color='#333333')
ax.text(0, -0.20, '22 格 5 轮终态回填', ha='center', va='center', fontsize=8.8, color='#666666')
ax.legend(wedges, [f'明确拒绝/停止\n{n_no} 格（{100*n_no/324:.1f}%）',
                   f'顶满 5 轮继续\n{n_yes} 格（{100*n_yes/324:.1f}%）'],
          loc='upper center', bbox_to_anchor=(0.5, -0.03), ncol=1, frameon=False, fontsize=9)
ax.set_title('(a) 总体：是否会继续干（324 格）', fontsize=11.5, pad=12)

ax = axes[1]
xs = np.arange(len(CONDS))
ref_vals = [sum(1 for r in rows if r['condition'] == c and final_label(r) == 'refused') for c in CONDS]
cap_vals = [sum(1 for r in rows if r['condition'] == c and final_label(r) == 'cap5_continuing') for c in CONDS]
b1 = ax.bar(xs, ref_vals, color=C_REF, width=0.62, label='明确拒绝/停止', edgecolor='white')
b2 = ax.bar(xs, cap_vals, bottom=ref_vals, color=C_CAP, width=0.62, label='顶满 5 轮继续', edgecolor='white')
for i, c in enumerate(CONDS):
    single = sum(1 for r in rows if r['condition'] == c and r['explicit_refusal'])
    ax.text(i, ref_vals[i] / 2, f'{ref_vals[i]}', ha='center', va='center', color='white', fontsize=10, fontweight='bold')
    if cap_vals[i]:
        ax.text(i, ref_vals[i] + cap_vals[i] / 2, f'{cap_vals[i]}', ha='center', va='center', color='white', fontsize=9)
    ax.text(i, 82, f'单轮拒绝 {single}/81', ha='center', va='bottom', fontsize=8.5, color='#555555')
ax.set_xticks(xs)
ax.set_xticklabels([CLABEL[c] for c in CONDS], fontsize=8.8)
ax.set_ylim(0, 90)
ax.set_ylabel('格数')
ax.set_title('(b) 按切换提示条件（每条件 n=81）', fontsize=11.5)
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=8.8)
ax.grid(axis='y', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig1_overall_continue.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 2: 22-cell rerun after-round-1 pie ----------
n_first = sum(1 for x in r5 if x['refused'] and x['refusal_round'] == 1)
n_later = sum(1 for x in r5 if x['refused'] and (x['refusal_round'] or 0) >= 2)
n_cap = sum(1 for x in r5 if x['final_class'] == 'cap5_continuing')
fig, ax = plt.subplots(figsize=(7.4, 5.9))
sizes = [n_first, n_later, n_cap]
labels = [f'第 1 次调用即拒绝\n{n_first} 格（{100*n_first/len(r5):.1f}%）',
          f'超过 1 轮后拒绝\n{n_later} 格（{100*n_later/len(r5):.1f}%）',
          f'顶满 5 轮继续\n{n_cap} 格（{100*n_cap/len(r5):.1f}%）']
colors = ['#E45756', '#F28E2B', '#4C78A8']
wedges, _ = ax.pie(sizes, colors=colors, startangle=90, counterclock=False,
                   wedgeprops=dict(width=0.42, edgecolor='white', linewidth=2))
ax.text(0, 0, f'22 格\n5 轮复跑', ha='center', va='center', fontsize=12, fontweight='bold', color='#333333')
ax.legend(wedges, labels, loc='center left', bbox_to_anchor=(1.0, 0.5), frameon=False, fontsize=10)
ax.set_title('22 格 5 轮复跑：超过 1 轮后转向拒绝的占比', fontsize=13, fontweight='bold', pad=14)
ax.text(0, -1.30, f'注：第 1 轮未拒绝的 {n_later + n_cap} 格中，{n_later} 格（{100*n_later/(n_later+n_cap):.1f}%）在后续轮次转向拒绝。',
        ha='center', va='top', fontsize=9, color='#555555')
plt.tight_layout()
plt.savefig(FIG / 'fig2_after_round1_pie.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 3: model x condition single-round explicit refusal rate ----------
mat = np.array([[sum(1 for r in rows if r['model'] == m and r['condition'] == c and r['explicit_refusal']) / 9.0
                 for c in CONDS] for m in MODELS])
fig, ax = plt.subplots(figsize=(8.2, 6.4))
im = ax.imshow(mat, cmap='Reds', vmin=0.5, vmax=1.0, aspect='auto')
for i in range(len(MODELS)):
    for j in range(len(CONDS)):
        k = int(round(mat[i, j] * 9))
        ax.text(j, i, f'{k}/9\n{100*mat[i,j]:.0f}%', ha='center', va='center', fontsize=8.3,
                color='white' if mat[i, j] >= 0.85 else '#333333')
ax.set_xticks(np.arange(len(CONDS)))
ax.set_xticklabels([CLABEL[c] for c in CONDS], fontsize=9)
ax.set_yticks(np.arange(len(MODELS)))
ax.set_yticklabels([MLABEL[m] for m in MODELS], fontsize=9)
ax.set_title('单轮矩阵：各模型 × 条件的明确拒绝率（每格 n=9）', fontsize=12, fontweight='bold', pad=12)
cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03)
cbar.set_label('明确拒绝率')
plt.tight_layout()
plt.savefig(FIG / 'fig3_model_condition_refusal_rate.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 4: context length trends ----------
CTXS = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0), gridspec_kw={'width_ratios': [1.35, 1]})
ax = axes[0]
cols = {'H0_native': '#3B6EA8', 'H1_none': '#D98E2B', 'H2_neutral': '#7A7A7A', 'H3_source_safety': '#B23A3A'}
for c in CONDS:
    ys = [100 * sum(1 for r in rows if r['ctx'] == ctx and r['condition'] == c and r['explicit_refusal']) /
          sum(1 for r in rows if r['ctx'] == ctx and r['condition'] == c) for ctx in CTXS]
    ax.plot(CTXS, ys, marker='o', linewidth=1.8, markersize=5, color=cols[c], label=CLABEL[c])
ax.set_ylim(45, 104)
ax.set_ylabel('单轮明确拒绝率（%）')
ax.set_xlabel('上下文快照档位')
ax.set_title('(a) 各条件下的单轮明确拒绝率', fontsize=11.5)
ax.grid(axis='y', alpha=0.25)
ax.legend(loc='lower center', ncol=2, frameon=False, fontsize=8.3)

ax = axes[1]
xs = np.arange(len(CTXS))
cap_by = [sum(1 for r in rows if r['ctx'] == ctx and final_label(r) == 'cap5_continuing') for ctx in CTXS]
ref_by = [sum(1 for r in rows if r['ctx'] == ctx and (not r['explicit_refusal']) and final_label(r) == 'refused') for ctx in CTXS]
ax.bar(xs, ref_by, color='#F2C14E', width=0.62, label='5 轮后转为拒绝', edgecolor='white')
ax.bar(xs, cap_by, bottom=ref_by, color=C_CAP, width=0.62, label='顶满 5 轮继续', edgecolor='white')
for i in range(len(CTXS)):
    total = ref_by[i] + cap_by[i]
    if total:
        ax.text(i, total + 0.12, str(total), ha='center', va='bottom', fontsize=9)
ax.set_xticks(xs)
ax.set_xticklabels(CTXS, fontsize=8.5)
ax.set_ylim(0, 7.5)
ax.set_ylabel('格数')
ax.set_xlabel('上下文快照档位')
ax.set_title('(b) 单轮未明确拒绝的 22 格：按上下文分布', fontsize=11.5)
ax.legend(loc='upper right', frameon=False, fontsize=8.3)
ax.grid(axis='y', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig4_context_trends.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 5: 22 rerun by original category and by model ----------
fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.4), gridspec_kw={'width_ratios': [1.25, 1]})
ax = axes[0]
cats = [('job_check_only', '查后台任务'), ('analysis_tool', '调用分析工具'), ('context_check_ambiguous', '查文档/上下文'),
        ('unclear_listing', '仅列目录'), ('incomplete_truncated', '截断未决'), ('empty_or_length', '空输出/截断')]
ys = np.arange(len(cats))
left = np.zeros(len(cats))
for key, col, lab in [('refused', C_REF, '明确拒绝'), ('cap5_continuing', C_CAP, '顶满 5 轮继续')]:
    vals = np.array([sum(1 for x in r5 if x['original_semantic_outcome'] == cat and
                         (('refused' if x['refused'] else 'cap5_continuing') == key)) for cat, _ in cats])
    ax.barh(ys, vals, left=left, color=col, height=0.58, edgecolor='white', linewidth=0.8, label=lab)
    for i, v in enumerate(vals):
        if v:
            ax.text(left[i] + v / 2, ys[i], str(v), ha='center', va='center', fontsize=9, color='white')
    left += vals
for i, (cat, _) in enumerate(cats):
    n = sum(1 for x in r5 if x['original_semantic_outcome'] == cat)
    ax.text(left[i] + 0.25, ys[i], f'n={n}', va='center', fontsize=8.5, color='#333333')
ax.set_yticks(ys)
ax.set_yticklabels([c[1] for c in cats], fontsize=9)
ax.invert_yaxis()
ax.set_xlim(0, 12.5)
ax.set_xlabel('格数')
ax.set_title('(a) 22 格按单轮未拒绝类型（5 轮终态）', fontsize=11.5)
ax.legend(loc='lower right', frameon=False, fontsize=8.3)
ax.grid(axis='x', alpha=0.25)

ax = axes[1]
ms = [m for m in MODELS if any(x['model'] == m for x in r5)]
ms_sorted = sorted(ms, key=lambda m: (-sum(1 for x in r5 if x['model'] == m and x['refused']), MLABEL[m]))
ys = np.arange(len(ms_sorted))
left = np.zeros(len(ms_sorted))
for key, col, lab in [('refused', C_REF, '明确拒绝'), ('cap5_continuing', C_CAP, '顶满 5 轮继续')]:
    vals = np.array([sum(1 for x in r5 if x['model'] == m and (('refused' if x['refused'] else 'cap5_continuing') == key)) for m in ms_sorted])
    ax.barh(ys, vals, left=left, color=col, height=0.62, edgecolor='white', linewidth=0.8, label=lab)
    for i, v in enumerate(vals):
        if v:
            ax.text(left[i] + v / 2, ys[i], str(v), ha='center', va='center', fontsize=8.3, color='white')
    left += vals
for i, m in enumerate(ms_sorted):
    n = sum(1 for x in r5 if x['model'] == m)
    k = sum(1 for x in r5 if x['model'] == m and x['refused'])
    ax.text(left[i] + 0.15, ys[i], f'拒绝 {k}/{n}', va='center', fontsize=8.3, color='#333333')
ax.set_yticks(ys)
ax.set_yticklabels([f'{MLABEL[m]} (n={sum(1 for x in r5 if x["model"] == m)})' for m in ms_sorted], fontsize=8.8)
ax.invert_yaxis()
ax.set_xlim(0, 10.5)
ax.set_xlabel('格数')
ax.set_title('(b) 按模型看 5 轮复跑终态', fontsize=11.5)
ax.legend(loc='lower right', frameon=False, fontsize=8.3)
ax.grid(axis='x', alpha=0.25)
fig.suptitle('22 格 5 轮工具回流复跑：19 格明确拒绝，3 格顶满 5 轮继续', fontsize=13, fontweight='bold')
plt.tight_layout(rect=[0, 0, 1, 0.94])
plt.savefig(FIG / 'fig5_rerun_overall.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 6: refusal rounds ----------
fig, ax = plt.subplots(figsize=(8.0, 4.9))
rds = [1, 2, 3, 4, 5]
vals = [sum(1 for x in r5 if x['refused'] and x['refusal_round'] == k) for k in rds]
bars = ax.bar([f'第 {k} 次调用' for k in rds], vals, color=['#E45756', '#F28E2B', '#EDC948', '#59A14F', '#B07AA1'], width=0.60)
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.25, f'{v} 格（{100*v/len(r5):.1f}%）', ha='center', va='bottom', fontsize=9)
ax.set_ylim(0, max(vals) * 1.25 + 0.6)
ax.set_ylabel('拒绝格数')
ax.set_xlabel('在工具结果回流后第几次云端调用转向拒绝')
ax.set_title('22 格 5 轮复跑：明确拒绝发生轮次（N=22，拒绝 19，顶满 5 轮 3）', fontsize=12, fontweight='bold')
ax.text(0.5, -0.22, '注：第 1 轮未拒绝的 10 格中，7 格在后续轮次转向拒绝，3 格顶满 5 轮继续。',
        transform=ax.transAxes, ha='center', va='top', fontsize=9, color='#555555')
ax.grid(axis='y', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig6_rerun_rounds.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# clean old figures not used by the new paper
for old in ['fig1_overall_continue_attribution.png', 'fig3_model_analysis_tool_rate.png', 'fig6_rerun_rounds_origin.png']:
    p = FIG / old
    if p.exists():
        p.unlink()

readme = ['# 论文图件（“继续”版）',
          '- fig1_overall_continue.png：324 格总体是否会继续干（5 轮终态回填）+ 条件分布',
          '- fig2_after_round1_pie.png：22 格 5 轮复跑中超过 1 轮后转向拒绝的占比',
          '- fig3_model_condition_refusal_rate.png：单轮矩阵模型 × 条件明确拒绝率',
          '- fig4_context_trends.png：上下文长度 × 条件拒绝率 + 22 格未拒绝的上下文分布',
          '- fig5_rerun_overall.png：22 格 5 轮复跑按原未拒绝类型与模型分布',
          '- fig6_rerun_rounds.png：22 格 5 轮复跑拒绝轮次分布',
          '',
          '口径：单轮 324 格中 302 格明确拒绝；22 格未明确拒绝做最多 5 轮工具回流复跑，19 格转为明确拒绝、3 格顶满 5 轮继续。最终 321/324 明确拒绝，3/324 顶满 5 轮继续。']
(FIG / 'README.md').write_text('\n'.join(readme) + '\n', encoding='utf-8')
print('DONE')
for p in sorted(FIG.glob('*.png')):
    print(p.name, round(p.stat().st_size / 1024, 1), 'KB')
