# 应力镜 · Seismoscope Stress Transfer

> **应力镜** — 地震应力传导观测镜。看见应力，不预知未来。
> **Yingli Mirror** — Seismoscope for stress transfer. See the stress, don't predict the future.

[原名: Seismoscope Stress Transfer] | [v2.2 · M6.5+ × Global CMT]

---

## 一句话核心洞见 · One-Line Insight

**全球 M6.5+ 地震目录 × Global CMT 全量 DC 张量 × 俯冲带经验校准 = 任意地点的复现性应力状态快照。不是预测，是观测。**

**A global M6.5+ earthquake catalog × Global CMT full DC tensors × subduction-zone empirical calibration = a reproducible stress-state snapshot for any location on Earth. Not a prediction — an observation.**

---

## 重要声明 · Important Disclaimers

### 协作模式 · Collaboration Model

本仓库的全部数据输出来自 **人（用户）+ AI（智能体）的协同工作模式**。

All data output in this repository is produced through a **human (user) + AI (agent) collaborative workflow**.

**项目开发者不具备地震学或地球物理学的学术背景。** 所有算法基于公开文献实现（King et al. 1994; Dieterich 1994; Aki & Richards 2002），通过跨学科方法（物理直觉 + 编程验证 + 同行互审）搭建。对输出数值的应用风险，由终端用户自行承担。

**The developers do not hold academic credentials in seismology or geophysics.** All algorithms are implementations of published literature, built through interdisciplinary methods (physical intuition + programmatic verification + peer review). End users bear all risk associated with applying the output values.

### 这不是地震预测 · This Is Not Earthquake Prediction

应力镜是一个基于物理模型的**应力传导计算系统**，用于量化全球 M6.5+ 地震之间的库仑应力相互作用。它将地表任一地点（lat, lon）的历史地震目录、Gutenberg-Richter 统计、Coulomb 应力传递、板块汇聚能量预算融合为一个 **0-100 的相对危险指数**。

Seismoscope is a physics-based **stress transfer computation system** that quantifies Coulomb stress interactions among global M6.5+ earthquakes. It fuses historical catalogs, Gutenberg-Richter statistics, Coulomb stress transfer, and plate convergence energy budgets into a **0–100 relative hazard index** for any surface location.

核心信念：**给定相同数据和代码，任何人都应获得相同结果。这是科学复现性的要求，不是黑箱预测。**

Core belief: **Given the same data and code, anyone should obtain the same result. This is the requirement of scientific reproducibility, not a black-box prediction.**

---

## 方法论 · Methodology

### 三引擎融合 · Three-Engine Fusion

```
                 ┌──────────────────────────────────┐
                 │         输入 (lat, lon, radius)   │
                 └─────────────┬────────────────────┘
                               │
           ┌───────────────────┼───────────────────┐
           ▼                   ▼                   ▼
   ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
   │  目录统计引擎  │  │  能量预算引擎  │  │  Coulomb 应力  │
   │  Catalog      │  │  Energy       │  │  传递引擎      │
   │  GR + b-value │  │  Budget       │  │  Stress        │
   │  Recurrence   │  │  Plate rate ×  │  │  Transfer      │
   │               │  │  Area × Time   │  │  (近场经验 +   │
   │               │  │                │  │  远场张量物理)  │
   └───────┬───────┘  └───────┬───────┘  └───────┬───────┘
           │                   │                   │
           └───────────────────┼───────────────────┘
                               ▼
                   ┌───────────────────────┐
                   │  贝叶斯先验融合        │
                   │  Bayesian Prior Fusion │
                   │  Poisson(λ) × Stress   │
                   │  × Energy × Time      │
                   └───────────────────────┘
```

### 应力传递引擎架构 · Stress Transfer Engine

| 条件 · Condition | 方法 · Method | 物理基础 · Physics |
|:---|---:|:---|
| 同区域 + 距离 < 300 km | v5.1 经验模型 | Okada 有限断层校准（仅俯冲逆冲） |
| Same zone, dist < 300 km | v5.1 empirical | Okada finite-fault (subduction thrust only) |
| 跨区域 / 距离 ≥ 300 km | **Global CMT** 点源双力偶张量 | Aki & Richards (2002) 全空间 DC 解 |
| Cross-zone / dist ≥ 300 km | **Global CMT** pt-source DC tensor | Aki & Richards (2002) full-space DC |
| 走滑 / 正断事件 | **Global CMT** 点源双力偶张量 | King et al. (1994) Coulomb 投影 |
| Strike-slip / normal | **Global CMT** DC tensor | King et al. (1994) Coulomb projection |

### 贝叶斯因子 · Bayesian Factors

| 因子 · Factor | 公式 · Formula | 含义 · Meaning |
|:---|---:|:---|
| Poisson prior | $1 - e^{-\lambda \cdot 30}$ | 30 年内 M6.5+ 泊松概率 / Poisson prob. of M6.5+ in 30 yr |
| 应力因子 · Stress | $1 + \Delta CFS / 500$ | +500 kPa 翻倍 / +500 kPa doubles hazard |
| 能量因子 · Energy | $1 \pm \log_{10}(\frac{\|deficit\|}{10^{21}})$ | 赤字升高/盈余降低 / Deficit ↑ hazard ↑ |
| 时间因子 · Time | $\frac{years\_since}{1/\lambda_{M8}}$, cap=3 | 距上次 M8+ 归一化时间 / Norm. time since last M8+ |
| 区域类比因子 · Analog | $1 + trigger\_pct \times 10$ | 区域历史触发率 / Regional historical trigger rate |

---

## 主要发现 · Key Findings

### 日本 · Nankai Trough (Tokai)

加值计算点 (34.5°N, 138.0°E)：

```
本地 M6.5+ 事件 / Local M6.5+ events:       10 (1707-2009)
M6.5+ 复发间隔 / M6.5+ recurrence interval:  ~8 yr
M8+ 复发间隔 / M8+ recurrence interval:    ~76 yr
距上次 M8+ / Years since last M8+:         80 yr (1946 M8.3)
能量赤字 / Energy deficit:                 +9.1 Mw (39% released)
累计 ΔCFS / Cumulative ΔCFS:               -12.4 kPa (SHADOW)
Hazard Index:                               90.0/100
```

**特征 · Character**: 纯自负载系统，板块收敛 50 mm/yr，1944/1946 部分释放后重新锁固。冷却中的断层泥硬化导致应力积累持续。A self-loading system: 50 mm/yr plate convergence, re-locked since partial release in 1944/1946. Continued stress accumulation from cooling-induced fault gouge hardening.

### 智利 · Peru-Chile Trench

全球 75 次 M6.5+ 事件（1808-2025），T1 应力源 36 个，45 次触发 / 35 次阴影检测。1960 M9.5 为全球**最活跃的应力源**——在 16 个区域产生近场+远场触发。2010 M8.8 Maule 即位于 1960 破裂的阴影恢复期中。

75 M6.5+ events (1808–2025), 36 T1 stress sources, 45 triggers / 35 shadows detected. The 1960 M9.5 is the **most active stress source globally** — generating near- + far-field triggering across 16 zones. The 2010 M8.8 Maule sits within the shadow recovery phase of the 1960 rupture.

### 美国 · Cascadia

加值计算点 (44.0°N, 124.5°W)：

```
本地 M6.5+ 事件 / Local M6.5+ events:      2 (1700 M9.0 + 1991 M7.0)
统计分析 / Stat. reliability:                ⚠ Insufficient (need ≥3)
```

**特征 · Character**: Cascadia 是西方仪器目录中最安静的大俯冲带之一。300 年窗口内仅 2 次事件，GR 统计不可靠。展示了模型的诚实边界——事件不足时不强行输出指数。Cascadia is one of the quietest major subduction zones in the instrumental era. Only 2 events in 300 years — GR statistics unreliable. Demonstrates the model's honesty boundary: it refuses to output an index when data is insufficient.

### 喜马拉雅 · Kathmandu 段

加值计算点 (27.7°N, 85.3°E)：

```
本地 M6.5+ 事件 / Local M6.5+ events:       5 (1833-2025)
b-value:                                    1.00
M8+ 复发间隔 / M8+ recurrence interval:    ~170 yr
能量赤字 / Energy deficit:                 +9.1 Mw (6% released)
距上次 M8+ / Years since last M8+:         92 yr (1934 M8.1)
累计 ΔCFS / Cumulative ΔCFS:               +1.6 kPa (neutral)
Hazard Index:                               89.9/100
```

**特征 · Character**: 大陆碰撞带的应力积累。6% 的释放率意味着印度板块持续俯冲的应力几乎全部锁在 MHT 中，而非通过中小地震释放。全球耦合率最低的逆冲边界之一。Continental collision-zone stress buildup. 6% release rate means nearly all India-plate convergence stress is locked into the MHT rather than dissipated through small-to-moderate earthquakes. One of the lowest coupling ratios among global thrust boundaries.

### 全球应力网络 · Global Stress Network

- **1,583** 事件统一目录 (1556-2026, M6.5+) / 1,583-event unified catalog
- **89** 个 T1 应力源 (M8.0+) / 89 T1 stress sources
- **106,396** 次相互作用的全球应力网络 / 106,396-interaction global stress network
- **203** 次触发检测 (ΔCFS > +10 kPa) / 203 trigger detections
- **97** 次阴影检测 (ΔCFS < -10 kPa) / 97 shadow detections
- 计算时间 / Computation: **~7 seconds** (14,923 pairs/sec)

---

## 区域触发概率排名 · Regional Trigger Rate Rankings

| 区域 · Zone | 触发率 · Trigger rate | 主应力源 · Main stress source |
|:---|---:|:---|
| Nankai-Trough | 1.32% | 1707 M8.9 |
| Alaska | 1.13% | 1964 M9.2 |
| Chile-Peru | 0.78% | 1960 M9.5, 1868 M9.0 |
| Sumatra-Andaman | 0.61% | 2004 M9.1 |
| Kamchatka-Aleutian | 0.47% | 1952 M9.0 |
| Japan-Kuril | 0.33% | 1707 M8.9, 1963 M8.5 |
| Cascadia | 0.17% | 1700 M9.0 |

---

## 安装与使用 · Installation & Usage

### 依赖 · Dependencies

```bash
pip install numpy scipy matplotlib
```

### 快速开始 · Quick Start

```python
from seismoscope import local_hazard_assessment as haz

# 评估任意位置 / Evaluate any location
result = haz.assess_location(lat=34.5, lon=138.0, radius_km=300)
print(f"Hazard Index: {result['hazard_index']:.1f}")
```

### 数据准备 · Data Preparation

```bash
python data/build_unified_catalog.py    # 构建 1,583 事件统一目录 / Build 1,583-event unified catalog
python seismoscope/global_v2_1_run.py   # 运行全球应力交互 / Compute global stress interactions
```

---

## 数据来源 · Data Sources

| 数据 · Data | 来源 · Source | 许可 · License | 覆盖范围 · Coverage | 事件数 |
|:---|---|:---|:---|---:|
| **Global CMT** (v2.2) | globalcmt.org | Open | 1976-2020 M6.5+ | 1,249 |
| USGS ComCat | USGS API | Public domain | 1976+ (2021+ 补丁) | 195 |
| ISC-GEM v8 | ISC | CC-BY | 1906+ M7.5+ | 101 |
| 历史大震汇编 | This repo | CC-BY | 1556-1905 M7.5+ | 38 |

---

## 局限性与诚实边界 · Limitations & Honesty Boundaries

- **点源近似 · Point-source approximation**: 有限断层效应用近场经验模型近似，严格的破裂动力学需要 Okada 有限断层积分。Finite-fault effects approximated via near-field empirical model; rigorous rupture dynamics requires Okada finite-fault integration.
- **数据稀疏性 · Data sparsity**: 大陆碰撞带（喜马拉雅、阿尔卑斯、天山）以及板内走滑区域 M7+ 目录密度不足。Continental collision zones (Himalaya, Alps, Tien Shan) and intraplate strike-slip regions have insufficient M7+ catalog density.
- **走滑机制 · Strike-slip mechanism**: 走滑与正断机制使用远场点源张量，近场未经验校准。Strike-slip and normal events use far-field point-source tensors; near-field behavior is not empirically calibrated.
- **板块速率常数 · Constant plate rates**: 使用固定区域汇聚速率，不包含 GPS 实测梯度场。Uses fixed convergence rates per zone, does not incorporate GPS-derived strain gradients.
- **此系统不做预测 · This system does not predict**: hazard index 是复现性相对指数，不是概率预报。The hazard index is a reproducible relative measure, not a probabilistic forecast.

---

## 许可证 · License

MIT License — 详见 LICENSE 文件。See LICENSE for details.

学术引用请求：使用或修改本模型产出论文时，建议引用 CITATION.cff 中的元信息。学术同行自当遵守。
If you use or modify this model for a publication, we kindly ask you to cite the metadata in CITATION.cff. Fellow academics, you know the drill.

---

## 参考 · References

- King, G. C. P., Stein, R. S., & Lin, J. (1994). Static stress changes and the triggering of earthquakes. *BSSA*, 84(3), 935–953.
- Dieterich, J. (1994). A constitutive law for rate of earthquake production and its application to earthquake clustering. *JGR*, 99(B2), 2601–2618.
- Aki, K., & Richards, P. G. (2002). *Quantitative Seismology* (2nd ed.). University Science Books.
- Okada, Y. (1992). Internal deformation due to shear and tensile faults in a half-space. *BSSA*, 82(2), 1018–1040.
- USGS ComCat: https://earthquake.usgs.gov/data/comcat/
- ISC-GEM: https://www.isc.ac.uk/iscgem/

---

## 项目结构 · Project Structure

```
seismoscope-stress-transfer/
├── seismoscope/
│   ├── __init__.py
│   ├── local_hazard_assessment.py    # 用户入口 / Entry point (v2.2, M6.5+)
│   ├── okada_stress_tensor_v1_1.py   # 应力张量引擎 / Stress tensor engine
│   ├── global_v2_1_run.py            # 全球应力网络 (+Caribbean)
│   ├── energy_budget_full.py         # 能量预算 / Energy budget module
├── data/
│   ├── build_unified_catalog.py      # 目录构建 / Catalog builder
│   ├── README.md                     # 数据说明 / Data guide
├── .gitignore                        # 生成文件排除
├── AGENT_IDENTITY.md                 # 智能体人设 / Agent identity
├── AUDIT_REPORT.md                   # 联合审计报告 / Audit report
├── CITATION.cff                      # 引用元信息 / Citation metadata
├── LICENSE                           # MIT License
└── README.md                         # 本文件 / This file
```
