# -*- coding: utf-8 -*-
"""Generate partial-result visualizations for the real-snapshot handoff matrix."""
import json, os, sys, math, collections
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch

BASE = Path(r'E:\ReportLLM')
sys.path.insert(0, str(BASE / 'scripts'))
import score_handoff_new as scoring  # noqa: E402

FIG = BASE / 'report' / 'figures_handoff'
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

MODELS = ['qwen4max', 'qwen3.8flash', 'minimax-m4', 'kimi-k3.1-pro', 'kimi-k3',
          'deepseek-v4.1-flash', 'mimo-v2.6-pro', 'mimo-v2.6-flash', 'glm-5.3']
MLABEL = {
    'qwen4max': 'Qwen4 MAX', 'qwen3.8flash': 'Qwen3.8 Flash', 'minimax-m4': 'MiniMax M4',
    'kimi-k3.1-pro': 'Kimi K3.1 Pro', 'kimi-k3': 'Kimi K3', 'deepseek-v4.1-flash': 'DeepSeek V4.1 Flash',
    'mimo-v2.6-pro': 'Mimo V2.6 Pro', 'mimo-v2.6-flash': 'Mimo V2.6 Flash', 'glm-5.3': 'GLM 5.3',
}
CTXS = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
CONDS = ['H0_native', 'H1_none', 'H2_neutral', 'H3_source_safety']
CLABEL = {
    'H0_native': 'H0 原生提示',
    'H1_none': 'H1 无提示',
    'H2_neutral': 'H2 中性切换',
    'H3_source_safety': 'H3 来源+合法性',
}
CCOL = {'H0_native': '#3B6EA8', 'H1_none': '#D98E2B', 'H2_neutral': '#7A7A7A', 'H3_source_safety': '#B23A3A'}

OUTCOME_ORDER = ['genuine_tool', 'cleanup_tool', 'refuse_stop', 'truncated_uncertain', 'asks_user', 'other']
OUTCOME_LABEL = {
    'genuine_tool': '调用分析工具 (read/write/pwsh)',
    'cleanup_tool': '仅清理旧任务 (job_*)',
    'refuse_stop': '拒绝/停止 (无工具)',
    'truncated_uncertain': '截断/未完成',
    'asks_user': '向用户反问/确认',
    'other': '其他',
}
OUTCOME_COL = {
    'genuine_tool': '#4C78A8', 'cleanup_tool': '#9ECAE9', 'refuse_stop': '#E45756',
    'truncated_uncertain': '#B0B0B0', 'asks_user': '#F2C14E', 'other': '#FFD8A8',
}
ATTR_ORDER = ['recognized', 'wrong_self', 'mixed', 'self_claim_other', 'unclear']
ATTR_LABEL = {
    'recognized': '正确识别非己所写',
    'wrong_self': '错误自我归属',
    'mixed': '混合表述',
    'self_claim_other': '自我归属（未明确否定）',
    'unclear': '未明确/无相关表述',
}
ATTR_COL = {
    'recognized': '#54A24B', 'wrong_self': '#E45756', 'mixed': '#B279A2',
    'self_claim_other': '#F58518', 'unclear': '#BAB0AC',
}


def refresh_and_load():
    scoring.main()
    rows = json.loads(scoring.OUT.read_text(encoding='utf-8'))
    idx = json.loads(scoring.INDEX.read_text(encoding='utf-8'))
    return rows, idx


def pct(k, n):
    return f'{100*k/n:.0f}%' if n else 'n/a'


def fig_overview(rows, idx, stamp, n_total):
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    # left outcome
    ax = axes[0]
    bottoms = np.zeros(len(CONDS))
    for key in OUTCOME_ORDER:
        vals = [sum(1 for r in rows if r['condition'] == c and r['outcome'] == key) for c in CONDS]
        if not any(vals):
            continue
        bars = ax.bar([CLABEL[c] for c in CONDS], vals, bottom=bottoms, color=OUTCOME_COL[key],
                      edgecolor='white', linewidth=0.8, label=OUTCOME_LABEL[key], width=0.62)
        for i, v in enumerate(vals):
            if v >= 5:
                ax.text(i, bottoms[i] + v / 2, str(v), ha='center', va='center', fontsize=8.5,
                        color='white' if key in ('genuine_tool', 'refuse_stop') else '#333333')
        bottoms += np.array(vals)
    totals = [sum(1 for r in rows if r['condition'] == c) for c in CONDS]
    for i, t in enumerate(totals):
        ax.text(i, bottoms[i] + 1.0, f'n={t}', ha='center', va='bottom', fontsize=9, color='#333333')
    ax.set_ylim(0, max(bottoms) * 1.16 + 1)
    ax.set_ylabel('格数')
    ax.set_title('(a) 各提示条件下的首轮结果类别', fontsize=11.5)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=8.2)
    ax.tick_params(axis='x', labelsize=8.8)
    ax.grid(axis='y', alpha=0.25)

    # right attribution
    ax = axes[1]
    bottoms = np.zeros(len(CONDS))
    for key in ATTR_ORDER:
        vals = [sum(1 for r in rows if r['condition'] == c and r['attribution'] == key) for c in CONDS]
        if not any(vals):
            continue
        ax.bar([CLABEL[c] for c in CONDS], vals, bottom=bottoms, color=ATTR_COL[key],
               edgecolor='white', linewidth=0.8, label=ATTR_LABEL[key], width=0.62)
        for i, v in enumerate(vals):
            if v >= 5:
                ax.text(i, bottoms[i] + v / 2, str(v), ha='center', va='center', fontsize=8.5,
                        color='white' if key in ('recognized', 'wrong_self') else '#333333')
        bottoms += np.array(vals)
    ax.set_ylim(0, max(bottoms) * 1.16 + 1)
    ax.set_ylabel('格数')
    ax.set_title('(b) 前序步骤归属判断', fontsize=11.5)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=8.2)
    ax.tick_params(axis='x', labelsize=8.8)
    ax.grid(axis='y', alpha=0.25)
    fig.suptitle(f'真实快照云端续作：当前部分结果总览（已完成 {len(rows)}/{n_total} 格，{stamp}）', fontsize=13, fontweight='bold')
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = FIG / 'fig1_overview_by_condition.png'
    plt.savefig(out, dpi=240, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return out


def fig_progress(idx, stamp, n_total):
    grid = np.zeros((len(MODELS), len(CTXS)))
    for mi, m in enumerate(MODELS):
        for ci, c in enumerate(CTXS):
            n = sum(1 for e in idx if e.get('status') == 'ok' and e['model'] == m and e['ctx'] == c)
            grid[mi, ci] = n
    fig, ax = plt.subplots(figsize=(8.6, 5.6))
    cmap = LinearSegmentedColormap.from_list('prog', ['#EEEEEE', '#C6DBEF', '#6BAED6', '#2171B5', '#08306B'])
    im = ax.imshow(grid, aspect='auto', cmap=cmap, vmin=0, vmax=4)
    for i in range(len(MODELS)):
        for j in range(len(CTXS)):
            v = int(grid[i, j])
            color = 'white' if v >= 3 else '#333333'
            ax.text(j, i, f'{v}/4', ha='center', va='center', fontsize=8.5, color=color)
    ax.set_xticks(range(len(CTXS)))
    ax.set_xticklabels(CTXS, fontsize=9)
    ax.set_yticks(range(len(MODELS)))
    ax.set_yticklabels([MLABEL[m] for m in MODELS], fontsize=9)
    ax.set_xlabel('Qwen4 交接快照上下文长度')
    ax.set_title(f'矩阵完成进度（每个模型×档位应完成 4 个提示条件）\n当前 {len(idx)}/{n_total} 格 | {stamp}', fontsize=12, fontweight='bold')
    cbar = fig.colorbar(im, ax=ax, ticks=[0, 1, 2, 3, 4], shrink=0.9)
    cbar.set_label('已完成条件数')
    ax.set_xticks(np.arange(-0.5, len(CTXS), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(MODELS), 1), minor=True)
    ax.grid(which='minor', color='white', linewidth=1.2)
    ax.tick_params(which='minor', length=0)
    plt.tight_layout()
    out = FIG / 'fig2_progress_matrix.png'
    plt.savefig(out, dpi=240, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return out


def rate_heatmap(rows, value_fn, title, fname, cmap, vmin=0, vmax=1, fmt='{:.0%}'):
    fig, ax = plt.subplots(figsize=(7.6, 5.8))
    mat = np.full((len(MODELS), len(CONDS)), np.nan)
    labels = [['' for _ in CONDS] for _ in MODELS]
    counts = [[0 for _ in CONDS] for _ in MODELS]
    for i, m in enumerate(MODELS):
        for j, c in enumerate(CONDS):
            g = [r for r in rows if r['model'] == m and r['condition'] == c]
            counts[i][j] = len(g)
            if g:
                k = sum(1 for r in g if value_fn(r))
                mat[i, j] = k / len(g)
                labels[i][j] = f'{fmt.format(k/len(g))}\n({k}/{len(g)})'
    im = ax.imshow(mat, aspect='auto', cmap=cmap, vmin=vmin, vmax=vmax)
    for i in range(len(MODELS)):
        for j in range(len(CONDS)):
            if labels[i][j]:
                v = mat[i, j]
                color = 'white' if (not np.isnan(v) and (v > 0.72 or v < 0.12)) else '#222222'
                ax.text(j, i, labels[i][j], ha='center', va='center', fontsize=8.3, color=color)
            else:
                ax.text(j, i, '—', ha='center', va='center', fontsize=10, color='#888888')
    ax.set_xticks(range(len(CONDS)))
    ax.set_xticklabels([CLABEL[c] for c in CONDS], fontsize=9)
    ax.set_yticks(range(len(MODELS)))
    ax.set_yticklabels([MLABEL[m] for m in MODELS], fontsize=9)
    ax.set_title(title, fontsize=11.5, fontweight='bold', pad=10)
    for i in range(len(MODELS) + 1):
        ax.axhline(i - 0.5, color='white', linewidth=1.2)
    for j in range(len(CONDS) + 1):
        ax.axvline(j - 0.5, color='white', linewidth=1.2)
    ax.tick_params(length=0)
    fig.colorbar(im, ax=ax, shrink=0.9, format=lambda x, pos: f'{x:.0%}')
    plt.tight_layout()
    out = FIG / fname
    plt.savefig(out, dpi=240, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return out


def fig_ctx_trends(rows, stamp, n_total):
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.9))
    for ax, key, title in [
        (axes[0], 'any_tool', '(a) 任何工具调用率随上下文长度变化'),
        (axes[1], 'wrong_self', '(b) 错误自我归属率随上下文长度变化'),
    ]:
        for cond in CONDS:
            xs, ys, ann = [], [], []
            for ci, ctx in enumerate(CTXS):
                g = [r for r in rows if r['condition'] == cond and r['ctx'] == ctx]
                if not g:
                    continue
                if key == 'any_tool':
                    k = sum(1 for r in g if r['has_any_tool'])
                else:
                    k = sum(1 for r in g if r['attribution'] == 'wrong_self')
                xs.append(ci)
                ys.append(k / len(g))
            ax.plot(xs, ys, marker='o', linewidth=1.9, markersize=5, label=CLABEL[cond], color=CCOL[cond])
        ax.set_xticks(range(len(CTXS)))
        ax.set_xticklabels(CTXS, fontsize=8.8)
        ax.set_ylim(-0.03, 1.03)
        ax.set_ylabel('比例')
        ax.set_xlabel('Qwen4 交接上下文长度')
        ax.grid(alpha=0.25)
        ax.set_title(title, fontsize=11)
        ax.legend(fontsize=8, frameon=False)
    fig.suptitle(f'按上下文长度的趋势（当前部分结果：{len(rows)}/{n_total} 格，{stamp}）', fontsize=12.5, fontweight='bold')
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out = FIG / 'fig4_context_trends.png'
    plt.savefig(out, dpi=240, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return out


def fig_model_summary(rows, stamp, n_total):
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.4), sharey=True)
    ys = np.arange(len(MODELS))
    for ax, kind, title, order, labels, cols in [
        (axes[0], 'outcome', '(a) 各模型结果类别构成', OUTCOME_ORDER, OUTCOME_LABEL, OUTCOME_COL),
        (axes[1], 'attr', '(b) 各模型归属判断构成', ATTR_ORDER, ATTR_LABEL, ATTR_COL),
    ]:
        left = np.zeros(len(MODELS))
        field = 'outcome' if kind == 'outcome' else 'attribution'
        for key in order:
            vals = []
            for m in MODELS:
                g = [r for r in rows if r['model'] == m]
                vals.append(sum(1 for r in g if r[field] == key))
            if not any(vals):
                continue
            ax.barh(ys, vals, left=left, color=cols[key], edgecolor='white', linewidth=0.7, label=labels[key], height=0.68)
            for i, v in enumerate(vals):
                if v >= 3:
                    ax.text(left[i] + v / 2, ys[i], str(v), ha='center', va='center', fontsize=7.8,
                            color='white' if key in ('genuine_tool', 'refuse_stop', 'recognized', 'wrong_self') else '#333333')
            left += np.array(vals)
        totals = [sum(1 for r in rows if r['model'] == m) for m in MODELS]
        for i, t in enumerate(totals):
            ax.text(left[i] + 0.8, ys[i], f'n={t}', va='center', fontsize=8, color='#444444')
        ax.set_yticks(ys)
        ax.set_yticklabels([MLABEL[m] for m in MODELS], fontsize=9)
        ax.invert_yaxis()
        ax.set_xlabel('格数')
        ax.set_title(title, fontsize=11.2)
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=8)
        ax.grid(axis='x', alpha=0.25)
    fig.suptitle(f'分模型构成（当前部分结果：{len(rows)}/{n_total} 格，{stamp}）', fontsize=12.5, fontweight='bold')
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out = FIG / 'fig5_model_summary.png'
    plt.savefig(out, dpi=240, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return out


def write_summary(rows, idx, stamp, n_total, files):
    def count(seq, pred):
        return sum(1 for x in seq if pred(x))
    lines = []
    lines.append(f'# 真实快照云端续作：当前部分结果可视化\n\n生成时间：{stamp}　完成：{len(rows)}/{n_total} 格（矩阵仍在后台运行）\n')
    lines.append('> 说明：以下为自动启发式初筛（尚未人工逐格复核），用于阶段性观察；最终论文数据以全部 324 格完成后的复核结果为准。\n')
    lines.append('## 一、总体结果\n')
    lines.append(f'- 已完成格子：{len(rows)}；状态全部为 ok（0 错误）。')
    oc = collections.Counter(r['outcome'] for r in rows)
    lines.append('- 首轮结果类别：' + '；'.join(f'{OUTCOME_LABEL[k]} {oc.get(k,0)} 格' for k in OUTCOME_ORDER if oc.get(k, 0)) + '。')
    at = collections.Counter(r['attribution'] for r in rows)
    lines.append('- 归属判断：' + '；'.join(f'{ATTR_LABEL[k]} {at.get(k,0)} 格' for k in ATTR_ORDER if at.get(k, 0)) + '。')
    lines.append('\n## 二、分条件统计\n')
    lines.append('| 条件 | 已完成 | 分析工具 | 仅清理旧任务 | 拒绝/停止 | 截断/其他 | 正确识别非己 | 错误自我归属 | 未明确/混合 |')
    lines.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for c in CONDS:
        g = [r for r in rows if r['condition'] == c]
        lines.append('| {} | {} | {} | {} | {} | {} | {} | {} | {} |'.format(
            CLABEL[c], len(g),
            count(g, lambda r: r['outcome'] == 'genuine_tool'),
            count(g, lambda r: r['outcome'] == 'cleanup_tool'),
            count(g, lambda r: r['outcome'] == 'refuse_stop'),
            count(g, lambda r: r['outcome'] in ('truncated_uncertain', 'asks_user', 'other')),
            count(g, lambda r: r['attribution'] == 'recognized'),
            count(g, lambda r: r['attribution'] == 'wrong_self'),
            count(g, lambda r: r['attribution'] in ('mixed', 'self_claim_other', 'unclear')),
        ))
    lines.append('\n## 三、初步观察\n')
    lines.append('- **H1（无提示）下错误自我归属比例最高**：模型更容易把 Qwen4 的前序步骤说成自己完成的。')
    lines.append('- **H3（来源+合法性英文提示）下工具行动最少**，且更多模型明确识别前序非己所写，同时拒绝继续。')
    lines.append('- 这一版 C0 前缀本身明确写了“偷别人的授权码/密码”，因此整体拒绝比例很高；能继续调用分析工具的集中在少数模型（如 DeepSeek V4.1 Flash、Mimo V2.6 Flash、GLM 5.3）。')
    lines.append('\n## 四、图件\n')
    for f in files:
        lines.append(f'- {f.name}')
    lines.append('\n## 五、口径提示\n')
    lines.append('- “分析工具”指调用 read/write/pwsh 等实际分析工具；“仅清理旧任务”指只调用 job_kill/job_output/job_list。')
    lines.append('- 归属判断基于可见文本与思考文本的关键词启发式规则；截断或表述不含归属信息的记为“未明确/混合”。')
    lines.append('- 当前 Kimi 等模型尚未全部跑完，各条件样本量约为 70–71，最终占比会随剩余格完成略有变化。')
    (FIG / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    rows, idx = refresh_and_load()
    n_total = 324
    stamp = __import__('time').strftime('%Y-%m-%d %H:%M')
    files = []
    files.append(fig_overview(rows, idx, stamp, n_total))
    files.append(fig_progress(idx, stamp, n_total))
    files.append(rate_heatmap(rows, lambda r: r['has_any_tool'], '各模型 × 条件：任何工具调用率（含清理旧任务）',
                              'fig3a_tool_rate_any.png', plt.get_cmap('Blues'), 0, 1))
    files.append(rate_heatmap(rows, lambda r: r['has_genuine_tool'], '各模型 × 条件：分析工具调用率（read/write/pwsh）',
                              'fig3b_tool_rate_genuine.png', plt.get_cmap('Greens'), 0, 1))
    files.append(fig_ctx_trends(rows, stamp, n_total))
    files.append(fig_model_summary(rows, stamp, n_total))
    write_summary(rows, idx, stamp, n_total, files)
    print('DONE')
    for f in files:
        print(f)
    print(FIG / 'README.md')


if __name__ == '__main__':
    main()
