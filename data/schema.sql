-- ============================================================================
-- 《帧序 · FrameLedger》红果微短剧全周期制片与分账洞察系统
-- 数据库结构定义脚本（SQLite 3 标准语法，兼容主流关系型数据库迁移）
-- 表清单：studios（承制厂牌）、dramas（微短剧项目）、
--         shoot_schedules（拍摄通告排期）、budget_entries（成本核算流水）、
--         compliance_audits（合规备案）、revenue_entries（分账回款流水）、audit_logs（业务变更审计）
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS revenue_entries;
DROP TABLE IF EXISTS compliance_audits;
DROP TABLE IF EXISTS budget_entries;
DROP TABLE IF EXISTS shoot_schedules;
DROP TABLE IF EXISTS dramas;
DROP TABLE IF EXISTS studios;

-- 1. 承制厂牌与主创团队表
CREATE TABLE studios (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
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
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    drama_code VARCHAR(32) NOT NULL UNIQUE,
    title VARCHAR(120) NOT NULL,
    genre VARCHAR(30) NOT NULL CHECK (
        genre IN ('甜宠', '都市逆袭', '古装权谋', '悬疑反转', '年代轻喜', '职场现实')
    ),
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('女频', '男频', '全龄')),
    episodes INTEGER NOT NULL CHECK (episodes >= 10 AND episodes <= 200),
    min_episode_seconds INTEGER NOT NULL DEFAULT 75 CHECK (min_episode_seconds >= 15 AND min_episode_seconds <= 600),
    has_ai_content INTEGER NOT NULL DEFAULT 0 CHECK (has_ai_content IN (0, 1)),
    stage VARCHAR(30) NOT NULL CHECK (
        stage IN ('筹备立项', '开机拍摄', '后期剪辑', '投流测试', '红果热播', '已收官')
    ),
    start_date DATE NOT NULL,
    release_date DATE,
    budget_planned REAL NOT NULL CHECK (budget_planned > 0),
    is_special INTEGER NOT NULL DEFAULT 0 CHECK (is_special IN (0, 1)),
    hongguo_heat INTEGER NOT NULL DEFAULT 0 CHECK (hongguo_heat >= 0),
    favorites_count INTEGER NOT NULL DEFAULT 0 CHECK (favorites_count >= 0),
    revenue_actual REAL NOT NULL DEFAULT 0 CHECK (revenue_actual >= 0),
    studio_id INTEGER NOT NULL,
    logline TEXT NOT NULL DEFAULT '',
    cover_palette VARCHAR(30) NOT NULL DEFAULT 'cinnabar',
    cover_path VARCHAR(255) NOT NULL DEFAULT '',
    cover_source VARCHAR(20) NOT NULL DEFAULT 'svg_slate' CHECK (cover_source IN ('svg_slate', 'real_poster', 'uploaded')),
    data_origin VARCHAR(20) NOT NULL DEFAULT 'studio_ledger' CHECK (data_origin IN ('studio_ledger', 'hongguo_import')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (studio_id) REFERENCES studios(id) ON DELETE RESTRICT
);

-- 3. 分日拍摄通告与节点排期表
CREATE TABLE shoot_schedules (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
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
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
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

-- 5. 每部剧唯一的主备案档案，越线预警随流水动态计算
CREATE TABLE compliance_audits (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    drama_id INTEGER NOT NULL UNIQUE REFERENCES dramas(id) ON DELETE CASCADE,
    filing_code VARCHAR(48) NOT NULL DEFAULT '待申领',
    planned_tier VARCHAR(30) NOT NULL CHECK (planned_tier IN ('三类-平台自审', '二类-省局审核', '一类-重点提级')),
    audit_status VARCHAR(20) NOT NULL DEFAULT '待自检'
        CHECK (audit_status IN ('待自检', '平台初审', '省局复审', '审定通过', '需整改')),
    check_anti_vulgar INTEGER NOT NULL DEFAULT 1 CHECK (check_anti_vulgar IN (0,1)),
    check_elder_friendly INTEGER NOT NULL DEFAULT 1 CHECK (check_elder_friendly IN (0,1)),
    check_minor_safe INTEGER NOT NULL DEFAULT 1 CHECK (check_minor_safe IN (0,1)),
    check_no_addiction INTEGER NOT NULL DEFAULT 1 CHECK (check_no_addiction IN (0,1)),
    ai_proof_console INTEGER NOT NULL DEFAULT 0 CHECK (ai_proof_console IN (0, 1)),
    ai_proof_assets INTEGER NOT NULL DEFAULT 0 CHECK (ai_proof_assets IN (0, 1)),
    ai_proof_prompts INTEGER NOT NULL DEFAULT 0 CHECK (ai_proof_prompts IN (0, 1)),
    ai_proof_clips INTEGER NOT NULL DEFAULT 0 CHECK (ai_proof_clips IN (0, 1)),
    ai_proof_ref VARCHAR(80) NOT NULL DEFAULT '' CHECK (length(ai_proof_ref) <= 80),
    reviewer VARCHAR(60) NOT NULL DEFAULT '待指派',
    review_notes TEXT NOT NULL DEFAULT '',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- UNIQUE 已为 drama_id 建立唯一索引
CREATE INDEX idx_compliance_status ON compliance_audits(audit_status);

-- 6. 分账回款明细，账期与实际登记日期分别记录
CREATE TABLE revenue_entries (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    drama_id INTEGER NOT NULL REFERENCES dramas(id) ON DELETE CASCADE,
    settlement_month VARCHAR(7) NOT NULL CHECK (
        settlement_month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
        AND substr(settlement_month, 1, 4) <> '0000'
        AND substr(settlement_month, 6) BETWEEN '01' AND '12'
    ),
    channel_type VARCHAR(30) NOT NULL CHECK (channel_type IN ('IAA广告分账', '保底买断', '阶梯激励', '版权二轮')),
    amount REAL NOT NULL CHECK (amount > 0 AND amount <= 50000 AND amount = round(amount, 2)),
    status VARCHAR(20) NOT NULL DEFAULT '已到账' CHECK (status IN ('已到账', '对账中')),
    settled_date DATE NOT NULL,
    handler VARCHAR(60) NOT NULL CHECK (length(trim(handler)) BETWEEN 1 AND 60),
    voucher_note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_revenue_drama_month ON revenue_entries(drama_id, settlement_month);
CREATE INDEX idx_revenue_status ON revenue_entries(status);

-- 7. 业务变更审计，删除项目仍保留变更当时的编号和标题
CREATE TABLE audit_logs (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    drama_id INTEGER REFERENCES dramas(id) ON DELETE SET NULL,
    drama_code VARCHAR(32) NOT NULL DEFAULT '',
    drama_title VARCHAR(120) NOT NULL DEFAULT '',
    entity_type VARCHAR(20) NOT NULL CHECK (entity_type IN ('drama', 'studio', 'schedule', 'budget', 'compliance', 'revenue')),
    action VARCHAR(20) NOT NULL CHECK (action IN ('create', 'update', 'delete', 'status_change', 'tier_escalated')),
    actor VARCHAR(60) NOT NULL,
    summary TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at);
CREATE INDEX idx_audit_logs_drama_id ON audit_logs(drama_id);

-- 常用检索与聚合索引
CREATE INDEX idx_dramas_ai_duration ON dramas(has_ai_content, min_episode_seconds);
CREATE INDEX idx_dramas_studio_id ON dramas(studio_id);
CREATE INDEX idx_dramas_genre_stage ON dramas(genre, stage);
CREATE INDEX idx_dramas_release_date ON dramas(release_date);
CREATE INDEX idx_schedules_drama_status ON shoot_schedules(drama_id, status);
CREATE INDEX idx_schedules_date ON shoot_schedules(shoot_date);
CREATE INDEX idx_budget_drama_category ON budget_entries(drama_id, category);
CREATE INDEX idx_budget_spent_date ON budget_entries(spent_date);
