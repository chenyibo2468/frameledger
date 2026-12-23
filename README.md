# 帧序 · FrameLedger

> **红果微短剧全周期制片排期、成本核算与分账洞察系统**（Flask 3 + SQLAlchemy 2 + SQLite 3 + ECharts 5）

🌐 **在线免休眠体验站（GitHub Pages）**：https://chenyibo2468.github.io/frameledger/  
📦 **当前发布版本**：`v1.0.0`（支持浏览器本地全功能持久化 CRUD 与 5 图实时联动，后续版本升级将自动覆盖上线）

---

## 项目背景

在**红果免费短剧**（IAA 广告分账模式）现象级爆发与国家广电总局推进**微短剧分类分层审核（100 万/300 万投资分级）及低俗同质化内容专项整治**的双重行业转折下，微短剧正加速告别草莽套路，步入“高密度工业化排期 + 精细控本 + 正向精品化”的新周期。

**帧序 · FrameLedger** 将承制厂牌、红果微短剧档案、分日拍摄通告与六大制作科目成本流水统一纳入关系型数据库，实现 Web 全闭环管理与多维动态可视化洞察。

---

## 核心特性

- **四层模块化 Flask 全栈架构**：`App Factory` + 页面视图/RESTful API 双蓝图（`pages.py` / `api.py`）+ Service 业务层 + SQLAlchemy ORM。
- **四表 3NF 关系型数据库**：`studios`（承制厂牌）、`dramas`（红果微短剧）、`shoot_schedules`（分日拍摄通告）、`budget_entries`（六科目制作成本流水），内置 296 条原创行业仿真数据，支持删除厂牌 409 外键保护与删剧级联清理。
- **七大独立业务页面**：片场总览、短剧片单库（多维筛选 + 画册/台账双视图 + UTF-8 BOM CSV 导出）、单剧深度档案（页内通告与成本记账即时重算）、立项新建/编辑（实时 9:16 艺术打板封面预览）、五图数据洞察看板、承制厂牌管理、全局片场通告调度。
- **五种 ECharts 5 动态联动图表**：核定预算 vs 实际支出分组柱状图、六大费用科目环形图、月度分账与热度双轴面积折线图、投入 × 热度 × ROI 多维散点气泡矩阵、六大题材五维能力雷达图（本地打包 ECharts 5.5.1，零外网 CDN 依赖）。
- **Editorial 杂志级双主题审美**：遵循 85/10/5 色彩原则，默认「场记宣纸白」，支持右上角 `View Transitions API` 圆形扩散一键切换「审片暗房黑」并联动重绘全站图表。

---

## 本地运行（Python Flask + SQLite）

```bash
# 1. 克隆仓库并安装依赖
git clone https://github.com/chenyibo2468/frameledger.git
cd frameledger
pip install -r requirements.txt

# 2. 一键初始化 SQLite 四表数据库（含 296 条演示数据）
python src/init_db.py

# 3. 启动本地 Web 服务（默认 http://127.0.0.1:5000）
python src/app.py

# 4. 运行自动化测试套件（22 条全覆盖用例）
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
