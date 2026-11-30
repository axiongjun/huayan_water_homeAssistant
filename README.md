# 芜湖华衍水务 · Home Assistant 集成

把芜湖华衍水务微信营业厅的用水数据接进 Home Assistant：当期用水量、年度累计、当期金额、欠费、阶梯、抄表日期/抄码、最新账期等 14 个传感器。

> 数据来自微信营业厅页面所使用的非公开接口，**非官方 API**。抄表周期约 3 个月（一年约 4 个数据点，不是实时数据）；上游改版时集成会失效，需要等待适配。

## 安装

主仓（国内访问快）：<https://gitee.com/xiong-huanjun/huayanshuiwu_home-assistant>
GitHub 镜像（HACS 用）：<https://github.com/axiongjun/huayan_water_homeAssistant>

两个仓库内容相同，`main` 分支同步。

### 方式一：HACS 自定义仓库（推荐）

1. HACS → 右上角 ⋮ → **Custom repositories**
2. Repository 填 `https://github.com/axiongjun/huayan_water_homeAssistant`，Category 选 **Integration** → Add
3. 在 HACS 里搜索「芜湖华衍水务」→ Download → **重启 Home Assistant**
4. 设置 → 设备与服务 → 添加集成 → 搜「芜湖华衍水务」→ 输入 11 位户号

> HACS 的 Custom repositories 只接受 `github.com` 域名（内部走 GitHub API），所以这里必须用 GitHub 镜像地址，不能用 Gitee。

### 方式二：手动复制目录（最直接）

1. 把 `custom_components/huayan_water` 整个目录复制到 HA 的 `<config>/custom_components/` 下
2. 重启 Home Assistant
3. 按方式一第 4 步添加集成

### 方式三：发布 ZIP

`huayan_water-1.0.2.zip` 解压后即为 `custom_components/huayan_water/` 结构，直接覆盖到 `<config>/custom_components/` 即可。

## 传感器

| 实体 | 单位 | 说明 |
|---|---|---|
| `sensor.<户号>_当期用水量` | m³ | 最近一个抄表周期的用量，属性里带年度累计/金额/阶梯/单价/欠费 |
| `..._年度累计用水量` | m³ | 当年累计 |
| `..._当期金额` | 元 | 当期应收 |
| `..._欠费` | 元 | 欠费总额 |
| `..._当前阶梯` | — | 第一/第二/第三阶梯 |
| `..._当前阶梯单价` | 元/m³ | 基本水价，不含污水处理费 |
| `..._最近抄表水量` | m³ | 属性含抄表日期、抄码、本期应收 |
| `..._水表抄码` | m³ | 水表累计读数（total_increasing） |
| `..._最近抄表日期` | date | 2026-01-15 |
| `..._距上次抄表` | 天 | 距最近抄表日的天数 |
| `..._芜湖居民平均用量` | m³ | 默认关闭 |
| `..._最新账期金额` | 元 | 属性含账期/该期水量/缴费日期/缴费方式 |
| `..._最新账期` | — | 202601 |
| `..._最新缴费方式` | — | 默认关闭 |

实体 ID 前缀由设备名（`芜湖华衍水务 <户号>`）决定。

## 配置项

- 户号：11 位数字，微信「芜湖华衍水务」→ 我的用水 → 左上角切换处可见
- 轮询：6 小时一次（抄表 3 个月一次，无需更频繁）
- 重新加载：改户号请删除集成后重新添加（暂不支持修改）

## 说明与限制

- **粒度粗**：一季度一个点，没有实时用水。
- **年度累计会归零**：每年 1 月重置，不适合直接做 `total_increasing` 长期统计。
- **接口不稳定**：上游为非公开接口，无兼容性承诺，改版即失效。
- **使用范围**：请仅查询本人户号，或已取得户主授权的户号。

## 开发

```
custom_components/huayan_water/
├── __init__.py      入口，转发到 sensor 平台
├── config_flow.py   户号配置 + 校验
├── coordinator.py   数据抓取与整合
├── sensor.py        14 个传感器
├── const.py         常量（上游接口配置集中于此）
├── manifest.json
└── translations/
```

## 版本记录

- **1.0.2** 文档与代码整理，无功能变更：上游接口配置集中到 `const.py` 单一位置，便于上游变更时单点修改。
- **1.0.1**
  - 修正「最近抄表水量」的**本期应收**属性取值来源，改为从账单数据按抄表日期精确匹配，避免与用水数据中的同名字段混淆导致换户号后算错。
  - 取最新抄表/账单记录改为按抄表日期比较，不再依赖上游返回顺序。
  - 日期与年份计算改用 `dt_util.now()`，跟随 HA 自身时区配置，不再依赖容器时区。
  - 上游返回空列表时输出 WARNING，避免静默显示 0。
- **1.0.0** 首个版本，14 个传感器，config flow 输入户号。

## 免责声明

非官方项目，与芜湖华衍水务无关。接口数据归水务公司所有，请仅用于个人家庭自动化。
