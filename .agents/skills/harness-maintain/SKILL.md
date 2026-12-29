---
name: harness-maintain
description: Safely iterate on the ArtHarness repository itself while enforcing the low-code architecture, kernel LOC budget, Spec/Agent/Skill boundaries, and deterministic self-check gates.
---

# Harness Maintain Skill

用于对 ArtHarness 仓库本身进行优化、重构或新增能力。任何代码改动前必须先通过本决策树。

## 架构决策树（低代码优先）
1. **能否用 YAML 规范解决？**（新游戏风格、新色板、新资产预算、新禁忌词）
   → 仅改 `harness/styles/*.yaml`，不写 Python 代码。
2. **能否用 Agent 契约或 Skill 解决？**（新生成工具适配、提示词编译策略、多模态视觉审查标准、多轮返修策略、工作流编排）
   → 仅改 `.agents/skills/*/SKILL.md` 或 `harness/agents/*.md`，不写 Python 代码。
3. **是否属于 LLM 算不准的确定性数学 / 二进制解析 / 哈希链能力？**（新文件格式二进制解析、像素统计、Schema 校验、无损元数据块读写）
   → 才允许修改 `python/artharness/`，且必须：
   - 保持零前端、零 HTTP 服务、零厂商 AI SDK 依赖；
   - 总内核代码量严格 ≤ 5,500 LOC（由 `python/artharness/governance.py` 强制校验）；
   - 严格遵守 Fail-Closed 与不可篡改判定原则；
   - 补充最小确定性单元测试到 `python/tests/`。

## 提交前必跑验收
```bash
artharness self-check
python3 -m pytest -q python/tests
```
两项全部通过方可提交。
