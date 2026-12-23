-- ============================================================================
-- 《帧序 · FrameLedger》红果微短剧全周期制片与分账洞察系统
-- 数据库结构定义脚本（SQLite 3 标准语法，兼容主流关系型数据库迁移）
-- 表清单：studios（承制厂牌）、dramas（微短剧项目）、
--         shoot_schedules（拍摄通告排期）、budget_entries（成本核算流水）
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS budget_entries;
DROP TABLE IF EXISTS shoot_schedules;
DROP TABLE IF EXISTS dramas;
DROP TABLE IF EXISTS studios;

-- 1. 承制厂牌与主创团队表
CREATE TABLE studios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE,
    producer VARCHAR(60) NOT NULL,
    lead_director VARCHAR(60) NOT NULL,
    city VARCHAR(50) NOT NULL,
    tier VARCHAR(10) NOT NULL CHECK (tier IN ('S', 'A', 'B')),
    contact VARCHAR(100) NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. 红果微短剧项目主表
CREATE TABLE dramas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drama_code VARCHAR(32) NOT NULL UNIQUE,
    title VARCHAR(120) NOT NULL,
    genre VARCHAR(30) NOT NULL CHECK (
        genre IN ('甜宠', '都市逆袭', '古装权谋', '悬疑反转', '年代轻喜', '职场现实')
    ),
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('女频', '男频', '全龄')),
    episodes INTEGER NOT NULL CHECK (episodes >= 10 AND episodes <= 200),
    stage VARCHAR(30) NOT NULL CHECK (
        stage IN ('筹备立项', '开机拍摄', '后期剪辑', '投流测试', '红果热播', '已收官')
    ),
    start_date DATE NOT NULL,
    release_date DATE,
    budget_planned REAL NOT NULL CHECK (budget_planned > 0),
    hongguo_heat INTEGER NOT NULL DEFAULT 0 CHECK (hongguo_heat >= 0),
    favorites_count INTEGER NOT NULL DEFAULT 0 CHECK (favorites_count >= 0),
    revenue_actual REAL NOT NULL DEFAULT 0 CHECK (revenue_actual >= 0),
    studio_id INTEGER NOT NULL,
    logline TEXT NOT NULL DEFAULT '',
    cover_palette VARCHAR(30) NOT NULL DEFAULT 'cinnabar',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (studio_id) REFERENCES studios(id) ON DELETE RESTRICT
);

-- 3. 分日拍摄通告与节点排期表
CREATE TABLE shoot_schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drama_id INTEGER NOT NULL,
    shoot_day INTEGER NOT NULL CHECK (shoot_day >= 1 AND shoot_day <= 60),
    shoot_date DATE NOT NULL,
    scene_range VARCHAR(50) NOT NULL,
    location VARCHAR(120) NOT NULL,
    lead_crew VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('待拍摄', '拍摄中', '已杀青', '延期')),
    notes TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (drama_id) REFERENCES dramas(id) ON DELETE CASCADE
);

-- 4. 分项制作成本与支出流水表
CREATE TABLE budget_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drama_id INTEGER NOT NULL,
    category VARCHAR(30) NOT NULL CHECK (
        category IN ('剧本版权', '主演片酬', '服化道置景', '摄影灯光器材', '后期剪辑特效', '宣发投流素材')
    ),
    planned_amount REAL NOT NULL CHECK (planned_amount >= 0),
    actual_amount REAL NOT NULL CHECK (actual_amount >= 0),
    spent_date DATE NOT NULL,
    handler VARCHAR(60) NOT NULL,
    voucher_note TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (drama_id) REFERENCES dramas(id) ON DELETE CASCADE
);

-- 常用检索与聚合索引
CREATE INDEX idx_dramas_studio_id ON dramas(studio_id);
CREATE INDEX idx_dramas_genre_stage ON dramas(genre, stage);
CREATE INDEX idx_dramas_release_date ON dramas(release_date);
CREATE INDEX idx_schedules_drama_status ON shoot_schedules(drama_id, status);
CREATE INDEX idx_schedules_date ON shoot_schedules(shoot_date);
CREATE INDEX idx_budget_drama_category ON budget_entries(drama_id, category);
CREATE INDEX idx_budget_spent_date ON budget_entries(spent_date);
