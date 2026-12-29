# BioLib

**面向生物学发现的公理化基础：可组合的生物知识、机器验证推理与自动化科学猜想。**

BioLib 是可运行、可测试、可复现的开源项目，不是概念代码或静态演示。它把 Lean 4/Mathlib 定理库、可追溯证据层、精确约束求解、常驻文献与理论发现 worker，以及只读 BioExplorer 连成一个系统。

> **证明的含义**：Lean 证明的是“在明确假设下，编码模型满足某命题”，并不证明该模型在真实细胞、组织或患者中成立。`proof_status` 与 `empirical_status` 始终独立保存。当前公开文献断言全部是摘要级 `pending_verification`。

- 站点：<https://forrestgump618.github.io/BioLib/>
- 仓库：<https://github.com/ForrestGump618/BioLib>
- 协议：Apache-2.0

## 已实现

- **Lean 库**：10 个模块、**98 个经内核检查的顶层定理声明**——84 个独立 `theorem` 加 14 个 `@[simp] theorem`。v0.1.0 的 93 条计数已随 Phase III 新增五个符号、质量作用与稳态模板更新；无 `sorry`、`admit` 或项目自定义全局 `axiom`。
- **权威知识底座**：已真实导入 Reactome 98、SIGNOR Oct2026、GO-CAM、Rhea 143 的策展记录，保留原始 ID、版本、证据类型、原始文献、许可与链接；外部记录、BioLib 形式化和自主发现严格分栏。
- **证据层**：19 条公开断言（10 人、9 小鼠）与 4 条桥接（3 reviewed、1 pending_review）。跨物种桥接故意不启用；所有文献断言保持摘要级待全文核验。
- **推理与 BioProof**：14 任务、6 子集、5 对照臂、9 指标。只有 Lean 接受且精确搜索给出相应证据时才可升级状态；`unknown`、超时、未运行搜索或有限探索永远不会被写成 `Robust`。
- **BioAxioms**：定义、物理规律、生物学原理、经验观察、机制假设、形式定理、生物学预测七层。文献结论不会成为 Lean 全局公理。
- **BioModelIR**：实体、上下文、状态、观察、反应、干预、因果关系、约束、动力学、假设、定理、证据、桥接；支持模型可同时生成 Lean 命题与精确 SMT 问题，不支持的目标显式报错。
- **Persistent worker**：SQLite WAL 队列与租约恢复；PubMed、Europe PMC、Crossref 增量抓取；不依赖商业 LLM 的保守规则抽取；真实 Lean 验证；定理依赖登记；内容哈希去重；重启恢复；八维排序；结果默认私有，显式审核后才公开。
- **三个真实跨定理组合**：由 2–3 个现有定理生成的新 Lean 命题已通过内核，仅用标准公理；它们是模型内的数学推论，不是经验发现。
- **BioExplorer**：八个可分享的视图，按需加载文献、定理和专业记录，读取真实运行 API 导出的快照并标注抓取时间；支持显式配置的只读 API，失败时回退快照，不伪装实时推理。导航统一到 Echo 博客、AI4S 雷达、临床证据雷达与 BioLib。

## 快速开始

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -e ".[all]"

biolib validate --evidence evidence
biolib cases --evidence evidence
pytest
```

无需任何商业 LLM Key 的本地 baseline（仅求解器；没有 Lean 时不会声称证明）：

```bash
biolib discover --case p53-mdm2 --no-lean --top 6
```

在装有 Lean 的主机或通过 SSH 远程验证：

```bash
bash scripts/server_setup.sh
biolib discover --case p53-mdm2 --project . --top 6 --json
biolib benchmark --project . --out docs/benchmarks/v0.1.0.json
```

远程验证使用 `--host HOST --remote-project ~/BioLib`；只有内核接受且公理在白名单内的结果才计为通过。

## 常驻服务

工作数据库必须位于公开证据树之外：

```bash
mkdir -p state
biolib worker --db state/biolib.sqlite3 --project . --evidence evidence --timeout 900
biolib api --db state/biolib.sqlite3 --host 127.0.0.1 --port 8787
biolib snapshot --api-url http://127.0.0.1:8787 --out web/data/snapshot.json
```

运行 `python scripts/check_site.py` 和 `python scripts/build_site.py` 检查公开数据、已存档的公理审计、代码版本和证据链，生成 `dist/`。用 `python -m http.server 4321 --directory dist` 本地预览。构建校验使用存档结果，重新核验定理需另跑 Lean。

本项目在 `ub` 上用用户级 systemd 托管 `biolib-api.service` 与 `biolib-worker.service`，安装脚本见 `deploy/install_ub.sh`。API 只监听回环地址，只提供只读 GET；不提供任意代码、证明脚本或文献查询执行入口。公开动态接入仍需另行批准的隧道方案；当前 GitHub Pages 展示真实 API 快照。

## CLI 一览

`validate`、`cases`、`discover`、`prove --claim`、`counterexample --claim`、`benchmark`、`export --format markdown`、`worker`、`api`、`status`、`review`、`snapshot`。核心推理不依赖商业 LLM API；v0.1.0 未实现 LLM 自动证明。

## 范围与限制

- 自动抽取只处理公开摘要中语法明确、物种不歧义的主动语态句子，结果默认私有、待核验；语法误读可撤回而不修改公开文献库。
- 自动形式化覆盖有限、已列出的模板与三个组合定理，不是通用自然语言到 Lean 系统。
- 不获取或编造未取得的全文、图表、补充材料、剂量、样本量或统计结果。
- 静态页不是实时推理引擎；真实 worker/API 是动态后端，公开快照与后端时间戳可核对。
- Benchmark 衡量形式状态报告是否正确，不能当作生物学预测准确率；候选的经验状态默认 `Untested`。

英文完整说明见 [README.md](README.md)，定理总目录见 [docs/THEOREMS.md](docs/THEOREMS.md)，开发记录见 [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md)。
