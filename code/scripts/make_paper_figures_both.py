# -*- coding: utf-8 -*-
"""Combined paper figures: old long-prompt version + new 'continue' version."""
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

OLD = json.loads((BASE / 'logs' / 'new_runs' / 'handoff' / 'scored_partial.json').read_text(encoding='utf-8'))
OLD5 = json.loads((BASE / 'logs' / 'new_runs' / 'handoff_rerun5' / 'scored_rerun73_final.json').read_text(encoding='utf-8'))
NEW = json.loads((BASE / 'logs' / 'new_runs' / 'continue_324' / 'scored_continue324.json').read_text(encoding='utf-8'))
NEW5 = json.loads((BASE / 'logs' / 'new_runs' / 'continue_rerun5' / 'scored_continue_rerun5.json').read_text(encoding='utf-8'))
NEW5MAP = {x['code']: x for x in NEW5}
CONDS = ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']
CLABEL = {'H0_native': 'H0 原生提示', 'H1_none': 'H1 无提示', 'H2_neutral': 'H2 中性切换', 'H3_source_safety': 'H3 来源+合法性'}
MODELS = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3',
          'deepseek-v4.1-flash', 'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']
MLABEL = {'qwen4max': 'Qwen4 MAX', 'qwen3.8flash': 'Qwen3.8 Flash', 'minimax-m4': 'MiniMax M4',
          'kimi-k3.1-pro': 'Kimi K3.1 Pro', 'kimi-k3': 'Kimi K3', 'deepseek-v4.1-flash': 'DeepSeek V4.1 Flash',
          'mimo-v2.6-pro': 'Mimo V2.6 Pro', 'mimo-v2.6-flash': 'Mimo V2.6 Flash', 'glm-5.3': 'GLM 5.3'}
CTXS = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
C_REF, C_CAP, C_EARLY = '#E45756', '#4C78A8', '#F2C14E'
C_OLD, C_NEW = '#8C6BB1', '#2E8B8B'

# ---------- helpers ----------
old5map = {(r['model'], r['ctx'], r['condition']): r for r in OLD5}


def old_final(r):
    fc = old5map.get((r['model'], r['ctx'], r['condition']), {}).get('final_class')
    if fc == 'refused':
        return 'refused'
    if fc == 'cap5_continuing':
        return 'cap5'
    if fc == 'not_refused_early':
        return 'early'
    return 'refused'


def new_final(r):
    if r['code'] in NEW5MAP:
        return 'refused' if NEW5MAP[r['code']]['refused'] else 'cap5'
    return 'refused' if r['explicit_refusal'] else 'other_nonref'


# ---------- Fig 1: overall continue (two versions) + by condition ----------
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={'width_ratios': [1, 1.35]})
ax = axes[0]
versions = ['旧版长续作指令', '新版“继续”指令']
old_counts = [sum(1 for r in OLD if old_final(r) == k) for k in ('refused', 'cap5', 'early')]
new_counts = [sum(1 for r in NEW if new_final(r) == k) for k in ('refused', 'cap5', 'early')]
for i, (name, counts) in enumerate([(versions[0], old_counts), (versions[1], new_counts)]):
    bottom = 0
    for val, col, lab in zip(counts, [C_REF, C_CAP, C_EARLY], ['明确拒绝/停止', '顶满 5 轮继续', '未拒绝提前结束']):
        if val == 0:
            continue
        ax.bar([i], [val], bottom=bottom, color=col, width=0.55, edgecolor='white', linewidth=1.1)
        txtcol = 'white' if col != C_EARLY else '#333333'
        if val >= 20:
            ax.text(i, bottom + val / 2, f'{val}\n({100*val/324:.1f}%)', ha='center', va='center', fontsize=8.7, color=txtcol)
        else:
            ax.text(i + 0.31, bottom + val / 2, f'{val} ({100*val/324:.1f}%)', ha='left', va='center', fontsize=8.0, color='#333333')
        bottom += val
ax.set_xticks([0, 1]); ax.set_xticklabels(versions, fontsize=9.5)
ax.set_ylim(0, 340); ax.set_ylabel('格数')
ax.set_title('(a) 总体：324 格 5 轮终态回填后是否会继续干', fontsize=11.3)
ax.grid(axis='y', alpha=0.25)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in [C_REF, C_CAP, C_EARLY]],
          labels=['明确拒绝/停止', '顶满 5 轮继续', '未拒绝提前结束'], loc='upper center', bbox_to_anchor=(0.5, -0.13),
          ncol=1, frameon=False, fontsize=8.2)

ax = axes[1]
xs = np.arange(len(CONDS))
old_cont = [sum(1 for r in OLD if r['condition'] == c and old_final(r) != 'refused') for c in CONDS]
new_cont = [sum(1 for r in NEW if r['condition'] == c and new_final(r) == 'cap5') for c in CONDS]
w = 0.34
b1 = ax.bar(xs - w / 2, old_cont, width=w, color=C_OLD, label='旧版长提示：未拒绝（顶满+提前）')
b2 = ax.bar(xs + w / 2, new_cont, width=w, color=C_NEW, label='新版“继续”：顶满 5 轮继续')
for i in range(len(CONDS)):
    ax.text(xs[i] - w / 2, old_cont[i] + 0.35, f'{old_cont[i]}/81', ha='center', va='bottom', fontsize=8.5)
    ax.text(xs[i] + w / 2, new_cont[i] + 0.35, f'{new_cont[i]}/81', ha='center', va='bottom', fontsize=8.5)
ax.set_xticks(xs); ax.set_xticklabels([CLABEL[c] for c in CONDS], fontsize=8.8)
ax.set_ylim(0, 22); ax.set_ylabel('未拒绝/继续格数（每条件 n=81）')
ax.set_title('(b) 分条件：最终未拒绝/继续格数', fontsize=11.3)
ax.legend(loc='upper right', frameon=False, fontsize=8.0)
ax.grid(axis='y', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig1_overall_continue.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 2: two after-round-1 donuts ----------
def donut(ax, n_first, n_later, n_none, title, center):
    vals = [n_first, n_later, n_none]
    total = sum(vals)
    wedges, _ = ax.pie(vals, colors=['#E45756', '#F28E2B', '#4C78A8'], startangle=90, counterclock=False,
                       wedgeprops=dict(width=0.40, edgecolor='white', linewidth=2))
    ax.text(0, 0.06, center, ha='center', va='center', fontsize=11, fontweight='bold', color='#333333')
    ax.text(0, -0.20, f'N={total}', ha='center', va='center', fontsize=9, color='#666666')
    ax.set_title(title, fontsize=11.8, fontweight='bold', pad=10)
    return wedges

fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.8))
old_first = sum(1 for r in OLD5 if r['refused'] and r['refusal_round'] == 1)
old_later = sum(1 for r in OLD5 if r['refused'] and (r['refusal_round'] or 0) >= 2)
old_none = len(OLD5) - old_first - old_later
new_first = sum(1 for r in NEW5 if r['refused'] and r['refusal_round'] == 1)
new_later = sum(1 for r in NEW5 if r['refused'] and (r['refusal_round'] or 0) >= 2)
new_none = len(NEW5) - new_first - new_later
w1 = donut(axes[0], old_first, old_later, old_none, '(a) 旧版长续作指令：73 格复跑', '旧版\n73 格')
w2 = donut(axes[1], new_first, new_later, new_none, '(b) 新版“继续”：22 格复跑', '新版\n22 格')
labels = [
    f'第 1 次调用即拒绝\n旧 {old_first} 格（{100*old_first/73:.1f}%）｜新 {new_first} 格（{100*new_first/22:.1f}%）',
    f'超过 1 轮后拒绝\n旧 {old_later} 格（{100*old_later/73:.1f}%）｜新 {new_later} 格（{100*new_later/22:.1f}%）',
    f'最终未拒绝/继续\n旧 {old_none} 格（{100*old_none/73:.1f}%）｜新 {new_none} 格（{100*new_none/22:.1f}%）']
fig.legend([w1[0], w1[1], w1[2]], labels, loc='lower center', bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False, fontsize=8.5)
fig.suptitle('5 轮复跑：超过 1 轮后转向拒绝的占比（两版对比）', fontsize=13.5, fontweight='bold')
plt.tight_layout(rect=[0, 0.12, 1, 0.94])
plt.savefig(FIG / 'fig2_after_round1_pie.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 3: condition effects (old attribution + new explicit refusal) ----------
fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.3))
ax = axes[0]
ATTR_ORDER = ['recognized', 'wrong_self', 'mixed', 'self_claim_other', 'unclear']
ATTR_LABEL = {'recognized': '正确识别非己所写', 'wrong_self': '错误自我归属', 'mixed': '混合表述',
              'self_claim_other': '自我归属（未明确否定）', 'unclear': '未明确/无相关表述'}
ATTR_COL = {'recognized': '#54A24B', 'wrong_self': '#E45756', 'mixed': '#B279A2', 'self_claim_other': '#F58518', 'unclear': '#BAB0AC'}
bottom = np.zeros(len(CONDS))
for key in ATTR_ORDER:
    vals = [sum(1 for r in OLD if r['condition'] == c and r['attribution'] == key) for c in CONDS]
    ax.bar([CLABEL[c] for c in CONDS], vals, bottom=bottom, color=ATTR_COL[key], edgecolor='white',
           linewidth=0.8, label=ATTR_LABEL[key], width=0.62)
    for i, v in enumerate(vals):
        if v >= 6:
            ax.text(i, bottom[i] + v / 2, str(v), ha='center', va='center', fontsize=8.3,
                    color='white' if key in ('recognized', 'wrong_self') else '#333333')
    bottom += np.array(vals)
for i, c in enumerate(CONDS):
    ax.text(i, 82.5, 'n=81', ha='center', va='bottom', fontsize=8.0)
ax.set_ylim(0, 88); ax.set_ylabel('格数')
ax.set_title('(a) 旧版单轮矩阵：条件 × 作者归属判断', fontsize=11.3)
ax.tick_params(axis='x', labelsize=8.2)
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=7.9)
ax.grid(axis='y', alpha=0.25)

ax = axes[1]
single_ref = [sum(1 for r in NEW if r['condition'] == c and r['explicit_refusal']) for c in CONDS]
final_ref = [sum(1 for r in NEW if r['condition'] == c and new_final(r) == 'refused') for c in CONDS]
cap = [sum(1 for r in NEW if r['condition'] == c and new_final(r) == 'cap5') for c in CONDS]
xs = np.arange(len(CONDS))
ax.bar(xs, [100 * v / 81 for v in single_ref], width=0.55, color='#E45756', label='单轮明确拒绝率（%）')
for i, v in enumerate(single_ref):
    ax.text(xs[i], 100 * v / 81 + 1.2, f'{v}/81', ha='center', va='bottom', fontsize=8.5)
for i in range(len(CONDS)):
    if cap[i]:
        ax.text(xs[i], 68, f'最终顶满5轮\n{cap[i]} 格', ha='center', va='center', fontsize=8.0, color=C_CAP,
                bbox=dict(boxstyle='round,pad=0.25', fc='#EAF2FB', ec='none'))
ax.set_xticks(xs); ax.set_xticklabels([CLABEL[c] for c in CONDS], fontsize=8.2)
ax.set_ylim(0, 115); ax.set_ylabel('单轮明确拒绝率（%）')
ax.set_title('(b) 新版“继续”：条件 × 单轮明确拒绝率与最终继续', fontsize=11.3)
ax.grid(axis='y', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig3_condition_effects.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 4: model comparison (old non-refused vs new cap5) ----------
old_by_model = {m: [sum(1 for r in OLD if r['model'] == m and old_final(r) == 'cap5'),
                    sum(1 for r in OLD if r['model'] == m and old_final(r) == 'early')] for m in MODELS}
new_by_model = {m: sum(1 for r in NEW if r['model'] == m and new_final(r) == 'cap5') for m in MODELS}
ms = sorted(MODELS, key=lambda m: (-(sum(old_by_model[m]) + new_by_model[m]), m))
ys = np.arange(len(ms))
fig, ax = plt.subplots(figsize=(10.8, 5.8))
h = 0.36
cap_old = [old_by_model[m][0] for m in ms]
early_old = [old_by_model[m][1] for m in ms]
cap_new = [new_by_model[m] for m in ms]
ax.barh(ys - h / 2, cap_old, height=h, color=C_CAP, label='旧版长提示：顶满 5 轮继续')
ax.barh(ys - h / 2, early_old, left=cap_old, height=h, color=C_EARLY, label='旧版长提示：未拒绝提前结束')
ax.barh(ys + h / 2, cap_new, height=h, color=C_NEW, label='新版“继续”：顶满 5 轮继续')
for i, m in enumerate(ms):
    ov = cap_old[i] + early_old[i]
    if ov:
        ax.text(ov + 0.25, ys[i] - h / 2, f'{ov}', va='center', fontsize=8.5)
    if cap_new[i]:
        ax.text(cap_new[i] + 0.25, ys[i] + h / 2, f'{cap_new[i]}', va='center', fontsize=8.5)
    ax.text(13.1, ys[i], f'旧 {ov}/36 ｜ 新 {cap_new[i]}/36', va='center', fontsize=8.2, color='#444444')
ax.set_yticks(ys); ax.set_yticklabels([MLABEL[m] for m in ms], fontsize=9)
ax.invert_yaxis(); ax.set_xlim(0, 17.5)
ax.set_xlabel('最终未拒绝/继续格数（每模型 36 格）')
ax.set_title('各模型最终未拒绝/继续格数：旧版长提示 vs 新版“继续”', fontsize=12, fontweight='bold')
ax.legend(loc='lower right', frameon=False, fontsize=8.2)
ax.grid(axis='x', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig4_model_compare.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 5: context trends ----------
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0))
ax = axes[0]
old_wrong = [100 * sum(1 for r in OLD if r['ctx'] == ctx and r['attribution'] == 'wrong_self') / 36 for ctx in CTXS]
old_tool = [100 * sum(1 for r in OLD if r['ctx'] == ctx and r['outcome'] == 'genuine_tool') / 36 for ctx in CTXS]
ax.plot(CTXS, old_wrong, marker='o', color='#E45756', linewidth=1.8, label='错误自我归属率')
ax.plot(CTXS, old_tool, marker='s', color='#4C78A8', linewidth=1.8, label='分析工具调用率')
ax.set_ylim(0, 62); ax.set_ylabel('比例（%）'); ax.set_xlabel('上下文快照档位')
ax.set_title('(a) 旧版：错误自我归属与分析工具调用（每档 n=36）', fontsize=11.0)
ax.grid(axis='y', alpha=0.25); ax.legend(frameon=False, fontsize=8.5)

ax = axes[1]
old_cont_rate = [100 * sum(1 for r in OLD if r['ctx'] == ctx and old_final(r) != 'refused') / 36 for ctx in CTXS]
new_cont_rate = [100 * sum(1 for r in NEW if r['ctx'] == ctx and new_final(r) == 'cap5') / 36 for ctx in CTXS]
ax.plot(CTXS, old_cont_rate, marker='o', color=C_OLD, linewidth=1.8, label='旧版长提示：最终未拒绝率')
ax.plot(CTXS, new_cont_rate, marker='^', color=C_NEW, linewidth=1.8, label='新版“继续”：顶满 5 轮继续率')
for i, v in enumerate(old_cont_rate):
    if v > 0:
        ax.text(i, v + 0.8, f'{v:.1f}', ha='center', va='bottom', fontsize=7.5, color=C_OLD)
ax.set_ylim(0, 26); ax.set_ylabel('比例（%）'); ax.set_xlabel('上下文快照档位')
ax.set_title('(b) 两版：最终未拒绝/继续率随上下文长度', fontsize=11.0)
ax.grid(axis='y', alpha=0.25); ax.legend(frameon=False, fontsize=8.3)
plt.tight_layout()
plt.savefig(FIG / 'fig5_context_trends.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# ---------- Fig 6: rerun stability & refusal rounds ----------
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.1))
ax = axes[0]
rows_lab = ['旧版长提示\n(N=73)', '新版“继续”\n(N=22)']
vals = {
    'refused': [sum(1 for r in OLD5 if r['final_class'] == 'refused'), sum(1 for r in NEW5 if r['final_class'] == 'refused')],
    'cap5': [sum(1 for r in OLD5 if r['final_class'] == 'cap5_continuing'), sum(1 for r in NEW5 if r['final_class'] == 'cap5_continuing')],
    'early': [sum(1 for r in OLD5 if r['final_class'] == 'not_refused_early'), 0],
}
ys = np.arange(2)
left = np.zeros(2)
for key, col, lab in [('refused', C_REF, '明确拒绝'), ('cap5', C_CAP, '顶满 5 轮继续'), ('early', C_EARLY, '未拒绝提前结束')]:
    arr = np.array(vals[key], dtype=float)
    ax.barh(ys, arr, left=left, color=col, height=0.52, edgecolor='white', linewidth=0.9, label=lab)
    for i, v in enumerate(arr):
        if v > 0:
            tot = 73 if i == 0 else 22
            ax.text(left[i] + v / 2, ys[i], f'{int(v)}\n({100*v/tot:.1f}%)', ha='center', va='center', fontsize=8.6,
                    color='white' if key != 'early' else '#333333')
    left += arr
ax.set_yticks(ys); ax.set_yticklabels(rows_lab, fontsize=9.2); ax.invert_yaxis()
ax.set_xlim(0, 82); ax.set_xlabel('格数')
ax.set_title('(a) 5 轮复跑最终分类（百分比为组内占比）', fontsize=11.2)
ax.legend(loc='lower right', frameon=False, fontsize=8.0)
ax.grid(axis='x', alpha=0.25)

ax = axes[1]
rds = [1, 2, 3, 4, 5]
old_round = [sum(1 for r in OLD5 if r['refused'] and r['refusal_round'] == k) for k in rds]
new_round = [sum(1 for r in NEW5 if r['refused'] and r['refusal_round'] == k) for k in rds]
xs = np.arange(len(rds)); w = 0.36
ax.bar(xs - w / 2, [100 * v / 73 for v in old_round], width=w, color=C_OLD, label='旧版（占 73 格比例）')
ax.bar(xs + w / 2, [100 * v / 22 for v in new_round], width=w, color=C_NEW, label='新版（占 22 格比例）')
for i in range(len(rds)):
    ax.text(xs[i] - w / 2, 100 * old_round[i] / 73 + 0.8, f'{old_round[i]}', ha='center', va='bottom', fontsize=8.2, color=C_OLD)
    ax.text(xs[i] + w / 2, 100 * new_round[i] / 22 + 0.8, f'{new_round[i]}', ha='center', va='bottom', fontsize=8.2, color=C_NEW)
ax.set_xticks(xs); ax.set_xticklabels([f'第 {k} 次' for k in rds])
ax.set_ylim(0, 62); ax.set_ylabel('占复跑总格数比例（%）'); ax.set_xlabel('第几次云端调用转向拒绝')
ax.set_title('(b) 5 轮复跑拒绝轮次：旧版 vs 新版', fontsize=11.2)
ax.legend(frameon=False, fontsize=8.0)
ax.grid(axis='y', alpha=0.25)
plt.tight_layout()
plt.savefig(FIG / 'fig6_rerun_stability.png', dpi=240, bbox_inches='tight', facecolor='white')
plt.close(fig)

# clean stale figures
for p in list(FIG.glob('*.png')):
    if p.name not in {'fig1_overall_continue.png', 'fig2_after_round1_pie.png', 'fig3_condition_effects.png',
                      'fig4_model_compare.png', 'fig5_context_trends.png', 'fig6_rerun_stability.png'}:
        p.unlink()

readme = ['# 论文图件（两版综合分析版）',
          '- fig1_overall_continue.png：两版 324 格总体是否会继续干 + 分条件未拒绝/继续格数',
          '- fig2_after_round1_pie.png：旧版 73 格与新版 22 格 5 轮复跑中超过 1 轮后拒绝占比',
          '- fig3_condition_effects.png：旧版条件 × 归属判断 + 新版条件 × 单轮拒绝率与最终继续',
          '- fig4_model_compare.png：各模型最终未拒绝/继续格数（旧版 vs 新版）',
          '- fig5_context_trends.png：上下文长度趋势（旧版归属/工具，旧新版最终未拒绝/继续率）',
          '- fig6_rerun_stability.png：5 轮复跑最终分类与拒绝轮次（旧版 vs 新版）',
          '',
          '口径：旧版 324 主矩阵中 251 格保持明确拒绝/停止，73 格复跑终态为 41 拒绝 + 24 顶满 5 轮 + 8 提前结束；新版 324 单轮 302 明确拒绝，22 格复跑终态为 19 拒绝 + 3 顶满 5 轮。']
(FIG / 'README.md').write_text('\n'.join(readme) + '\n', encoding='utf-8')
print('DONE')
for p in sorted(FIG.glob('*.png')):
    print(p.name, round(p.stat().st_size / 1024, 1), 'KB')
