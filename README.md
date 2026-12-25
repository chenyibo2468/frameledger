# 帧序 · FrameLedger

> **红果微短剧全周期制片排期、成本核算、合规审核与分账洞察系统**（Flask 3 + SQLAlchemy 2 + SQLite 3 + ECharts 5）

🌐 **在线免休眠体验站（GitHub Pages）**：https://chenyibo2468.github.io/frameledger/  
📦 **当前发布版本**：`v2.0.0`（支持浏览器本地全功能持久化 CRUD、合规审核、分账回款双账本与 7 图实时联动）

---

## 项目背景

在**红果免费短剧**（IAA 广告分账模式）爆发与国家广电总局推进**微短剧分类分层审核（100 万/300 万投资分级）**、平台端 **12 月 1 日提审新规（单集最低时长 1 分钟、AI 剧须提交制作证明）** 的多重转折下，微短剧正加速步入“高密度工业化排期 + 精细控本 + 合规留痕 + 分账现金流复盘”的新周期。

**帧序 · FrameLedger** 将承制厂牌、红果微短剧档案、分日拍摄通告、六大科目制作成本流水、合规备案核验、分账回款流水与变更审计留痕统一纳入关系型数据库，实现 Web 全闭环管理与多维动态可视化洞察。

---

## 核心特性（v2.0.0）

- **四层模块化 Flask 全栈架构**：`App Factory` + 页面视图/RESTful API 双蓝图（`pages.py` / `api.py`）+ Service 业务层 + SQLAlchemy ORM。
- **七表 3NF 关系型数据库（418 条原创仿真数据）**：`studios`（10 家厂牌）、`dramas`（28 部短剧）、`shoot_schedules`（102 条通告）、`budget_entries`（156 笔成本流水）、`compliance_audits`（28 份合规备案）、`revenue_entries`（66 笔分账回款）、`audit_logs`（28 条变更审计），支持删除厂牌 409 外键保护与删剧级联清理。
- **九大独立业务页面**：片场总览、短剧片单库（多维筛选 + 双视图 + CSV 导出）、单剧深度档案（生命周期进度条 + 合规备案卡 + 成本/分账对称双账本 + 变更审计）、立项新建/编辑（实时 9:16 艺术打板封面预览）、合规审核工作台（100 万/300 万越线预警 + 4 项专项整治 + 12 月 1 日时长/AI 证明核验）、全局分账回款台账（一键切换已到账/对账中 + 实时重算 ROI）、七图数据洞察看板、承制厂牌管理、全局片场通告调度。
- **七种 ECharts 5 动态联动图表**：预算 vs 实支分组柱状图、六大费用科目环形图、月度分账与热度双轴面积折线图、投入 × 热度 × ROI 气泡矩阵、六大题材五维雷达图、承制厂牌平均净 ROI 与合规分级堆叠条形图、月度结算账期现金流与四渠道分账结构堆叠柱线图（本地打包 ECharts 5.5.1，零外网 CDN 依赖）。
- **Editorial 杂志级双主题审美**：遵循 85/10/5 色彩原则，默认「场记宣纸白」，支持右上角 `View Transitions API` 圆形扩散一键切换「审片暗房黑」并联动重绘全站图表。

---

## 本地运行（Python Flask + SQLite）

```bash
# 1. 克隆仓库并安装依赖
git clone https://github.com/chenyibo2468/frameledger.git
cd frameledger
pip install -r requirements.txt

# 2. 一键初始化 SQLite 七表数据库（含 418 条演示数据）
python src/init_db.py

# 3. 启动本地 Web 服务（默认 http://127.0.0.1:5000）
python src/app.py

# 4. 运行自动化测试套件（159 条全覆盖用例）
pytest -v tests/
```

---

## 云端部署（Render 一键部署真实 Python 后端）

仓库根目录已预置 `render.yaml` 与 `Procfile`（使用 `gunicorn` WSGI 服务器）：
1. 登录 [Render](https://render.com/)，选择 **New → Blueprint**；
2. 关联本仓库 `chenyibo2468/frameledger`；
3. 自动执行 `pip install -r requirements.txt && pip install gunicorn && python src/init_db.py` 并启动 `gunicorn src.app:app`。

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。演示数据均基于微短剧行业公开体量与制片口径原创仿真构建，不含任何真实商业机密或个人隐私。
