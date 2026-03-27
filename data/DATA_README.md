# 示例数据说明

本目录包含用于测试跨系统时间线异常检测的示例数据。

## 文件说明

| 文件 | 说明 | 记录数 |
|------|------|--------|
| sample_orders.csv | 医嘱数据 | 16条 |
| sample_bills.csv | 计费数据 | 18条 |
| sample_nursing.csv | 护理记录数据 | 15条 |

## 数据格式

### sample_orders.csv（医嘱）

| 字段 | 说明 | 示例 |
|------|------|------|
| patient_id | 患者ID | P001 |
| order_time | 医嘱下达时间 | 2026-03-27 08:00:00 |
| order_name | 医嘱项目名称 | 血常规检查 |
| order_id | 医嘱唯一标识 | ORD001 |
| order_type | 医嘱类型 | 检验/护理/检查/治疗 |

### sample_bills.csv（计费）

| 字段 | 说明 | 示例 |
|------|------|------|
| patient_id | 患者ID | P001 |
| bill_time | 计费时间 | 2026-03-27 08:05:00 |
| item_name | 收费项目名称 | 血常规检查 |
| bill_id | 计费唯一标识 | BLL001 |
| amount | 金额（元） | 25.00 |

### sample_nursing.csv（护理记录）

| 字段 | 说明 | 示例 |
|------|------|------|
| patient_id | 患者ID | P001 |
| record_time | 记录时间 | 2026-03-27 08:32:00 |
| nursing_action | 护理操作名称 | 静脉输液执行 |
| record_id | 记录唯一标识 | NUR001 |
| content | 护理内容描述 | 按医嘱执行静脉输液... |

## 检测阈值说明

| 阈值项 | 默认值 | 说明 |
|--------|--------|------|
| 医嘱→计费最大间隔 | 2小时 | 超过标记为TIME_GAP |
| 医嘱→护理最大间隔 | 4小时 | 超过标记为TIME_GAP |
| 计费→护理最大间隔 | 2小时 | 超过标记为TIME_GAP |
| 同类型事件最大间隔 | 24小时 | 超过标记为DATA_GAP |
| 顺序矛盾容差 | 60秒 | 计费早于医嘱超过此值标记为SEQUENCE_CONTRADICTION |

## 预期检测结果

### P001（正常案例）
- 大部分事件时间线正常
- 存在一个 TIME_GAP：14:00 抗生素静脉滴注 → 14:10 计费（间隔10分钟，正常）

### P002（顺序矛盾 - 计费早于医嘱）
- 07:55 心电图计费 (Bll007) 早于 08:00 心电图医嘱 (ORD005)
- 差异：5分钟 > 60秒容差
- 预期检测为 **SEQUENCE_CONTRADICTION（高危）**

### P003（护理-医嘱时间异常）
- 07:35 计费 (BLL010) 早于 07:30 入院常规检查 (ORD008)
- 08:06 护理巡视计费 (BLL012) 与 08:05 护理巡视医嘱 (ORD010) 正常
- 11:00 输液治疗计费 (BLL011) 晚于 08:00 输液治疗医嘱 (ORD009) 超过2小时
- 预期检测为 **TIME_GAP（高危）** 和可能的 **SEQUENCE_CONTRADICTION**

### P004（正常案例）
- 大部分事件时间线正常
- CT增强流程：09:00 CT医嘱 → 09:05 计费 → 09:30 造影剂医嘱 → 09:35 计费 → 15:00 阅片医嘱 → 15:05 计费
- 存在 TIME_GAP：09:30 造影剂 → 15:00 阅片（5.5小时）

### P005（护理记录缺失）
- 11:00 输血前准备医嘱 (ORD016) 后无护理记录
- 16:00 计费 (BLL018) 晚于 08:30 交叉配血 (ORD015) 超过7小时
- 预期检测为 **MISSING_NURSING** 和 **TIME_GAP（高危）**

## 使用方法

```bash
cd cross-system-timeline-anomaly-detector
python main.py --orders data/sample_orders.csv --bills data/sample_bills.csv --nursing data/sample_nursing.csv --output output/report
```

输出将生成：
- `output/report.html` - HTML可视化报告
- `output/report.md` - Markdown文本报告
