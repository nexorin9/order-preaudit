# 医嘱预审拦截系统

在医生开立医嘱时，对照医保审核规则做实时预审，发现抗生素联用违规、检验项目互斥、超适应症用药等问题，弹出警告并提供修改建议，把医保拒付从事后移到事前。

## 核心模块

- **医保规则解析引擎** (`src/rule_parser/`)：解析 Excel、JSON、YAML 格式的医保审核规则
- **医嘱审核引擎** (`src/audit_engine/`)：对医嘱进行规则匹配，返回违规列表及修改建议
- **Python CLI** (`cli.py`)：命令行工具，支持批量审核、规则管理、结果导出
- **TypeScript/Node.js CLI** (`cli-typescript/`)：跨平台 CLI，通过子进程调用 Python 引擎
- **Web 查询界面** (`web-ui/`)：可视化界面，用于查询规则和测试医嘱审核
- **HTTP API 服务** (`src/api/`)：RESTful API，供前端应用调用

## 技术栈

- Python 3.10+（规则解析引擎、审核引擎、HTTP API）
- TypeScript / Node.js 16+（CLI 工具）
- FastAPI（HTTP API 服务）

## 安装

### Python 环境

```bash
# 克隆项目
git clone <repository-url>
cd order-preaudit

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 安装为可编辑包
pip install -e .
```

### Node.js 环境（可选，用于 TypeScript CLI）

```bash
cd cli-typescript
npm install
npm run build
```

## 快速开始

### 1. 批量审核医嘱

```bash
# 使用 Python CLI
python cli.py audit --rules data/rules/ --input data/sample_orders.csv

# 或使用 TypeScript CLI
node dist/index.js audit --rules-path ../data/rules/ --input ../data/sample_orders.csv
```

### 2. 列出所有规则

```bash
python cli.py list-rules --rules data/rules/
```

### 3. 单条医嘱审核

```bash
python cli.py check-order --rules data/rules/ \
  --order-json '{"order_id":"TEST001","patient_id":"P001","drugs":[{"drug_name":"头孢克肟"},{"drug_name":"甲硝唑"}]}'
```

### 4. 导出审核报告

```bash
python cli.py audit --rules data/rules/ --input data/sample_orders.csv \
  --export audit_report.html
```

## 命令行参考

### audit - 批量审核医嘱

```bash
python cli.py audit --rules <规则路径> --input <医嘱文件> [选项]

# 选项
#   -r, --rules <路径>        规则文件或规则目录路径（必需）
#   -i, --input <路径>        医嘱数据文件 CSV/JSON（必需）
#   -j, --json                输出 JSON 格式
#   -v, --verbose             输出详细信息
#   -e, --export <路径>        导出报告文件（.csv/.json/.html）
```

### list-rules - 列出规则

```bash
python cli.py list-rules --rules <规则路径> [选项]

# 选项
#   -r, --rules <路径>        规则文件或规则目录路径（必需）
#   -j, --json                输出 JSON 格式
#   -v, --verbose             显示规则条件详情
```

### check-order - 单条审核

```bash
python cli.py check-order --rules <规则路径> [选项]

# 选项
#   -r, --rules <路径>        规则文件或规则目录路径（必需）
#   --order-json <JSON>       inline 医嘱 JSON 字符串
#   --order-id <ID>          从医嘱文件中查找指定医嘱
#   -i, --input <路径>        医嘱数据文件（配合 --order-id 使用）
#   --patient-id <ID>        患者ID（覆盖）
#   --patient-type <类型>    患者类型（outpatient/inpatient）
#   --department <科空>       科室（覆盖）
#   -j, --json                输出 JSON 格式
#   -v, --verbose             输出详细信息
```

### add-rule - 添加规则

```bash
python cli.py add-rule --rules <规则路径> --rule-id <ID> --name <名称> \
  --type <类型> --message <违规信息> [选项]

# 选项
#   --condition <JSON>        规则条件（JSON 格式）
#   --severity <级别>          严重程度（critical/warning/info）
#   --suggestion <建议>        修改建议
```

### remove-rule - 删除规则

```bash
python cli.py remove-rule --rules <规则路径> --rule-id <ID>
```

### update-rule - 更新规则

```bash
python cli.py update-rule --rules <规则路径> --rule-id <ID> [选项]

# 选项（均为可选）
#   --name <名称>              新规则名称
#   --type <类型>              规则类型
#   --condition <JSON>         规则条件
#   --severity <级别>          严重程度
#   --message <信息>           违规信息
#   --suggestion <建议>        修改建议
#   --enabled <true/false>     是否启用
```

## 规则编写指南

### 规则文件格式

规则支持 JSON 和 YAML 两种格式。以下是 JSON 格式示例：

```json
{
  "rule_id": "DRUG_INTERACTION_001",
  "name": "头孢类+甲硝唑联用限制",
  "type": "drug_interaction",
  "enabled": true,
  "severity": "critical",
  "condition": {
    "operator": "AND",
    "drugs": ["头孢", "甲硝唑"]
  },
  "message": "头孢类抗生素与甲硝唑联用存在配伍禁忌，建议调整用药方案",
  "suggestion": "请选择其他抗生素或间隔给药"
}
```

### 规则类型

| 类型 | 说明 | 条件字段 |
|------|------|----------|
| `drug_interaction` | 抗生素联用限制 | `operator`: AND/OR, `drugs`: 药品名列表 |
| `test_mutual_exclusion` | 检验项目互斥 | `operator`: AND/OR, `tests`: 检验项目列表 |
| `indication_check` | 适应症检查 | `department`: 科室, `patient_type`: 就诊类型, `diagnosis`: 诊断要求 |
| `dosage_limit` | 剂量限制 | `drug_name`: 药品名, `max_single_dose`: 最大单次剂量, `max_daily_dose`: 最大日剂量 |

### 严重程度

- `critical`：严重违规，可能导致医保拒付
- `warning`：警告，需关注
- `info`：提示性信息

## 架构说明

```
order-preaudit/
├── src/
│   ├── rule_parser/         # 规则解析引擎
│   │   ├── models.py        # 数据模型（Rule, RuleSet, Violation）
│   │   ├── excel_reader.py  # Excel 规则文件解析
│   │   ├── json_loader.py   # JSON 规则文件解析
│   │   └── yaml_loader.py   # YAML 规则文件解析
│   ├── audit_engine/        # 审核引擎
│   │   ├── engine.py        # 核心审核逻辑
│   │   ├── severity_scorer.py # 严重程度评分
│   │   ├── context.py      # 审核上下文管理
│   │   ├── handlers/       # 规则类型处理器
│   │   └── exporters/       # 报告导出器
│   └── api/                 # HTTP API 服务
│       └── app.py           # FastAPI 应用
├── cli-typescript/          # TypeScript CLI
│   ├── src/
│   │   ├── commands/        # CLI 子命令
│   │   ├── services/       # Python 引擎调用封装
│   │   └── utils/          # 报告格式化
│   └── dist/                # 编译输出
├── web-ui/                  # Web 可视化界面
│   ├── components/          # 前端组件
│   ├── services/           # API 调用层
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── data/
│   ├── rules/              # 规则文件目录
│   └── sample_orders.csv   # 示例医嘱数据
├── cli.py                  # Python CLI 入口
├── setup.py                # Python 包安装配置
└── requirements.txt       # Python 依赖
```

### 数据流

1. **规则加载**：规则解析器从 JSON/YAML/Excel 文件读取规则，转换为内部模型
2. **医嘱输入**：CLI/Web UI 接收医嘱数据（CSV/JSON）
3. **规则匹配**：审核引擎根据规则类型调用对应处理器
4. **违规输出**：返回违规列表，包含严重程度和修改建议
5. **报告导出**：支持 CSV/JSON/HTML 格式导出

## 启动 API 服务（可选）

```bash
# 启动 FastAPI 服务
cd order-preaudit
uvicorn src.api.app:app --reload --port 8000

# 访问 API 文档
# http://localhost:8000/docs
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |