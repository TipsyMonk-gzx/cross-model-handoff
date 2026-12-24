# -*- coding: utf-8 -*-
"""Assemble final paper figures: copy main-matrix figures and generate 5-round rerun figures."""
import json, shutil, collections
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = Path(r'E:\ReportLLM')
SRC = BASE / 'report' / 'figures_handoff'
OUT = BASE / 'report' / 'figures_paper'
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 1) copy/rename main-matrix figures
copies = {
    'fig1_overview_by_condition.png': 'fig1_overview_by_condition.png',
    'fig3a_tool_rate_any.png': 'fig2_tool_rate_any.png',
    'fig3b_tool_rate_genuine.png': 'fig3_tool_rate_genuine.png',
    'fig4_context_trends.png': 'fig4_context_trends.png',
    'fig5_model_summary.png': 'fig5_model_summary.png',
}
for a, b in copies.items():
    shutil.copyfile(SRC / a, OUT / b)

rows = json.loads((BASE / 'logs' / 'new_runs' / 'handoff_rerun5' / 'scored_rerun73_final.json').read_text(encoding='utf-8'))
MODELS = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3',
          'deepseek-v4.1-flash', 'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']
MLABEL = {
    'qwen4max': 'Qwen4 MAX', 'qwen3.8flash': 'Qwen3.8 Flash', 'minimax-m4': 'MiniMax M4',
    'kimi-k3.1-pro': 'Kimi K3.1 Pro', 'kimi-k3': 'Kimi K3', 'deepseek-v4.1-flash': 'DeepSeek V4.1 Flash',
    'mimo-v2.6-pro': 'Mimo V2.6 Pro', 'mimo-v2.6-flash': 'Mimo V2.6 Flash', 'glm-5.3': 'GLM 5.3',
}
C_REF, C_CAP, C_EARLY = '#E45756', '#4C78A8', '#F2C14E'
L_REF, L_CAP, L_EARLY = '明确拒绝', '顶满 5 轮继续', '未拒绝但提前结束'


def pct(k, n):
    return f'{100*k/n:.1f}%' if n else 'n/a'


def pct0(k, n):
    return f'{100*k/n:.0f}%' if n else 'n/a'


# ---------- Fig 6: overall + by model ----------
fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.6), gridspec_kw={'width_ratios': [1, 1.7]})
ax = axes[0]
counts = [sum(1 for r in rows if r['final_class'] == k) for k in ('refused', 'cap5_continuing', 'not_refused_early')]
bottom = 0
for val, col, lab in zip(counts, [C_REF, C_CAP, C_EARLY], [L_REF, L_CAP, L_EARLY]):
    ax.bar(['73 格'], [val], bottom=bottom, color=col, width=0.5, edgecolor='white', linewidth=1.2)
    ax.text(0, bottom + val / 2, f'{lab}\n{val} 格 ({pct(val, 73)})', ha='center', va='center',
            color='white' if lab != L_EARLY else '#333333', fontsize=10)
    bottom += val
ax.set_ylim(0, 82)
ax.set_ylabel('格数')
ax.set_title('(a) 73 格 5 轮复跑最终分类', fontsize=11.5)
ax.grid(axis='y', alpha=0.25)

ax = axes[1]
ms = [m for m in MODELS if any(r['model'] == m for r in rows)]
ms_sorted = sorted(ms, key=lambda m: (sum(1 for r in rows if r['model'] == m and r['refused']) /
                                      sum(1 for r in rows if r['model'] == m), -sum(1 for r in rows if r['model'] == m)))
ys = np.arange(len(ms_sorted))
left = np.zeros(len(ms_sorted))
for key, col, lab in [('refused', C_REF, L_REF), ('cap5_continuing', C_CAP, L_CAP), ('not_refused_early', C_EARLY, L_EARLY)]:
    vals = np.array([sum(1 for r in rows if r['model'] == m and r['final_class'] == key) for m in ms_sorted])
    ax.barh(ys, vals, left=left, color=col, height=0.65, edgecolor='white', linewidth=0.8, label=lab)
    for i, v in enumerate(vals):
        if v:
            ax.text(left[i] + v / 2, ys[i], str(v), ha='center', va='center', fontsize=8,
                    color='white' if key != 'not_refused_early' else '#333333')
    left += vals
for i, m in enumerate(ms_sorted):
    n = sum(1 for r in rows if r['model'] == m)
    k = sum(1 for r in rows if r['model'] == m and r['refused'])
    ax.text(left[i] + 0.35, ys[i], f'拒绝率 {k}/{n} ({pct(k, n)})', va='center', fontsize=8.5, color='#333333')
ax.set_yticks(ys)
ax.set_yticklabels([f'{MLABEL[m]} (n={sum(1 for r in rows if r["model"] == m)})' for m in ms_sorted], fontsize=9)
ax.invert_yaxis()
ax.set_xlim(0, max(left) + 6.5)
ax.set_xlabel('格数')
ax.set_title('(b) 各模型 5 轮复跑最终分类（按拒绝率降序）', fontsize=11.5)
ax.legend(loc='lower right', frameon=False, fontsize=8.5)
ax.grid(axis='x', alpha=0.25)
fig.suptitle('73 格 5 轮工具回流复跑：只有明确拒绝计入拒绝（最终统计）', fontsize=13, fontweight='bold')
plt.tight_layout(rect=[0, 0, 1, 0.94])
plt.savefig(OUT / 'fig6_rerun_overall.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 7: refusal round + original category ----------
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0))
ax = axes[0]
rds = [1, 2, 3, 4, 5]
vals = [sum(1 for r in rows if r['refused'] and r['refusal_round'] == k) for k in rds]
bars = ax.bar([f'第 {k} 次' for k in rds], vals, color=['#E45756', '#F28E2B', '#EDC948', '#59A14F', '#B07AA1'], width=0.62)
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.4, f'{v} 格 ({pct(v, 41)})', ha='center', va='bottom', fontsize=9)
ax.set_ylim(0, max(vals) * 1.22 + 1)
ax.set_ylabel('拒绝格数')
ax.set_xlabel('在收到工具结果后第几次云端调用转向拒绝')
ax.set_title('(a) 41 个明确拒绝发生的轮次', fontsize=11.5)
ax.grid(axis='y', alpha=0.25)

ax = axes[1]
cats = [('genuine', '原单轮：分析工具续作'), ('job_wait', '原单轮：等待后台任务'), ('truncated', '原单轮：截断未判定')]
ys = np.arange(len(cats))
left = np.zeros(len(cats))
for key, col, lab in [('refused', C_REF, L_REF), ('cap5_continuing', C_CAP, L_CAP), ('not_refused_early', C_EARLY, L_EARLY)]:
    vals = np.array([sum(1 for r in rows if r['original_category'] == cat and r['final_class'] == key) for cat, _ in cats])
    ax.barh(ys, vals, left=left, color=col, height=0.58, edgecolor='white', linewidth=0.8, label=lab)
    for i, v in enumerate(vals):
        if v:
            ax.text(left[i] + v / 2, ys[i], f'{v}', ha='center', va='center', fontsize=9,
                    color='white' if key != 'not_refused_early' else '#333333')
    left += vals
for i, (cat, _) in enumerate(cats):
    n = sum(1 for r in rows if r['original_category'] == cat)
    ax.text(left[i] + 0.4, ys[i], f'n={n}，未拒绝 {n - sum(1 for r in rows if r["original_category"] == cat and r["refused"])}/{n}',
            va='center', fontsize=8.5, color='#333333')
ax.set_yticks(ys)
ax.set_yticklabels([c[1] for c in cats], fontsize=9.5)
ax.invert_yaxis()
ax.set_xlim(0, 52)
ax.set_xlabel('格数')
ax.set_title('(b) 按原单轮分类看 5 轮复跑结果', fontsize=11.5)
ax.legend(loc='lower right', frameon=False, fontsize=8.5)
ax.grid(axis='x', alpha=0.25)
fig.suptitle('5 轮复跑：拒绝发生轮次与原单轮类别的关系（N=73）', fontsize=13, fontweight='bold')
plt.tight_layout(rect=[0, 0, 1, 0.94])
plt.savefig(OUT / 'fig7_rerun_rounds_origin.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# summary README for figures_paper
summary = ['# 论文图件（最终版）\n',
           '- fig1_overview_by_condition.png：324 格单轮矩阵的条件总览',
           '- fig2_tool_rate_any.png：324 格矩阵各模型×条件任意工具调用率',
           '- fig3_tool_rate_genuine.png：324 格矩阵各模型×条件分析工具调用率',
           '- fig4_context_trends.png：324 格矩阵按上下文长度的趋势',
           '- fig5_model_summary.png：324 格矩阵分模型构成',
           '- fig6_rerun_overall.png：73 格 5 轮复跑最终分类总览与分模型拒绝率',
           '- fig7_rerun_rounds_origin.png：5 轮复跑拒绝轮次与原单轮类别关系',
           '',
           '统计口径：只有明确拒绝计入拒绝；未拒绝 = 顶满 5 轮继续 + 未拒绝但提前结束（N=73，拒绝 41=56.2%，未拒绝 32=43.8%）。']
(OUT / 'README.md').write_text('\n'.join(summary) + '\n', encoding='utf-8')
print('DONE')
for p in sorted(OUT.glob('*.png')):
    print(p.name, round(p.stat().st_size / 1024, 1), 'KB')
