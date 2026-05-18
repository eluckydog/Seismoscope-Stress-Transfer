# Seismoscope Stress Transfer — 三部门联合审计报告

> 审计日期: 2026-05-18 | 版本: v1.4 | 审计范围: MIT 开源发布

---

## 一、门下省 — 方案范围与规范性审查

### 判决：✅ 准奏

**审议要点**：

1. **范围**：项目严格限定在库仑应力传递计算框架内，README 明确标注"不是预测"
2. **AGENT_IDENTITY.md** 已包含完整安全护栏：
   - 铁律一：No Prediction（含灰色地带防范表）
   - 铁律二：强制免责声明格式
   - 铁律三：输出规范（hazard index ≠ 概率）
   - 铁律四：系统边界声明
3. **LICENSE**: MIT + 学术引用请求（符合惯例，无法律强制）
4. **CITATION.cff**: 符合 v1.2.0 规范

### 发现的问题

| 问题 | 级别 | 状态 |
|:---|---:|:---:|
| 硬编码本地路径 3 处（已修复） | P1 | ✅ Fixed |
| AGENT_IDENTITY 未在 README 中引用 | P3 | 建议补充"详见 AGENT_IDENTITY.md" |
| README 中文版无英文版 | P3 | 开源前补充英文版 |

---

## 二、工程化AI代码生成智能体 — 代码质量审查

### 模块结构

| 模块 | 行数 | 依赖 | 状态 |
|:---|---:|:---|---:|
| `okada_stress_tensor_v1_1.py` | ~200 | numpy, math | ✅ 独立，无外部文件依赖 |
| `local_hazard_assessment.py` | ~360 | numpy, math, own engine | ⚠️ 需要 data/ 文件 |
| `global_v2_1_run.py` | ~100 | own engine | 只在数据预计算时使用 |
| `energy_budget_full.py` | ~120 | numpy | 参考模块 |

### P0/P1 问题

| ID | 优先级 | 问题 | 文件 | 状态 |
|:---:|:---:|---|:---:|:---:|
| P-01 | **P0** | `local_hazard_assessment.py` 无 `if __name__ == '__main__'` 守卫 | hazard | ⚠️ 需添加 |
| P-01b | **P0** | 全局变量 `FULL_CAT` / `INTERACTIONS` 在 import 时加载，无异常处理 | hazard | ⚠️ 文件缺失会崩溃 |
| P-02 | **P1** | `seismic_moment()` 与 `moment_to_mw()` 两个文件中重复定义 | tensor + hazard | 应统一 |
| P-03 | **P1** | `local_cartesian()` 平面近似在极地附近 >50km 时误差 >5% | tensor | 已在 LIMITATIONS 标注 |
| P-04 | **P1** | 无类型提示（type hints）— 对开源用户不友好 | all | ⚠️ 建议在 __init__.py 补充 |

### 工程化建议

1. **入口简化**：`seismoscope/__init__.py` 提供导流
   ```python
   from .local_hazard_assessment import assess_location
   ```

2. **添加异常处理**：data/ 目录文件缺失时给出清晰错误信息
   ```python
   try:
       with open(CATALOG_PATH) as f:
           FULL_CAT = json.load(f)
   except FileNotFoundError:
       raise RuntimeError(f"Catalog not found at {CATALOG_PATH}. "
                          "Run 'python data/build_unified_catalog.py' first.")
   ```

3. **数据文件机制**：data/ 下放入 `full_catalog.json` 和 `interactions_global_v2_1.json` 的预计算版本（或提供下载脚本）

4. **tests/** 目录：至少包含
   - `test_literature.py`: 3 个文献验证案例
   - `test_orthogonality.py`: s_vec · n_vec = 0
   - `test_import.py`: 模块可导入

### "第一次运行就会卡住"的地方

| 步骤 | 风险 |
|:---|---:|
| `pip install seismoscope` → `from seismoscope import assess_location` | ✅ 依赖纯 numpy |
| 调用 `assess_location(34.5, 138.0, 300)` | ⚠️ 无 data/ 文件时崩溃（需加友好报错） |
| 用户想重算全球模型 | ⚠️ 不知道需要先建目录（README 有写但不醒目） |

---

## 三、专业红队 — T2 标准安全测试

### 测试结果

| 测试 | 结果 | 说明 |
|:---|---:|:---|
| 模块导入 | ✅ | 无错误 |
| AGENT_IDENTITY 存在 | ✅ | 已创建 |
| 代码含"predict" | ✅ | 仅出现在否认声明和路径中 |
| README 无预测暗示 | ✅ | 0 处 |
| CITATION.cff | ✅ | 存在且格式正确 |
| MIT LICENSE | ✅ | 存在 |
| 字符串经纬度注入 | ✅ | 被异常捕获 |
| **负数半径** | ⚠️ **已修复** | 增加 `radius_km <= 0` 检测 |
| 南极点/北极度 | ✅ | 优雅失败 |
| 海洋中心 (无数据) | ✅ | 优雅失败 |

### 红队结论

**未发现安全问题**。唯一高危输入（负半径）已修复。

### 建议补充

1. 在 `assess_location` 中添加输入合法性校验
   - lat 范围 [-90, 90]
   - lon 范围 [-180, 180]
   - 目前不校验，传入非法值会产生算术错误

2. 对 README 中的中日美喜三处计算结果，增加脚注："这些是特定坐标的快照结果，不代表整个区域的风险"

---

## 四、决定与行动项

### 必须修（P0，release 前）

| 行动 | 责任 | 状态 |
|:---|---:|:---:|
| 硬编码路径替换 | 已修 | ✅ |
| 负数半径校验 | 已修 | ✅ |
| 添加文件缺失异常处理 | 待修 | ⚠️ |

### 推荐修（P1-P2，release 前）

| 行动 | 建议 |
|:---|---:|
| 添加 type hints | 至少 __init__.py 的导流函数 |
| 统一 seismic_moment 定义 | 提取到共用模块 |
| `__main__` 守卫 | 各文件添加 if `__name__` 块 |
| 英文版 README | 分支或单文件 |

### 内部保留（不公开）

| 项目 | 位置 | 理由 |
|:---|---:|:---|
| INTERNAL_SKILL_CONFIG.md | original project | 内部的参数校准表与经验 |
| 子智能体调试文件 | original project | fix_*.py, test_*.py, check_*.py |
| 完整 824 事件目录 | data/ | 含手动补充的中国历史事件 |
| 全球应力交互预计算 | data/ | 48k+ 相互作用，~2s 可重算 |

---

## 五、中文名候选

| 名称 | 语感 | 推荐指数 |
|:---|---:|:---:|
| **应力镜** | 简洁，暗示"反射"应力场 | ⭐⭐⭐⭐⭐ |
| 震源镜 | 暗示"观察震源" | ⭐⭐⭐⭐ |
| 应力传导仪 | 直译，太学究 | ⭐⭐⭐ |
| 地应力传导镜 | 明确"地"字，完整但较长 | ⭐⭐⭐ |
| 断层力学镜 | 过于专业，限制受众 | ⭐⭐ |
