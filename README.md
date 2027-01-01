# 帧序 · FrameLedger

> **红果微短剧全周期制片排期、成本核算、合规审核与分账洞察系统**（Flask 3 + SQLAlchemy 2 + SQLite 3 + ECharts 5）

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/chenyibo2468/frameledger)

🌐 **静态轻量体验站（GitHub Pages）**：https://chenyibo2468.github.io/frameledger/  
📦 **当前发布版本**：`v5.0.0`（完整全栈公网版：7 表 · 418 条基线 · 15 个业务页面 · 58 个 REST API · 96 张本地高清海报 · 281 项自动化回归通过）

---

## 核心特性（v5.0.0）

- **四层模块化 Flask 全栈架构与统一合规门禁**：`App Factory` + 双蓝图（`pages.py` / `api.py`）+ 16 个 Service 层 + SQLAlchemy ORM；立项、编辑、API `PUT/PATCH`、制片看板拖拽与红果导入共享同一套 12 月 1 日提审门禁（单集 ≥ 60 秒、AI 证明齐全、四项自检与越线复审），并单设仅限总制片的独立「历史补录」通道（强制原因与全量审计留痕）。
- **七表 3NF 关系型数据库（418 条纯净基线）**：`studios`（10 家厂牌）、`dramas`（28 部短剧）、`shoot_schedules`（102 条通告）、`budget_entries`（156 笔成本流水）、`compliance_audits`（28 份合规备案）、`revenue_entries`（66 笔分账回款）、`audit_logs`（28 条变更审计），13 组显式索引，支持外键保护与删剧留存审计快照。
- **严谨双轨财务指标与三合一决策实验室**：
  - 全站统一区分**分账收入倍数**（`分账 ÷ 成本基数`，单位 `x`）与真正**净投资回报率 ROI**（`(分账 − 成本基数) ÷ 成本基数 × 100%`），并显式区分单剧、22 部已变现样本算术平均（`3.29x / 229.3%`）与全盘加权（`2.71x / 171.5%`）；
  - 单剧页内置**三模式盈亏沙盘**（IAA 免费分账 / 保底买断+超额分成 / 付费投流）、纯 Python **1,000 次蒙特卡洛风险仿真**、**现金守恒 P&L 资金桑基图**（区分已到账/对账中/零流水空态/估算态）与**精确跨零点利润瀑布桥**；
  - 在拍剧 **EFC 完工成本预测与 CPI 绩效指数**前置预警 100W/300W 监管红线越级。
- **15 个业务页面与极速协作工作流**：画册/台账/六阶段拖拽看板三视图、StudioBinder 风格多剧甘特排期与撞档检测、A4 每日片场通告单（Call Sheet）与决算单打印、9:16 电影级真实海报与红果全网搜剧精算（81 部离线热剧快照 + 68 张本地封面 + 多源融合）、多剧横向竞品对标、CSV 批量预检导入、5 Sheet 纯 Python `.xlsx` 与 SHA-256 结项审计归档包（`.zip`）导出、`Ctrl+K` 命令面板与全键盘导航。
- **双模 AI 制片参谋、四角色 RBAC 与离线 OpenAPI 3.0**：零登录墙内置「总制片 / 财务会计 / 合规审片员 / 只读评委」会话级权限切换与 403 越权审计；离线 AI 参谋直查 SQLite 实时作答并披露样本范围与统计依据（支持可选 HTTPS LLM 增强）；`/api/docs` 提供 48 条路径、58 个操作的交互式 OpenAPI 试验台；受总制片保护的演示沙盒复位支持事务级回滚。

---

## 一键上线公网（Render 真 Python + SQLite 后端）

仓库已预置生产级 `render.yaml`、`Procfile` 与 `Dockerfile`（采用单 Worker 多线程 `gunicorn --workers 1 --threads 4` 避免 SQLite 并发写锁，并配置 `ProxyFix` 适配 HTTPS 反代与 `/api/health` 健康检查）：

1. 点击上方 **Deploy to Render** 按钮，或在 [Render](https://render.com/) 中选择 **New → Blueprint**；
2. 关联本仓库 `chenyibo2468/frameledger`（分支 `main`）；
3. Render 自动执行 `pip install -r requirements.txt && python src/init_db.py`，并以 Gunicorn 启动生产服务，默认免费分配永久 HTTPS 域名；
4. 容器每次重新部署或休眠唤醒后会自动还原 418 条纯净基线，访客亦可在页面右上角（总制片角色）手动执行演示复位。

### Docker 部署（适用于自有云服务器 / VPS / Railway / Fly.io）

```bash
docker build -t frameledger .
docker run -d -p 5000:5000 -e SECRET_KEY=$(openssl rand -hex 32) frameledger
```

---

## 本地运行

```bash
# 1. 克隆仓库并安装依赖
git clone https://github.com/chenyibo2468/frameledger.git
cd frameledger
pip install -r requirements.txt

# 2. 启动本地 Web 服务（首次缺库自动初始化 7 表 418 条基线；默认 http://127.0.0.1:5000）
python src/app.py

# Windows 亦可直接双击 run.bat（自动检查依赖、健康探活并打开浏览器）

# 3. 运行全量自动化测试（281 项用例）
python -B -m pytest -p no:cacheprovider -q tests/
```

> 可选重置数据库：`python src/init_db.py` 会覆盖重建 `data/frameledger.db` 为 418 条初始基线，执行前请先停服并备份。

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。演示数据均基于微短剧行业公开体量与制片口径原创仿真构建，不含任何真实商业机密或个人隐私。
