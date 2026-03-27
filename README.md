# Cross-System Timeline Anomaly Detector

跨系统时间线可疑断点检测器 - 对齐医嘱、计费、护理记录时间线，自动标出可疑断点，生成时序矛盾报告和 HTML 可视化时间线。

## 功能介绍

本工具用于检测医院跨系统（医嘱、计费、护理记录）时间线中的可疑断点和时序矛盾。

### 核心功能

- **多系统时间线对齐**：将医嘱、计费、护理记录按患者 ID 和时间戳对齐
- **断点检测**：自动识别时间间隔异常、事件类型缺失、事件顺序矛盾等可疑断点
- **时序矛盾报告**：生成详细的时序矛盾清单和整改建议
- **HTML 可视化**：生成交互式时间线可视化图表，支持悬停提示和缩放

### 适用场景

- 信息科：排查跨系统数据不一致问题
- 医务科：医疗质量监控和病历审查
- 医保办：核查计费与医嘱一致性
- 质控办：发现时间线异常，辅助质控

## 技术栈

- Python 3.8+
- pandas - 数据处理
- matplotlib - 基础图表
- ruptures - 变点检测
- jinja2 - HTML 模板渲染
- ECharts - 时间线可视化

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 基本用法

```bash
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --output report.html
```

### 参数说明

| 参数 | 说明 | 必需 |
|------|------|------|
| `--orders` | 医嘱 CSV 文件路径 | 是 |
| `--bills` | 计费 CSV 文件路径 | 是 |
| `--nursing` | 护理记录 CSV 文件路径 | 是 |
| `--output` | 输出报告路径 | 否（默认 output/report.html） |
| `--format` | 输出格式（html/markdown） | 否（默认 html） |

### CSV 格式要求

#### 医嘱 CSV (orders)
| 列名 | 说明 | 格式 |
|------|------|------|
| patient_id | 患者ID | 字符串 |
| order_time | 医嘱时间 | YYYY-MM-DD HH:MM:SS |
| order_type | 医嘱类型 | 字符串 |
| order_content | 医嘱内容 | 字符串 |

#### 计费 CSV (bills)
| 列名 | 说明 | 格式 |
|------|------|------|
| patient_id | 患者ID | 字符串 |
| bill_time | 计费时间 | YYYY-MM-DD HH:MM:SS |
| item_name | 项目名称 | 字符串 |
| amount | 金额 | 数值 |

#### 护理记录 CSV (nursing)
| 列名 | 说明 | 格式 |
|------|------|------|
| patient_id | 患者ID | 字符串 |
| record_time | 记录时间 | YYYY-MM-DD HH:MM:SS |
| nurse | 护士 | 字符串 |
| content | 记录内容 | 字符串 |

## 示例数据

`data/` 目录下包含示例 CSV 文件，用于测试和演示：

- `sample_orders.csv` - 医嘱示例数据
- `sample_bills.csv` - 计费示例数据
- `sample_nursing.csv` - 护理记录示例数据

## 输出报告解读

### 断点严重程度

- **高危（HIGH）**：时序矛盾严重，需立即核查（如计费在医嘱之前）
- **中危（MEDIUM）**：存在时间间隔异常，需关注
- **低危（LOW）**：轻微时间偏差，可作为整改参考

### 报告内容

1. **摘要统计**：各系统事件数量、断点总数、严重程度分布
2. **断点清单**：每个可疑断点的详细信息
3. **整改建议**：针对每类断点的处理建议
4. **时间线可视化**：交互式 HTML 时间线图表

## 项目结构

```
cross-system-timeline-anomaly-detector/
├── README.md
├── buymeacoffee.png
├── .gitignore
├── requirements.txt
├── config.py
├── main.py
├── data/
│   ├── sample_orders.csv
│   ├── sample_bills.csv
│   └── sample_nursing.csv
├── src/
│   ├── __init__.py
│   ├── models.py
│   ├── loaders.py
│   ├── aligner.py
│   ├── detector.py
│   ├── rules.py
│   ├── reporter.py
│   ├── visualizer.py
│   ├── validator.py
│   ├── stats.py
│   └── config_manager.py
└── templates/
    └── report.html
```

## 配置

默认配置在 `config.py` 中定义，支持以下参数：

- `time_window`：时间窗口大小（秒），用于事件关联
- `gap_threshold`：时间间隔异常阈值（秒）
- `severity_thresholds`：各严重程度的时间间隔阈值

可通过 `--config` 指定自定义 YAML 配置文件。

## 高级用法

### 按患者 ID 筛选

```bash
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --filter P001 \
  --filter P002
```

### 按严重程度过滤

```bash
# 只显示高危断点
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --only-critical

# 只显示中危及以上
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --min-severity MEDIUM
```

### 同时输出 HTML 和 Markdown

```bash
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --format both \
  --output report
```

### 自定义日期格式和编码

```bash
python main.py \
  --orders data/orders.csv \
  --bills data/bills.csv \
  --nursing data/nursing.csv \
  --date-format "%Y/%m/%d %H:%M:%S" \
  --encoding "gbk"
```

### 详细输出模式

```bash
# 普通详细
python main.py -v ...

# 更详细（显示数据加载详情）
python main.py -vv ...
```

## 常见问题

**Q: 提示"患者ID不存在"？**
A: 请确保三个 CSV 文件中的患者 ID 存在交集。可使用 `--filter` 参数指定单一患者进行调试：
```bash
python main.py --orders orders.csv --bills bills.csv --nursing nursing.csv --filter P001
```

**Q: 如何处理大数据集？**
A: 建议分批处理，或使用 `--filter` 参数指定特定患者。输出 `report.html` 后使用浏览器的 Ctrl+F 快速定位。

**Q: 输出格式支持哪些？**
A: 目前支持 HTML（默认）、Markdown 和 `both` 同时输出两种格式。

**Q: 报告中的 HIGH/MEDIUM/LOW 是什么意思？**
A: HIGH（高危）表示时序矛盾严重，如计费时间早于医嘱时间，需立即核查；MEDIUM（中危）存在时间间隔异常，需关注；LOW（低危）为轻微时间偏差，可作为整改参考。

**Q: 为什么有的患者有断点，有的不显示？**
A: 时间线对齐后无异常的患者不会出现在断点清单中，这是正常行为。

**Q: CSV 文件可以只有部分吗？**
A: 可以。程序允许只提供 1 个或 2 个 CSV 文件（使用 `--orders`、`--bills` 或 `--nursing` 任意组合），但建议至少提供 2 个以上以发现跨系统矛盾。

## 故障排除

### 错误信息及处理

| 错误信息 | 原因 | 处理方法 |
|----------|------|----------|
| `FileNotFoundError: --orders 指定的文件不存在` | 医嘱 CSV 路径错误 | 检查文件路径是否正确，使用绝对路径 |
| `ValueError: 必须至少指定一个输入文件` | 未指定任何 CSV | 至少提供 `--orders`、`--bills` 或 `--nursing` 其一 |
| `ParserError: Error tokenizing data` | CSV 格式错误 | 检查 CSV 文件是否有非法字符或列数不一致 |
| `未加载到任何事件数据` | 所有 CSV 均为空或日期格式不匹配 | 检查文件内容，确认 `--date-format` 与文件中的日期格式一致 |
| `UnicodeDecodeError` | 文件编码不是 UTF-8 | 使用 `--encoding` 参数指定正确编码，如 `--encoding gbk` |

### 日期格式问题

程序默认日期格式为 `%Y-%m-%d %H:%M:%S`（如 `2024-01-15 14:30:00`）。

如果你的 CSV 文件使用其他格式，可通过 `--date-format` 参数指定：

| 实际格式 | --date-format 参数 |
|----------|-------------------|
| `2024/01/15 14:30:00` | `%Y/%m/%d %H:%M:%S` |
| `2024-01-15T14:30:00` | `%Y-%m-%dT%H:%M:%S` |
| `01/15/2024 14:30:00` | `%m/%d/%Y %H:%M:%S` |
| `15/01/2024 14:30:00` | `%d/%m/%Y %H:%M:%S` |

### 编码问题

医院信息系统导出的 CSV 文件常见编码为 GBK、GB2312 或 GB18030。若遇到乱码，尝试：

```bash
python main.py --orders orders.csv --bills bills.csv --nursing nursing.csv --encoding "gbk"
```

常见编码参数值：`utf-8-sig`（默认）、`gbk`、`gb2312`、`gb18030`。

### 断点检测不准确

断点检测依赖时间间隔阈值（由 `config.py` 中的 `gap_threshold` 控制）。如需调整，可修改配置文件或等待后续版本支持的 CLI 参数覆盖。

### HTML 报告无法打开

- 确保使用现代浏览器（Chrome、Firefox、Edge）打开
- 部分安全软件可能拦截本地 HTML 文件中的 JavaScript，可将报告上传至服务器或添加信任

## License

MIT License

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
