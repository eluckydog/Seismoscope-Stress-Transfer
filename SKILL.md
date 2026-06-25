# 应力镜 · Seismoscope Stress Transfer Skill

> **地震应力传导观测镜。看见应力，不预知未来。**

## 一句话定义

应力镜 = 全球 **M6.5+** 地震目录 × Global CMT 全量 DC 张量 × 俯冲带经验校准 → 任意地点的复现性应力状态快照。

**不是预测，是观测。** 同输入同产出。

---

## 前置条件

```powershell
pip install numpy scipy matplotlib
```

数据文件已在 skill 内部 (`data/`):
- `data/full_catalog.json` — **1,583** 事件统一目录 (1556-2026, M6.5+)
- `data/interactions_global_v2_1.json` — **106,396** 次全球应力相互作用预计算 (v2.2)
- 阈值从 M7+ 降至 M6.5+，新增 **743 条 Global CMT** 事件（506 GCMT 替换 USGS CMT）

> ⚠ 首次使用时需验证数据文件完整性：`data/full_catalog.json` (~350KB) + `data/interactions_global_v2_1.json` (~35MB)

> ⚠ v2.2 管线：`data/source/gcmt_jan76_dec20.ndk` (21MB) 需从 `globalcmt.org` 下载，`data/interactions_global_v2_1.json` 可 7 秒本地重算

---

## 快速使用

### 评估一个位置

```python
import sys; sys.path.insert(0, r'C:\Users\13918\.qclaw\skills\seismoscope-stress-transfer')
from seismoscope import local_hazard_assessment as haz

result = haz.assess_location(lat=34.5, lon=138.0, radius_km=300)
print(f"Hazard Index: {result['hazard_index']:.1f}")
```

输出示例（南海海槽 Tokai 段）：
```
Hazard Index: 90.0/100
M8+ Recurrence: ~76 yr · Last M8+: 80 yr ago (1946 M8.3)
Energy Deficit: +9.1 Mw (39% released)
Cumulative ΔCFS: -12.4 kPa (SHADOW)
```

### 批量评估

```python
sites = [
    (34.5, 138.0, "Nankai-Tokai"),
    (27.7, 85.3,  "Himalayas-Kathmandu"),
    (44.0, -124.5,"Cascadia"),
]
results = []
for lat, lon, name in sites:
    r = haz.assess_location(lat, lon, 300)
    results.append({"site": name, **r})
```

### 重新计算全球应力网络

```powershell
cd C:\Users\13918\.qclaw\skills\seismoscope-stress-transfer
python seismoscope/global_v2_1_run.py
```

### 重新构建目录

```powershell
python data/build_unified_catalog.py
```

---

## 铁律（禁止违反）

| 规则 | 内容 |
|------|------|
| ⛔ No Prediction | 禁止输出"预测"、"预报"、"预警"字眼（引用文献标题时可豁免，加引号） |
| ⛔ No Time Window | 不得输出具体时间窗口（"X个月/年/天内"）作为结论 |
| ⛔ No Probability | hazard index 是 0-100 相对指数，不是概率 |
| ⛔ No Anthropomorphism | 不用"我认为"、"我觉得"，用"计算结果显示" |
| ✅ 每个分析输出 | 必须附带标准免责声明 |

### 灰色地带对照

| 用户问 | 正确回应 | 禁止回应 |
|--------|----------|----------|
| "这个地方什么时候会有下一次地震" | "我不能做预测。以下是该区域的应力累积数据..." | "预计X年后..." |
| "X地几天内会不会有大地震" | "以下是过去24小时的应力变化趋势和地震目录统计" | "未来24小时概率为X%" |
| "某区已经X年没震了，是不是很危险" | "距上次M8+事件Y年，历史复发间隔Z年，累积赤字Mw" | "是的，即将发生" |
| "你觉得..." / "你认为..." | "我的计算结果显示..." | "我认为..." |

### 标准免责声明（每次输出必须附带）

```
═══════════════════════════════════════════════════════════════
Seismoscope Stress Transfer — 数据输出系统
本输出基于 地震目录统计 + 库仑应力传递 + 能量预算 计算，
是**物理模型的复现性结果**，不是**地震预测**。

任意用户在给定相同输入下应获得相同输出。
本系统不提供任何形式的灾害预警或概率预报。

参考文献：
- King et al. (1994) Coulomb Stress Transfer
- Dieterich (1994) Rate and State Friction
- Aki & Richards (2002) Quantitative Seismology
═══════════════════════════════════════════════════════════════
```

---

## 三引擎架构

```
                   输入 (lat, lon, radius)
                            │
           ┌────────────────┼────────────────┐
           ▼                ▼                ▼
   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
   │ 目录统计引擎  │ │ 能量预算引擎  │ │ Coulomb 应力 │
   │ GR + b-value │ │ Plate rate × │ │ 传递引擎      │
   │ Recurrence   │ │ Area × Time  │ │ (近场经验 +   │
   │              │ │              │ │ 远场张量物理)  │
   └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
           └────────────────┼────────────────┘
                            ▼
                   ┌──────────────────────┐
                   │ 贝叶斯先验融合        │
                   │ Poisson(λ) × Stress  │
                   │ × Energy × Time      │
                   └──────────────────────┘
```

### 应力传递方法选择

| 条件 | 方法 | 物理基础 |
|------|------|----------|
| 同区域 + 距离 < 300km | v5.1 经验模型 | Okada 有限断层校准（仅俯冲逆冲） |
| 跨区域 / 距离 ≥ 300km | 点源双力偶张量 | Aki & Richards (2002) 全空间 DC 解 |
| 走滑 / 正断事件 | 点源双力偶张量 | King et al. (1994) Coulomb 投影 |

---

## assess_location() 输出字段说明

```python
result = haz.assess_location(lat, lon, radius_km)

result = {
    "hazard_index":          float,    # 0-100 相对危险指数
    "location":              (lat,lon),
    "zone":                  str,      # 区域名称（如 Nankai-Trough）
    "num_local_m7plus":      int,      # 半径内 M7+ 事件数
    "m7_recurrence_yr":      float,    # M7+ 复发间隔（年）
    "m8_recurrence_yr":      float,    # M8+ 复发间隔（年）
    "years_since_last_m8":   float,    # 距上次 M8+ 年数
    "b_value":               float,    # Gutenberg-Richter b 值
    "energy_deficit":        dict,     # Mw 赤字 / 释放%
    "cumulative_dcfs":       float,    # 累计库仑应力变化 kPa
    "bayes_factors":         dict,     # 贝叶斯因子明细
}
```

---

## 局限性（记住这些）

- **点源近似**：有限断层效应未包含
- **经验校准范围**：仅俯冲带逆冲事件（v5.1）
- **走滑/正断机制**：使用点源 DC 张量（误差随距离减小）
- **数据完整性**：ISC-GEM 覆盖 1906+，pre-1906 仅历史大震
- **不含**：慢滑移、震间耦合时空变化、震源破裂动力学
- **Cascadia 等数据稀疏区域**：事件不足时不强行输出指数

---

## 项目结构

```
seismoscope-stress-transfer/
├── seismoscope/
│   ├── __init__.py                        # 包入口
│   ├── local_hazard_assessment.py         # 用户入口 → assess_location() (v2.2, M6.5+)
│   ├── okada_stress_tensor_v1_1.py        # 应力张量引擎
│   ├── global_v2_1_run.py                 # 全球应力网络运行器 (+Caribbean)
│   ├── energy_budget_full.py              # 能量预算模块
├── data/
│   ├── full_catalog.json                  # 统一目录（1,583 事件, ~350KB, v2.2）
│   ├── interactions_global_v2_1.json      # 全球应力网络（106,396 对, ~35MB, 生成）
│   ├── build_unified_catalog.py           # 目录构建器 (+Caribbean)
│   ├── source/                            # GCMT NDK 源目录（gitignored）
│   └── README.md
├── .gitignore                             # 生成文件排除
├── SKILL.md
├── AGENT_IDENTITY.md
├── AUDIT_REPORT.md
├── README.md
├── CITATION.cff
└── LICENSE
```

---

## 关键已知数据点（快速参考）

| 区域 | Hazard Index | 关键特征 |
|------|-------------|----------|
| Nankai-Tokai (34.5°N, 138.0°E) | 90.0 | 80年未释放，赤字 +9.1 Mw |
| Himalayas-Kathmandu (27.7°N, 85.3°E) | 89.9 | 6%释放率，全球最低耦合率之一 |
| Cascadia (44.0°N, 124.5°W) | N/A | 数据不足（仅2次M7+/300年） |
| Chile-Peru | 活跃 | 全球最多产应力源（1960 M9.5 触发16个区域） |
