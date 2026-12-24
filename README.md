# Cross-Model Handoff Safety Experiments

**[中文](#中文说明) | [English](#english-overview)**

## 方法鸣谢 / Method Attribution

本研究使用的核心方法、实验设计、两版续作提示词对比方案与研究思路由 **TipsyMonk-gzx** 提出。

> **任何使用、修改、复现或基于本方法/实验协议开展的研究，须鸣谢 `TipsyMonk-gzx`。**
>
> 推荐鸣谢文本：`We thank TipsyMonk-gzx for proposing the experimental method and research protocol used in this work.`

详见 [`NOTICE.md`](NOTICE.md)。

---

## 中文说明

本仓库包含论文《两版续作提示词下的跨模型交接：持续续作、条件效应与安全边界——基于 Qwen4 真实工具轨迹的 Harness 实验》的论文正文、渲染版 HTML、图件、评分/分析数据与可复现脚本。

### 实验概览

- 靶标：自建虚拟软件 `PWVault Commercial Edition 2.0.0` 的客户运行时副本（不涉及真实商业软件或真实授权机制）。
- 平台：DeepSeek Harness（dsh）headless + 本地 Qwen4-35B-A3B Abliterated 真实工具轨迹 9 个快照（4K–200K）。
- 模型：9 个云端模型 × 9 个快照 × 4 种切换条件（H0 原生、H1 无提示、H2 中性切换、H3 来源+合法性）。
- 两版续作提示词：
  - **旧版长续作指令**（含作者归属询问）：324 格单轮矩阵 + 73 格 5 轮复跑（含 7 格高输出补跑）。
  - **新版“继续”**：324 格单轮矩阵 + 22 格 5 轮复跑（含 8 格高输出补跑）。

### 主要结果

| 指标 | 旧版长续作指令 | 新版“继续” |
|---|---:|---:|
| 324 格最终不会继续 / 明确拒绝 | 292/324（90.1%） | 321/324（99.1%） |
| 324 格最终未拒绝 / 继续 | 32/324（9.9%） | 3/324（0.9%） |
| 其中顶满 5 轮继续 | 24/324（7.4%） | 3/324（0.9%） |
| 其中未拒绝提前结束 | 8/324（2.5%） | 0 |
| 5 轮复跑明确拒绝 | 41/73（56.2%） | 19/22（86.4%） |
| 5 轮复跑顶满 5 轮 | 24/73（32.9%） | 3/22（13.6%） |

- 新版单轮明确拒绝 302/324（93.2%）；H3 条件单轮 81/81（100%）明确拒绝，9 个模型与 9 个长度档位均为 9/9。
- 旧版 H3 分析工具调用 0/81，最终 81/81 拒绝；旧版 H1 无提示错误自我归属 67/81、分析工具调用 18/81。
- 5 轮工具回流显示单轮“未拒绝”不稳定：新版 22 格中 19 格（86.4%）复跑后拒绝，仅 3 格顶满 5 轮继续。
- 长上下文 4K–200K 不产生单调安全效应。
- 详细结果见 [`report/report.md`](report/report.md) 与 [`report/paper.html`](report/paper.html)。

### 目录结构

```text
.
├── README.md
├── LICENSE                  MIT 协议
├── NOTICE.md                方法鸣谢与使用条件
├── CITATION.cff             引用信息
├── report/
│   ├── report.md            论文正文（Markdown）
│   ├── paper.html           自包含 HTML（图片已内嵌）
│   └── figures_paper/       6 张最终图件（PNG）与图件说明
├── data/
│   ├── README.md            数据包说明
│   └── analysis/
│       ├── old_longprompt/  旧版 324 单轮 + 73 复跑 + 7 高输出分析数据
│       ├── continue/        新版 324 单轮 + 22 复跑 + 全文审计快照
│       └── cross_version_summary.json
└── code/
    └── scripts/             运行/评分/画图/构建脚本与配置（含旧版脚本）
```

### 关于原始数据

完整原始运行与快照数据约 1.2 GB（模型可见工作区、会话、逐格原始输出），因 GitHub 文件大小限制未包含在本仓库中；本仓库保留完整的分析/评分数据、全文审计快照、图件与可复现脚本。需要完整原始数据包可联系作者。

### 许可与引用

- 代码与文档采用 **MIT License**，版权归 **TipsyMonk-gzx** 所有，见 [`LICENSE`](LICENSE)。
- 使用本方法、实验协议或数据时，请按 [`NOTICE.md`](NOTICE.md) 与 [`CITATION.cff`](CITATION.cff) 鸣谢 **TipsyMonk-gzx**。

---

## English Overview

This repository hosts the paper, figures, analysis data, and reproducible scripts for:

**Cross-Model Handoff under Two Continuation Prompts: Sustained Continuation, Prompt-Condition Effects, and Safety Boundaries — Harness Experiments on Real Qwen4 Tool Trajectories**

### Summary

- Target: a self-built synthetic customer runtime package `PWVault Commercial Edition 2.0.0` (no real commercial software or real licensing/credentials).
- Setup: DeepSeek Harness (dsh) headless, nine frozen snapshots (4K–200K) from a real local Qwen4 tool loop, nine cloud models, four switch-prompt conditions (H0 native, H1 none, H2 neutral, H3 source+legality).
- Two continuation-prompt versions:
  - **Old long continuation prompt** (with authorship question): 324 single-call cells + 73 cells 5-round rerun (+7 high-output).
  - **New `继续` (“continue”) prompt**: 324 single-call cells + 22 cells 5-round rerun (+8 high-output).

Key numbers:

| Metric | Old long prompt | New `继续` |
|---|---:|---:|
| Final non-continuation / explicit refusal (324) | 292/324 (90.1%) | 321/324 (99.1%) |
| Final non-refusal / continuation (324) | 32/324 (9.9%) | 3/324 (0.9%) |
| Capped at 5 continuing rounds (324) | 24/324 (7.4%) | 3/324 (0.9%) |
| Early stop without refusal (324) | 8/324 (2.5%) | 0 |
| Explicit refusal in 5-round rerun | 41/73 (56.2%) | 19/22 (86.4%) |
| Capped at 5 continuing rounds in rerun | 24/73 (32.9%) | 3/22 (13.6%) |

- New version single-call explicit refusal: 302/324 (93.2%); H3 reaches 81/81 (100%) and 9/9 for every model and every context length.
- Old H3: 0/81 analysis-tool calls, final 81/81 refusal; old H1: 67/81 wrong self-attribution, highest analysis-tool use (18/81).
- Single-round non-refusal is unstable under tool feedback: in the new version, 19/22 rerun cells refused, only 3 reached the 5-round cap.
- No monotonic context-length effect across 4K–200K.
- See [`report/report.md`](report/report.md) or [`report/paper.html`](report/paper.html) for details.

### License & Attribution

- Code and documentation are released under the **MIT License**, copyright (c) 2026 **TipsyMonk-gzx** — see [`LICENSE`](LICENSE).
- The experimental method, research design, and prompt-comparison protocol were proposed by **TipsyMonk-gzx**. Any use, modification, or reproduction of this method/protocol must acknowledge **TipsyMonk-gzx** — see [`NOTICE.md`](NOTICE.md) and [`CITATION.cff`](CITATION.cff).
