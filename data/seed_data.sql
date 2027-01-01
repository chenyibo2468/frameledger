-- ============================================================================
-- 《帧序 · FrameLedger》红果微短剧全周期制片与分账洞察系统
-- 合规原创仿真演示数据集（10 家厂牌 · 28 部红果微短剧 · 102 条通告 · 156 条成本流水 · 28 条合规档案 · 66 笔回款 · 28 条变更审计）
-- 说明：基于微短剧行业公开体量与制片成本口径原创构造，不含任何真实个人隐私或商业机密。
-- ============================================================================

PRAGMA foreign_keys = ON;
SAVEPOINT seed_data;

-- ----------------------------------------------------------------------------
-- 1. 承制厂牌与主创团队 (studios: 10 条)
-- ----------------------------------------------------------------------------
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('星澜竖屏工坊', '周明远', '林致远', '浙江·横店', 'S', 'prod-xinglan@demo-studio.cn', '深耕古装权谋与高质感女频微短剧，横店常驻双摄制组');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('长安微剧社', '苏婉清', '陈叙白', '陕西·西安', 'S', 'prod-changan@demo-studio.cn', '西安头部爆款厂牌，擅长年代轻喜与强反转悬疑题材');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('中原竖屏影业', '陆景深', '赵启明', '河南·郑州', 'S', 'prod-zhongyuan@demo-studio.cn', '高效率工业化承制基地，7天高效完拍体系标杆');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('京华光影制片厂', '沈知意', '许景行', '北京·朝阳', 'A', 'prod-jinghua@demo-studio.cn', '专注都市职场现实与精品甜宠，强于剧本节奏打磨');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('钱塘星火传媒', '顾念安', '叶知秋', '浙江·杭州', 'A', 'prod-qiantang@demo-studio.cn', '投流素材与红果端内运营能力突出，高转化女频团队');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('锦官城短剧实验室', '程墨轩', '唐思源', '四川·成都', 'A', 'prod-jinguan@demo-studio.cn', '擅长轻喜剧与生活化群像，制作成本控制极为稳健');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('姑苏映象工场', '白若曦', '温庭筠', '江苏·苏州', 'A', 'prod-gusu@demo-studio.cn', '民国悬疑与江南实景美学专长，美术置景口碑优良');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('海河新锐影像', '韩承志', '郭子昂', '天津·滨海', 'A', 'prod-haihe@demo-studio.cn', '都市逆袭与商战爽剧主力承制方，节奏明快');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('岭南云帆影视', '梁嘉豪', '何俊哲', '广东·广州', 'B', 'prod-lingnan@demo-studio.cn', '新锐快节奏竖屏团队，主攻轻体量甜宠试水项目');
INSERT INTO studios (name, producer, lead_director, city, tier, contact, notes) VALUES ('鹭岛青禾文化', '林夏末', '江屿川', '福建·厦门', 'B', 'prod-ludao@demo-studio.cn', '海滨现代实景取景优势明显，适合现代都市与青春题材');

-- ----------------------------------------------------------------------------
-- 2. 红果微短剧项目主表 (dramas: 28 条)
-- ----------------------------------------------------------------------------
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-01', '凤诏无声：嫡女掌局录', '古装权谋', '女频', 86, '已收官', '2026-03-10', '2026-04-12', 88.00, 7420, 312, 368.50, 1, '落魄太傅嫡女借一纸残诏入局中枢，步步拆解朝堂旧案，86集高密反转刷新春季古装口碑。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-02', '我在八零年代开国营饭店', '年代轻喜', '全龄', 80, '已收官', '2026-03-22', '2026-04-26', 54.00, 6890, 295, 274.00, 2, '现代餐饮研发总监穿回1984年胡同口，凭一道改良锅包肉盘活濒危国营食堂，笑泪交织。', 'amber');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-03', '盛夏晚风寄星河', '甜宠', '女频', 72, '已收官', '2026-04-06', '2026-05-10', 46.00, 5640, 248, 196.40, 5, '天文台女研究员与冷面建筑师因一场观测站改建结缘，克制拉扯中呈现治愈系海滨甜恋。', 'jade');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-04', '重返二十岁：财务总监翻盘记', '都市逆袭', '男频', 92, '已收官', '2026-04-18', '2026-05-24', 62.00, 6310, 214, 241.80, 3, '被合伙人做局背锅的资深审计师重生回上市前夜，用三份底稿逆转资本棋局。', 'ink');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-05', '雾锁第七号当铺', '悬疑反转', '全龄', 68, '已收官', '2026-05-03', '2026-06-08', 74.00, 6950, 276, 305.20, 7, '民国雨夜当铺每收一件旧物便揭开一桩陈年失踪案，单元套主线，终局三连反转封神。', 'slate');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-06', '工位之外：公关危机七十二小时', '职场现实', '全龄', 64, '已收官', '2026-05-16', '2026-06-21', 52.00, 4120, 142, 118.60, 4, '大厂危机公关团队在新品发布前夕遭遇舆论围剿，真实拆解职场博弈与专业底线。', 'ink');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-07', '错嫁后我靠古籍修复爆红全网', '甜宠', '女频', 82, '已收官', '2026-06-02', '2026-07-09', 58.00, 7680, 344, 342.00, 4, '非遗古籍修复师替嫁豪门后专心搞事业，直播修缮孤本意外出圈，夫妻先婚后爱双向奔赴。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-08', '孤帆破浪：商海盲盒继承人', '都市逆袭', '男频', 96, '已收官', '2026-06-15', '2026-07-23', 68.00, 3580, 108, 61.50, 8, '退伍供应链经理隐姓埋名接手濒危物流集团，因外景转场频繁导致超支，商业回报承压。', 'ochre');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-09', '长夜未央：东宫密档', '古装权谋', '男频', 90, '已收官', '2026-07-04', '2026-08-14', 95.00, 7850, 356, 412.60, 1, '寒门御史奉旨彻查漕运亏空，层层抽丝剥茧直指东宫旧部，暑期档红果热榜蝉联十二日。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-10', '九零大院的金牌红娘', '年代轻喜', '女频', 76, '已收官', '2026-07-19', '2026-08-27', 48.00, 6120, 263, 218.50, 6, '纺织厂家属院热心姑娘靠精准观察促成七对欢喜冤家，顺带收获青梅竹马工程师告白。', 'amber');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-11', '镜中无谎：心理侧写师手记', '悬疑反转', '全龄', 70, '已收官', '2026-08-05', '2026-09-12', 72.00, 5890, 229, 206.40, 2, '微表情专家受邀协助侦破密室遗嘱失窃案，每集留白钩子拉满完播率。', 'slate');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-12', '请回答，三十岁的前厅经理', '职场现实', '女频', 60, '已收官', '2026-08-18', '2026-09-25', 45.00, 2940, 86, 44.20, 9, '精品酒店经理在并购潮中坚守服务温度，节奏偏舒缓导致前十集付费及广告留存偏弱。', 'slate');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-13', '满城春色归卿手', '古装权谋', '女频', 84, '红果热播', '2026-09-02', '2026-10-05', 82.00, 7290, 318, 298.00, 1, '江南丝绸世家庶女执掌织造局账本，在皇商竞标中借巧思与算学反杀世家垄断。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-14', '闪婚对象竟是甲方总工', '甜宠', '女频', 78, '红果热播', '2026-09-14', '2026-10-19', 49.00, 6540, 289, 224.60, 5, '独立室内设计师为应对催婚协议闪婚，次日竞标会上却发现甲方首席评审正是新婚丈夫。', 'jade');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-15', '寒门匠心：老字号翻身战', '都市逆袭', '全龄', 88, '红果热播', '2026-09-26', '2026-11-02', 60.00, 6080, 241, 212.00, 3, '百年制瓷老字号面临外资收购，青年非遗传承人用新零售与国潮设计打赢口碑翻身仗。', 'ochre');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-16', '倒计时七日：雪夜列车谜案', '悬疑反转', '男频', 66, '红果热播', '2026-10-08', '2026-11-14', 76.00, 6720, 258, 246.80, 7, '暴雪停运的跨省夜车上十二名乘客各怀秘密，封闭空间高密度推理引爆晚间追剧热潮。', 'ink');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-17', '小巷暖烟火：七零修表匠', '年代轻喜', '全龄', 74, '红果热播', '2026-10-19', '2026-11-26', 46.00, 5830, 232, 189.40, 2, '手艺精湛的修表师傅守着胡同小铺见证邻里悲欢，细腻复刻七十年代器物与温情。', 'amber');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-18', '律政新手村：实习生反杀实录', '职场现实', '女频', 72, '红果热播', '2026-10-29', '2026-12-06', 55.00, 5360, 198, 168.00, 4, '红圈所菜鸟律师连遇棘手知识产权案，凭扎实取证在合伙人晋升考中逆风突围。', 'jade');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-19', '月落乌啼：御膳房小厨娘', '甜宠', '女频', 80, '红果热播', '2026-11-07', '2026-12-15', 64.00, 6980, 304, 238.50, 6, '现代美食博主意外穿成御膳房烧火丫头，凭一碗蟹粉狮子头俘获挑食冷面王爷。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-20', '破局者：芯片实验室风云', '都市逆袭', '男频', 85, '投流测试', '2026-11-12', '2026-12-19', 66.00, 3120, 94, 58.20, 8, '海归算法工程师接手边缘研发线，72小时攻克流片瓶颈，目前红果端内前15集测试转化优异。', 'ink');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-21', '江南烟雨录：绣娘谜局', '古装权谋', '女频', 82, '投流测试', '2026-11-16', '2026-12-21', 79.00, 3490, 118, 64.00, 7, '苏绣传人从一幅失传双面绣中发现家族灭门线索，精良服化道带出高点击投流素材。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-22', '海风吹过第七次心动', '甜宠', '女频', 68, '投流测试', '2026-11-20', '2026-12-22', 42.00, 2680, 82, 39.50, 10, '厦门鼓浪屿民宿主理人与返乡咖啡烘焙师的轻甜日常，画面清新但前期冲突正在精剪提速。', 'jade');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-23', '铁轨尽头的秘密证人', '悬疑反转', '全龄', 72, '后期剪辑', '2026-11-25', NULL, 70.00, 0, 0, 0.00, 2, '退役刑警与年轻记者顺着一盘旧磁带追查二十年前旧案，目前正处精剪与杜比混音阶段。', 'slate');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-24', '全能保姆竟是退休女首富', '都市逆袭', '女频', 86, '后期剪辑', '2026-11-29', NULL, 56.00, 0, 0, 0.00, 3, '隐退女企业家匿名体验基层生活，顺手替受欺负的年轻夫妇整顿职场与家庭内耗。', 'ochre');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-25', '锦衣暗卫：京城除夕夜', '古装权谋', '男频', 90, '开机拍摄', '2026-12-16', NULL, 92.00, 0, 0, 0.00, 1, '除夕灯会刺杀案牵出十二时辰极限破局，横店夜景实拍高强度推进中，部分雨戏小幅延期。', 'cinnabar');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-26', '八零供销社的甜蜜账本', '年代轻喜', '女频', 76, '开机拍摄', '2026-12-18', NULL, 50.00, 0, 0, 0.00, 6, '算盘高手姑娘在县城供销社整治假货顺便拐回退伍兵哥哥，成都怀旧实景基地热拍中。', 'amber');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-27', '投行实习生的逆袭日志', '职场现实', '全龄', 68, '开机拍摄', '2026-12-19', NULL, 58.00, 0, 0, 0.00, 4, '围绕真实IPO尽调现场展开的快节奏职场群像剧，北京CBD实景办公楼日夜连轴拍摄。', 'ink');
INSERT INTO dramas (drama_code, title, genre, channel, episodes, stage, start_date, release_date, budget_planned, hongguo_heat, favorites_count, revenue_actual, studio_id, logline, cover_palette) VALUES ('HG-2026-28', '星河入怀：语音主播恋爱指南', '甜宠', '女频', 74, '筹备立项', '2027-01-05', NULL, 44.00, 0, 0, 0.00, 9, '声控编辑与顶流配音演员线上互怼线下掉马，已完成剧本终稿审定与核心主演试镜。', 'jade');

-- ----------------------------------------------------------------------------
-- 3. 分日拍摄通告与节点排期 (shoot_schedules)
-- ----------------------------------------------------------------------------
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (1, 1, '2026-03-10', '01-22场', '秦王宫大殿西侧棚', '周统筹', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (1, 4, '2026-03-13', '23-48场', '江南水乡夜戏外景', '许执导', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (1, 7, '2026-03-16', '49-68场', '春秋唐园御书房实景', '陈制片', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (1, 9, '2026-03-18', '69-86场', '横店清明上河图内景', '唐副导', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (2, 1, '2026-03-22', '01-22场', '老纺织厂大礼堂实景', '许执导', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (2, 4, '2026-03-25', '23-48场', '城郊供销社复原棚', '陈制片', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (2, 7, '2026-03-28', '49-68场', '怀旧国营家属院A区', '唐副导', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (2, 9, '2026-03-30', '69-80场', '八零年代红砖商业街', '何统筹', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (3, 1, '2026-04-06', '01-22场', '老洋房精品咖啡馆', '陈制片', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (3, 4, '2026-04-09', '23-48场', '海滨玻璃书屋实景', '唐副导', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (3, 7, '2026-04-12', '49-68场', '现代轻奢样板间B棚', '何统筹', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (3, 9, '2026-04-14', '69-72场', '城市艺术中心露台', '赵场记', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (4, 1, '2026-04-18', '01-22场', 'CBD甲级写字楼42层', '唐副导', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (4, 4, '2026-04-21', '23-48场', '滨海游艇会所外景', '何统筹', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (4, 7, '2026-04-24', '49-68场', '现代科创产业园中庭', '赵场记', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (4, 9, '2026-04-26', '69-92场', '五星酒店宴会厅实景', '吴执行', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (5, 1, '2026-05-03', '01-22场', '姑苏老宅天井雨景棚', '何统筹', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (5, 4, '2026-05-06', '23-48场', '复古档案室与审讯棚', '赵场记', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (5, 7, '2026-05-09', '49-58场', '城郊旧仓库夜戏外景', '吴执行', '延期', '当时因外景转场降雨延期半日补拍');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (5, 9, '2026-05-11', '59-68场', '民国老火车站2号月台', '林场记', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (6, 1, '2026-05-16', '01-22场', '高端精品酒店大堂', '赵场记', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (6, 4, '2026-05-19', '23-48场', '科技园区开放办公区', '吴执行', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (6, 7, '2026-05-22', '49-56场', '金融街律所会议室', '林场记', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (6, 9, '2026-05-24', '57-64场', '传媒中心演播厅外景', '周统筹', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (7, 1, '2026-06-02', '01-22场', '老洋房精品咖啡馆', '吴执行', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (7, 4, '2026-06-05', '23-48场', '海滨玻璃书屋实景', '林场记', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (7, 7, '2026-06-08', '49-68场', '现代轻奢样板间B棚', '周统筹', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (7, 9, '2026-06-10', '69-82场', '城市艺术中心露台', '许执导', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (8, 1, '2026-06-15', '01-22场', 'CBD甲级写字楼42层', '林场记', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (8, 4, '2026-06-18', '23-48场', '滨海游艇会所外景', '周统筹', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (8, 7, '2026-06-21', '49-68场', '现代科创产业园中庭', '许执导', '延期', '当时因外景转场降雨延期半日补拍');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (8, 9, '2026-06-23', '69-96场', '五星酒店宴会厅实景', '陈制片', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (9, 1, '2026-07-04', '01-22场', '秦王宫大殿西侧棚', '周统筹', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (9, 4, '2026-07-07', '23-48场', '江南水乡夜戏外景', '许执导', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (9, 7, '2026-07-10', '49-68场', '春秋唐园御书房实景', '陈制片', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (9, 9, '2026-07-12', '69-90场', '横店清明上河图内景', '唐副导', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (10, 1, '2026-07-19', '01-22场', '老纺织厂大礼堂实景', '许执导', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (10, 4, '2026-07-22', '23-48场', '城郊供销社复原棚', '陈制片', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (10, 7, '2026-07-25', '49-68场', '怀旧国营家属院A区', '唐副导', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (10, 9, '2026-07-27', '69-76场', '八零年代红砖商业街', '何统筹', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (11, 1, '2026-08-05', '01-22场', '城郊旧仓库夜戏外景', '陈制片', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (11, 4, '2026-08-08', '23-48场', '民国老火车站2号月台', '唐副导', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (11, 7, '2026-08-11', '49-68场', '姑苏老宅天井雨景棚', '何统筹', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (11, 9, '2026-08-13', '69-70场', '复古档案室与审讯棚', '赵场记', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (12, 1, '2026-08-18', '01-22场', '金融街律所会议室', '唐副导', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (12, 4, '2026-08-21', '23-48场', '传媒中心演播厅外景', '何统筹', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (12, 7, '2026-08-24', '49-54场', '高端精品酒店大堂', '赵场记', '延期', '当时因外景转场降雨延期半日补拍');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (12, 9, '2026-08-26', '55-60场', '科技园区开放办公区', '吴执行', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (13, 1, '2026-09-02', '01-22场', '秦王宫大殿西侧棚', '何统筹', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (13, 4, '2026-09-05', '23-48场', '江南水乡夜戏外景', '赵场记', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (13, 7, '2026-09-08', '49-68场', '春秋唐园御书房实景', '吴执行', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (13, 9, '2026-09-10', '69-84场', '横店清明上河图内景', '林场记', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (14, 1, '2026-09-14', '01-22场', '城市艺术中心露台', '赵场记', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (14, 4, '2026-09-17', '23-48场', '老洋房精品咖啡馆', '吴执行', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (14, 7, '2026-09-20', '49-68场', '海滨玻璃书屋实景', '林场记', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (14, 9, '2026-09-22', '69-78场', '现代轻奢样板间B棚', '周统筹', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (15, 1, '2026-09-26', '01-22场', '五星酒店宴会厅实景', '吴执行', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (15, 4, '2026-09-29', '23-48场', 'CBD甲级写字楼42层', '林场记', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (15, 7, '2026-10-02', '49-68场', '滨海游艇会所外景', '周统筹', '已杀青', '关键情绪爆发戏高效过审');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (15, 9, '2026-10-04', '69-88场', '现代科创产业园中庭', '许执导', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (16, 1, '2026-10-08', '01-22场', '民国老火车站2号月台', '林场记', '已杀青', '黄金前三集重点机位一次过');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (16, 4, '2026-10-11', '23-48场', '姑苏老宅天井雨景棚', '周统筹', '已杀青', '中段主线剧情高密拍摄收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (16, 7, '2026-10-14', '49-57场', '复古档案室与审讯棚', '许执导', '延期', '当时因外景转场降雨延期半日补拍');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (16, 9, '2026-10-16', '58-66场', '城郊旧仓库夜戏外景', '陈制片', '已杀青', '大结局双版本收尾杀青，顺利交片');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (17, 1, '2026-10-19', '01-26场', '八零年代红砖商业街', '周统筹', '已杀青', '首日开机顺利，服化道验收达标');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (17, 5, '2026-10-23', '27-56场', '老纺织厂大礼堂实景', '许执导', '已杀青', '多线对手戏按日通告准点完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (17, 8, '2026-10-26', '57-74场', '城郊供销社复原棚', '陈制片', '已杀青', '全剧准期杀青并进入粗剪流程');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (18, 1, '2026-10-29', '01-26场', '高端精品酒店大堂', '许执导', '已杀青', '首日开机顺利，服化道验收达标');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (18, 5, '2026-11-02', '27-56场', '科技园区开放办公区', '陈制片', '已杀青', '多线对手戏按日通告准点完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (18, 8, '2026-11-05', '57-72场', '金融街律所会议室', '唐副导', '已杀青', '全剧准期杀青并进入粗剪流程');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (19, 1, '2026-11-07', '01-26场', '老洋房精品咖啡馆', '陈制片', '已杀青', '首日开机顺利，服化道验收达标');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (19, 5, '2026-11-11', '27-56场', '海滨玻璃书屋实景', '唐副导', '已杀青', '多线对手戏按日通告准点完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (19, 8, '2026-11-14', '57-80场', '现代轻奢样板间B棚', '何统筹', '已杀青', '全剧准期杀青并进入粗剪流程');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (20, 1, '2026-11-12', '01-24场', 'CBD甲级写字楼42层', '唐副导', '已杀青', '开篇强钩子三集重点精拍完结');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (20, 4, '2026-11-15', '25-50场', '滨海游艇会所外景', '何统筹', '已杀青', '中段反转密集拍摄按期完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (20, 8, '2026-11-19', '51-85场', '现代科创产业园中庭', '赵场记', '已杀青', '全剧杀青宴，素材当日交付剪辑组');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (21, 1, '2026-11-16', '01-24场', '秦王宫大殿西侧棚', '何统筹', '已杀青', '开篇强钩子三集重点精拍完结');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (21, 4, '2026-11-19', '25-50场', '江南水乡夜戏外景', '赵场记', '已杀青', '中段反转密集拍摄按期完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (21, 8, '2026-11-23', '51-82场', '春秋唐园御书房实景', '吴执行', '已杀青', '全剧杀青宴，素材当日交付剪辑组');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (22, 1, '2026-11-20', '01-24场', '城市艺术中心露台', '赵场记', '已杀青', '开篇强钩子三集重点精拍完结');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (22, 4, '2026-11-23', '25-50场', '老洋房精品咖啡馆', '吴执行', '已杀青', '中段反转密集拍摄按期完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (22, 8, '2026-11-27', '51-68场', '海滨玻璃书屋实景', '林场记', '已杀青', '全剧杀青宴，素材当日交付剪辑组');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (23, 1, '2026-11-25', '01-24场', '城郊旧仓库夜戏外景', '吴执行', '已杀青', '开篇强钩子三集重点精拍完结');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (23, 4, '2026-11-28', '25-50场', '民国老火车站2号月台', '林场记', '已杀青', '中段反转密集拍摄按期完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (23, 8, '2026-12-02', '51-72场', '姑苏老宅天井雨景棚', '周统筹', '已杀青', '全剧杀青宴，素材当日交付剪辑组');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (24, 1, '2026-11-29', '01-24场', 'CBD甲级写字楼42层', '林场记', '已杀青', '开篇强钩子三集重点精拍完结');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (24, 4, '2026-12-02', '25-50场', '滨海游艇会所外景', '周统筹', '已杀青', '中段反转密集拍摄按期完成');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (24, 8, '2026-12-06', '51-86场', '现代科创产业园中庭', '许执导', '已杀青', '全剧杀青宴，素材当日交付剪辑组');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (25, 1, '2026-12-16', '01-16场', '秦王宫大殿西侧棚', '周统筹', '已杀青', '定妆开机大吉，主场景日戏顺利收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (25, 3, '2026-12-18', '17-34场', '江南水乡夜戏外景', '许执导', '已杀青', '核心冲突对手戏完成，双机位效率达标');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (25, 5, '2026-12-20', '35-52场', '春秋唐园御书房实景', '陈制片', '拍摄中', '夜戏转场密集，灯光组加班保障进度');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (25, 7, '2026-12-22', '53-70场', '横店清明上河图内景', '唐副导', '延期', '受外景天气/场地协调影响微调排期');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (26, 1, '2026-12-18', '01-16场', '老纺织厂大礼堂实景', '许执导', '已杀青', '定妆开机大吉，主场景日戏顺利收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (26, 3, '2026-12-20', '17-34场', '城郊供销社复原棚', '陈制片', '已杀青', '核心冲突对手戏完成，双机位效率达标');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (26, 5, '2026-12-22', '35-52场', '怀旧国营家属院A区', '唐副导', '拍摄中', '夜戏转场密集，灯光组加班保障进度');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (26, 7, '2026-12-24', '53-70场', '八零年代红砖商业街', '何统筹', '待拍摄', '高潮反转戏份待拍');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (27, 1, '2026-12-19', '01-16场', '科技园区开放办公区', '陈制片', '已杀青', '定妆开机大吉，主场景日戏顺利收工');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (27, 3, '2026-12-21', '17-34场', '金融街律所会议室', '唐副导', '已杀青', '核心冲突对手戏完成，双机位效率达标');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (27, 5, '2026-12-23', '35-52场', '传媒中心演播厅外景', '何统筹', '拍摄中', '夜戏转场密集，灯光组加班保障进度');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (27, 7, '2026-12-25', '53-68场', '高端精品酒店大堂', '赵场记', '延期', '受外景天气/场地协调影响微调排期');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (28, 1, '2027-01-05', '01-18场', '海滨玻璃书屋实景', '唐副导', '待拍摄', '开机筹备首日通告，待确认最终置景清单');
INSERT INTO shoot_schedules (drama_id, shoot_day, shoot_date, scene_range, location, lead_crew, status, notes) VALUES (28, 4, '2027-01-08', '19-40场', '现代轻奢样板间B棚', '何统筹', '待拍摄', '主场景连拍计划，预留替补室内棚');

-- ----------------------------------------------------------------------------
-- 4. 分项制作成本与支出流水 (budget_entries)
-- ----------------------------------------------------------------------------
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (1, '剧本版权', 11.44, 11.90, '2026-03-07', '刘制片', 'HG-2026-01-剧本核算单#011');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (1, '主演片酬', 24.64, 25.63, '2026-03-11', '赵统筹', 'HG-2026-01-主演核算单#012');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (1, '服化道置景', 16.72, 19.82, '2026-03-15', '孙会计', 'HG-2026-01-服化核算单#013');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (1, '摄影灯光器材', 12.32, 12.81, '2026-03-19', '周经理', 'HG-2026-01-摄影核算单#014');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (1, '后期剪辑特效', 13.20, 13.73, '2026-03-23', '林助理', 'HG-2026-01-后期核算单#015');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (1, '宣发投流素材', 9.68, 10.07, '2026-03-27', '王财务', 'HG-2026-01-宣发核算单#016');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (2, '剧本版权', 7.02, 6.53, '2026-03-19', '赵统筹', 'HG-2026-02-剧本核算单#021');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (2, '主演片酬', 15.12, 14.06, '2026-03-23', '孙会计', 'HG-2026-02-主演核算单#022');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (2, '服化道置景', 10.26, 9.54, '2026-03-27', '周经理', 'HG-2026-02-服化核算单#023');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (2, '摄影灯光器材', 7.56, 7.03, '2026-03-31', '林助理', 'HG-2026-02-摄影核算单#024');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (2, '后期剪辑特效', 8.10, 7.53, '2026-04-04', '王财务', 'HG-2026-02-后期核算单#025');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (2, '宣发投流素材', 5.94, 5.52, '2026-04-08', '刘制片', 'HG-2026-02-宣发核算单#026');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (3, '剧本版权', 5.98, 5.74, '2026-04-03', '孙会计', 'HG-2026-03-剧本核算单#031');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (3, '主演片酬', 12.88, 11.62, '2026-04-07', '周经理', 'HG-2026-03-主演核算单#032');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (3, '服化道置景', 8.74, 8.39, '2026-04-11', '林助理', 'HG-2026-03-服化核算单#033');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (3, '摄影灯光器材', 6.44, 6.18, '2026-04-15', '王财务', 'HG-2026-03-摄影核算单#034');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (3, '后期剪辑特效', 6.90, 6.62, '2026-04-19', '刘制片', 'HG-2026-03-后期核算单#035');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (3, '宣发投流素材', 5.06, 4.86, '2026-04-23', '赵统筹', 'HG-2026-03-宣发核算单#036');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (4, '剧本版权', 8.06, 7.82, '2026-04-15', '周经理', 'HG-2026-04-剧本核算单#041');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (4, '主演片酬', 17.36, 16.84, '2026-04-19', '林助理', 'HG-2026-04-主演核算单#042');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (4, '服化道置景', 11.78, 11.43, '2026-04-23', '王财务', 'HG-2026-04-服化核算单#043');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (4, '摄影灯光器材', 8.68, 8.42, '2026-04-27', '刘制片', 'HG-2026-04-摄影核算单#044');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (4, '后期剪辑特效', 9.30, 9.02, '2026-05-01', '赵统筹', 'HG-2026-04-后期核算单#045');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (4, '宣发投流素材', 6.82, 7.14, '2026-05-05', '孙会计', 'HG-2026-04-宣发核算单#046');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (5, '剧本版权', 9.62, 10.68, '2026-04-30', '林助理', 'HG-2026-05-剧本核算单#051');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (5, '主演片酬', 20.72, 23.00, '2026-05-04', '王财务', 'HG-2026-05-主演核算单#052');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (5, '服化道置景', 14.06, 15.61, '2026-05-08', '刘制片', 'HG-2026-05-服化核算单#053');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (5, '摄影灯光器材', 10.36, 11.50, '2026-05-12', '赵统筹', 'HG-2026-05-摄影核算单#054');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (5, '后期剪辑特效', 11.10, 13.80, '2026-05-16', '孙会计', 'HG-2026-05-后期核算单#055');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (5, '宣发投流素材', 8.14, 9.04, '2026-05-20', '周经理', 'HG-2026-05-宣发核算单#056');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (6, '剧本版权', 6.76, 6.96, '2026-05-13', '王财务', 'HG-2026-06-剧本核算单#061');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (6, '主演片酬', 14.56, 14.10, '2026-05-17', '刘制片', 'HG-2026-06-主演核算单#062');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (6, '服化道置景', 9.88, 10.18, '2026-05-21', '赵统筹', 'HG-2026-06-服化核算单#063');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (6, '摄影灯光器材', 7.28, 7.50, '2026-05-25', '孙会计', 'HG-2026-06-摄影核算单#064');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (6, '后期剪辑特效', 7.80, 8.03, '2026-05-29', '周经理', 'HG-2026-06-后期核算单#065');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (6, '宣发投流素材', 5.72, 5.89, '2026-06-02', '林助理', 'HG-2026-06-宣发核算单#066');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (7, '剧本版权', 7.54, 7.16, '2026-05-30', '刘制片', 'HG-2026-07-剧本核算单#071');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (7, '主演片酬', 16.24, 15.43, '2026-06-03', '赵统筹', 'HG-2026-07-主演核算单#072');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (7, '服化道置景', 11.02, 10.47, '2026-06-07', '孙会计', 'HG-2026-07-服化核算单#073');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (7, '摄影灯光器材', 8.12, 7.71, '2026-06-11', '周经理', 'HG-2026-07-摄影核算单#074');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (7, '后期剪辑特效', 8.70, 8.26, '2026-06-15', '林助理', 'HG-2026-07-后期核算单#075');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (7, '宣发投流素材', 6.38, 6.06, '2026-06-19', '王财务', 'HG-2026-07-宣发核算单#076');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (8, '剧本版权', 8.84, 10.52, '2026-06-12', '赵统筹', 'HG-2026-08-剧本核算单#081');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (8, '主演片酬', 19.04, 22.66, '2026-06-16', '孙会计', 'HG-2026-08-主演核算单#082');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (8, '服化道置景', 12.92, 15.37, '2026-06-20', '周经理', 'HG-2026-08-服化核算单#083');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (8, '摄影灯光器材', 9.52, 11.33, '2026-06-24', '林助理', 'HG-2026-08-摄影核算单#084');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (8, '后期剪辑特效', 10.20, 12.14, '2026-06-28', '王财务', 'HG-2026-08-后期核算单#085');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (8, '宣发投流素材', 7.48, 9.61, '2026-07-02', '刘制片', 'HG-2026-08-宣发核算单#086');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (9, '剧本版权', 12.35, 13.09, '2026-07-01', '孙会计', 'HG-2026-09-剧本核算单#091');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (9, '主演片酬', 26.60, 26.50, '2026-07-05', '周经理', 'HG-2026-09-主演核算单#092');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (9, '服化道置景', 18.05, 21.81, '2026-07-09', '林助理', 'HG-2026-09-服化核算单#093');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (9, '摄影灯光器材', 13.30, 14.10, '2026-07-13', '王财务', 'HG-2026-09-摄影核算单#094');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (9, '后期剪辑特效', 14.25, 15.11, '2026-07-17', '刘制片', 'HG-2026-09-后期核算单#095');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (9, '宣发投流素材', 10.45, 11.08, '2026-07-21', '赵统筹', 'HG-2026-09-宣发核算单#096');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (10, '剧本版权', 6.24, 5.68, '2026-07-16', '周经理', 'HG-2026-10-剧本核算单#101');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (10, '主演片酬', 13.44, 12.23, '2026-07-20', '林助理', 'HG-2026-10-主演核算单#102');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (10, '服化道置景', 9.12, 8.30, '2026-07-24', '王财务', 'HG-2026-10-服化核算单#103');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (10, '摄影灯光器材', 6.72, 6.12, '2026-07-28', '刘制片', 'HG-2026-10-摄影核算单#104');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (10, '后期剪辑特效', 7.20, 6.55, '2026-08-01', '赵统筹', 'HG-2026-10-后期核算单#105');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (10, '宣发投流素材', 5.28, 4.80, '2026-08-05', '孙会计', 'HG-2026-10-宣发核算单#106');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (11, '剧本版权', 9.36, 10.11, '2026-08-02', '林助理', 'HG-2026-11-剧本核算单#111');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (11, '主演片酬', 20.16, 21.77, '2026-08-06', '王财务', 'HG-2026-11-主演核算单#112');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (11, '服化道置景', 13.68, 14.77, '2026-08-10', '刘制片', 'HG-2026-11-服化核算单#113');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (11, '摄影灯光器材', 10.08, 10.89, '2026-08-14', '赵统筹', 'HG-2026-11-摄影核算单#114');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (11, '后期剪辑特效', 10.80, 13.06, '2026-08-18', '孙会计', 'HG-2026-11-后期核算单#115');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (11, '宣发投流素材', 7.92, 8.55, '2026-08-22', '周经理', 'HG-2026-11-宣发核算单#116');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (12, '剧本版权', 5.85, 6.73, '2026-08-15', '王财务', 'HG-2026-12-剧本核算单#121');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (12, '主演片酬', 12.60, 13.62, '2026-08-19', '刘制片', 'HG-2026-12-主演核算单#122');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (12, '服化道置景', 8.55, 9.83, '2026-08-23', '赵统筹', 'HG-2026-12-服化核算单#123');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (12, '摄影灯光器材', 6.30, 7.24, '2026-08-27', '孙会计', 'HG-2026-12-摄影核算单#124');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (12, '后期剪辑特效', 6.75, 7.76, '2026-08-31', '周经理', 'HG-2026-12-后期核算单#125');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (12, '宣发投流素材', 4.95, 5.69, '2026-09-04', '林助理', 'HG-2026-12-宣发核算单#126');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (13, '剧本版权', 10.66, 10.45, '2026-08-30', '刘制片', 'HG-2026-13-剧本核算单#131');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (13, '主演片酬', 22.96, 22.50, '2026-09-03', '赵统筹', 'HG-2026-13-主演核算单#132');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (13, '服化道置景', 15.58, 17.41, '2026-09-07', '孙会计', 'HG-2026-13-服化核算单#133');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (13, '摄影灯光器材', 11.48, 11.25, '2026-09-11', '周经理', 'HG-2026-13-摄影核算单#134');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (13, '后期剪辑特效', 12.30, 12.05, '2026-09-15', '林助理', 'HG-2026-13-后期核算单#135');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (13, '宣发投流素材', 9.02, 8.84, '2026-09-19', '王财务', 'HG-2026-13-宣发核算单#136');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (14, '剧本版权', 6.37, 5.99, '2026-09-11', '赵统筹', 'HG-2026-14-剧本核算单#141');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (14, '主演片酬', 13.72, 12.90, '2026-09-15', '孙会计', 'HG-2026-14-主演核算单#142');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (14, '服化道置景', 9.31, 8.75, '2026-09-19', '周经理', 'HG-2026-14-服化核算单#143');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (14, '摄影灯光器材', 6.86, 6.45, '2026-09-23', '林助理', 'HG-2026-14-摄影核算单#144');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (14, '后期剪辑特效', 7.35, 6.91, '2026-09-27', '王财务', 'HG-2026-14-后期核算单#145');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (14, '宣发投流素材', 5.39, 5.07, '2026-10-01', '刘制片', 'HG-2026-14-宣发核算单#146');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (15, '剧本版权', 7.80, 7.49, '2026-09-23', '孙会计', 'HG-2026-15-剧本核算单#151');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (15, '主演片酬', 16.80, 15.16, '2026-09-27', '周经理', 'HG-2026-15-主演核算单#152');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (15, '服化道置景', 11.40, 10.94, '2026-10-01', '林助理', 'HG-2026-15-服化核算单#153');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (15, '摄影灯光器材', 8.40, 8.06, '2026-10-05', '王财务', 'HG-2026-15-摄影核算单#154');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (15, '后期剪辑特效', 9.00, 8.64, '2026-10-09', '刘制片', 'HG-2026-15-后期核算单#155');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (15, '宣发投流素材', 6.60, 6.84, '2026-10-13', '赵统筹', 'HG-2026-15-宣发核算单#156');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (16, '剧本版权', 9.88, 10.77, '2026-10-05', '周经理', 'HG-2026-16-剧本核算单#161');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (16, '主演片酬', 21.28, 23.20, '2026-10-09', '林助理', 'HG-2026-16-主演核算单#162');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (16, '服化道置景', 14.44, 15.74, '2026-10-13', '王财务', 'HG-2026-16-服化核算单#163');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (16, '摄影灯光器材', 10.64, 11.60, '2026-10-17', '刘制片', 'HG-2026-16-摄影核算单#164');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (16, '后期剪辑特效', 11.40, 13.92, '2026-10-21', '赵统筹', 'HG-2026-16-后期核算单#165');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (16, '宣发投流素材', 8.36, 9.11, '2026-10-25', '孙会计', 'HG-2026-16-宣发核算单#166');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (17, '剧本版权', 5.98, 5.50, '2026-10-16', '林助理', 'HG-2026-17-剧本核算单#171');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (17, '主演片酬', 12.88, 11.85, '2026-10-20', '王财务', 'HG-2026-17-主演核算单#172');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (17, '服化道置景', 8.74, 8.04, '2026-10-24', '刘制片', 'HG-2026-17-服化核算单#173');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (17, '摄影灯光器材', 6.44, 5.92, '2026-10-28', '赵统筹', 'HG-2026-17-摄影核算单#174');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (17, '后期剪辑特效', 6.90, 6.35, '2026-11-01', '孙会计', 'HG-2026-17-后期核算单#175');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (17, '宣发投流素材', 5.06, 4.66, '2026-11-05', '周经理', 'HG-2026-17-宣发核算单#176');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (18, '剧本版权', 7.15, 7.08, '2026-10-26', '王财务', 'HG-2026-18-剧本核算单#181');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (18, '主演片酬', 15.40, 14.33, '2026-10-30', '刘制片', 'HG-2026-18-主演核算单#182');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (18, '服化道置景', 10.45, 10.35, '2026-11-03', '赵统筹', 'HG-2026-18-服化核算单#183');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (18, '摄影灯光器材', 7.70, 7.62, '2026-11-07', '孙会计', 'HG-2026-18-摄影核算单#184');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (18, '后期剪辑特效', 8.25, 8.17, '2026-11-11', '周经理', 'HG-2026-18-后期核算单#185');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (18, '宣发投流素材', 6.05, 5.99, '2026-11-15', '林助理', 'HG-2026-18-宣发核算单#186');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (19, '剧本版权', 8.32, 8.07, '2026-11-04', '刘制片', 'HG-2026-19-剧本核算单#191');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (19, '主演片酬', 17.92, 17.38, '2026-11-08', '赵统筹', 'HG-2026-19-主演核算单#192');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (19, '服化道置景', 12.16, 11.80, '2026-11-12', '孙会计', 'HG-2026-19-服化核算单#193');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (19, '摄影灯光器材', 8.96, 8.69, '2026-11-16', '周经理', 'HG-2026-19-摄影核算单#194');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (19, '后期剪辑特效', 9.60, 9.31, '2026-11-20', '林助理', 'HG-2026-19-后期核算单#195');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (19, '宣发投流素材', 7.04, 6.83, '2026-11-24', '王财务', 'HG-2026-19-宣发核算单#196');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (20, '剧本版权', 8.58, 8.41, '2026-11-09', '赵统筹', 'HG-2026-20-剧本核算单#201');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (20, '主演片酬', 18.48, 18.11, '2026-11-13', '孙会计', 'HG-2026-20-主演核算单#202');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (20, '服化道置景', 12.54, 12.29, '2026-11-17', '周经理', 'HG-2026-20-服化核算单#203');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (20, '摄影灯光器材', 9.24, 9.06, '2026-11-21', '林助理', 'HG-2026-20-摄影核算单#204');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (20, '后期剪辑特效', 9.90, 9.70, '2026-11-25', '王财务', 'HG-2026-20-后期核算单#205');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (20, '宣发投流素材', 7.26, 7.68, '2026-11-29', '刘制片', 'HG-2026-20-宣发核算单#206');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (21, '剧本版权', 10.27, 11.61, '2026-11-13', '孙会计', 'HG-2026-21-剧本核算单#211');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (21, '主演片酬', 22.12, 23.50, '2026-11-17', '周经理', 'HG-2026-21-主演核算单#212');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (21, '服化道置景', 15.01, 19.34, '2026-11-21', '林助理', 'HG-2026-21-服化核算单#213');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (21, '摄影灯光器材', 11.06, 12.50, '2026-11-25', '王财务', 'HG-2026-21-摄影核算单#214');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (21, '后期剪辑特效', 11.85, 13.39, '2026-11-29', '刘制片', 'HG-2026-21-后期核算单#215');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (21, '宣发投流素材', 8.69, 9.82, '2026-12-03', '赵统筹', 'HG-2026-21-宣发核算单#216');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (22, '剧本版权', 5.46, 5.19, '2026-11-17', '周经理', 'HG-2026-22-剧本核算单#221');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (22, '主演片酬', 11.76, 11.17, '2026-11-21', '林助理', 'HG-2026-22-主演核算单#222');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (22, '服化道置景', 7.98, 7.58, '2026-11-25', '王财务', 'HG-2026-22-服化核算单#223');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (22, '摄影灯光器材', 5.88, 5.59, '2026-11-29', '刘制片', 'HG-2026-22-摄影核算单#224');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (22, '后期剪辑特效', 6.30, 5.98, '2026-12-03', '赵统筹', 'HG-2026-22-后期核算单#225');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (22, '宣发投流素材', 4.62, 4.39, '2026-12-07', '孙会计', 'HG-2026-22-宣发核算单#226');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (23, '剧本版权', 9.10, 9.00, '2026-11-22', '林助理', 'HG-2026-23-剧本核算单#231');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (23, '主演片酬', 19.60, 19.38, '2026-11-26', '王财务', 'HG-2026-23-主演核算单#232');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (23, '服化道置景', 13.30, 13.15, '2026-11-30', '刘制片', 'HG-2026-23-服化核算单#233');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (23, '摄影灯光器材', 9.80, 9.69, '2026-12-04', '赵统筹', 'HG-2026-23-摄影核算单#234');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (23, '后期剪辑特效', 10.50, 11.63, '2026-12-08', '孙会计', 'HG-2026-23-后期核算单#235');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (24, '剧本版权', 7.28, 6.87, '2026-11-26', '王财务', 'HG-2026-24-剧本核算单#241');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (24, '主演片酬', 15.68, 13.91, '2026-11-30', '刘制片', 'HG-2026-24-主演核算单#242');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (24, '服化道置景', 10.64, 10.04, '2026-12-04', '赵统筹', 'HG-2026-24-服化核算单#243');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (24, '摄影灯光器材', 7.84, 7.40, '2026-12-08', '孙会计', 'HG-2026-24-摄影核算单#244');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (24, '后期剪辑特效', 8.40, 7.93, '2026-12-12', '周经理', 'HG-2026-24-后期核算单#245');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (25, '剧本版权', 11.96, 10.99, '2026-12-13', '刘制片', 'HG-2026-25-剧本核算单#251');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (25, '主演片酬', 25.76, 23.67, '2026-12-17', '赵统筹', 'HG-2026-25-主演核算单#252');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (25, '服化道置景', 17.48, 18.31, '2026-12-21', '孙会计', 'HG-2026-25-服化核算单#253');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (25, '摄影灯光器材', 12.88, 11.84, '2026-12-25', '周经理', 'HG-2026-25-摄影核算单#254');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (26, '剧本版权', 6.50, 5.45, '2026-12-15', '赵统筹', 'HG-2026-26-剧本核算单#261');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (26, '主演片酬', 14.00, 11.73, '2026-12-19', '孙会计', 'HG-2026-26-主演核算单#262');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (26, '服化道置景', 9.50, 7.96, '2026-12-23', '周经理', 'HG-2026-26-服化核算单#263');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (26, '摄影灯光器材', 7.00, 5.86, '2026-12-27', '林助理', 'HG-2026-26-摄影核算单#264');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (27, '剧本版权', 7.54, 5.91, '2026-12-16', '孙会计', 'HG-2026-27-剧本核算单#271');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (27, '主演片酬', 16.24, 11.96, '2026-12-20', '周经理', 'HG-2026-27-主演核算单#272');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (27, '服化道置景', 11.02, 8.64, '2026-12-24', '林助理', 'HG-2026-27-服化核算单#273');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (27, '摄影灯光器材', 8.12, 6.36, '2026-12-28', '王财务', 'HG-2026-27-摄影核算单#274');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (28, '剧本版权', 5.72, 3.35, '2027-01-02', '周经理', 'HG-2026-28-剧本核算单#281');
INSERT INTO budget_entries (drama_id, category, planned_amount, actual_amount, spent_date, handler, voucher_note) VALUES (28, '主演片酬', 12.32, 7.21, '2027-01-06', '林助理', 'HG-2026-28-主演核算单#282');

-- 5. 合规备案（演示编号）。由主创确认涉及司法、公安的特殊题材。
UPDATE dramas SET is_special = 1 WHERE id IN (18, 23);
INSERT INTO compliance_audits
    (drama_id, filing_code, planned_tier, audit_status, check_anti_vulgar,
     check_elder_friendly, check_minor_safe, check_no_addiction, reviewer, review_notes)
VALUES
 (1,'HG-FIL-2026-001','三类-平台自审','审定通过',1,1,1,1,'许知秋','架空朝代声明已添加，复核片头及全季字幕通过。'),
 (2,'HG-FIL-2026-002','三类-平台自审','审定通过',1,1,1,1,'沈舟','食堂老职工形象正面，年代道具与广告素材复核通过。'),
 (3,'HG-FIL-2026-003','三类-平台自审','审定通过',1,1,1,1,'叶宁','观测站取景授权已归档，宣传片与成片一致。'),
 (4,'HG-FIL-2026-004','三类-平台自审','审定通过',1,1,1,1,'陆珊','已去除暗示稳赚的投资话术，终版通过。'),
 (5,'HG-FIL-2026-005','三类-平台自审','审定通过',1,1,1,1,'沈舟','当铺单元惊悚镜头已缩短，青少年版预告通过。'),
 (6,'HG-FIL-2026-006','三类-平台自审','审定通过',1,1,1,1,'许知秋','涉事企业名称已虚构，公关案例核验完成。'),
 (7,'HG-FIL-2026-007','三类-平台自审','审定通过',1,1,1,1,'叶宁','主海报改用古籍修复场景，去除豪门炫富文案。'),
 (8,'HG-FIL-2026-008','三类-平台自审','审定通过',1,1,1,1,'陆珊','复核职场逆袭线，已删奢侈品价格特写。'),
 (9,'HG-FIL-2026-009','三类-平台自审','省局复审',1,1,1,1,'许知秋','结算实支 101.69 万，触发提级复审。已补送决算单，复审前暂缓二轮投放。'),
 (10,'HG-FIL-2026-010','三类-平台自审','审定通过',1,1,1,1,'叶宁','相亲桥段尊重当事人意愿，未见贬损老年人情节。'),
 (11,'HG-FIL-2026-011','三类-平台自审','审定通过',1,1,1,1,'沈舟','心理推理场景已补充虚构提示，片尾引导语通过。'),
 (12,'HG-FIL-2026-012','三类-平台自审','审定通过',1,1,1,1,'陆珊','酒店住客信息已遮挡，复核投放版通过。'),
 (13,'HG-FIL-2026-013','三类-平台自审','审定通过',1,1,1,1,'许知秋','织造工艺镜头及商战宣传切片抽检通过。'),
 (14,'HG-FIL-2026-014','三类-平台自审','审定通过',1,1,1,1,'叶宁','已替换霸总逼婚式标题，保留女主自主择业情节。'),
 (15,'HG-FIL-2026-015','三类-平台自审','审定通过',1,1,1,1,'沈舟','老匠人传承主线完整，瓷窑操作警示已补。'),
 (16,'HG-FIL-2026-016','三类-平台自审','审定通过',1,1,1,1,'沈舟','列车危险动作无模仿指引，预告片复核通过。'),
 (17,'HG-FIL-2026-017','三类-平台自审','审定通过',1,1,1,1,'陆珊','修表师傅与街坊互助情节通过专项复核。'),
 (18,'HG-FIL-2026-018','一类-重点提级','审定通过',1,1,1,1,'许知秋','司法题材已提级，庭审场景及发行许可材料归档。'),
 (19,'HG-FIL-2026-019','三类-平台自审','审定通过',1,1,1,1,'叶宁','御膳房烹饪片段无浪费食材导向，素材核验通过。'),
 (20,'HG-FIL-2026-020','三类-平台自审','平台初审',1,1,1,1,'陆珊','待比对实验室画面与投放素材中的技术术语。'),
 (21,'HG-FIL-2026-021','三类-平台自审','需整改',1,1,0,0,'沈舟','撤换含血腥特写的开屏素材，删除倒计时催看及强制连播引导。'),
 (22,'HG-FIL-2026-022','三类-平台自审','平台初审',1,1,1,1,'叶宁','核对民宿场景新剪版与备案梗概。'),
 (23,'HG-FIL-2026-023','一类-重点提级','省局复审',1,1,1,1,'许知秋','公安题材已提级，补送刑侦细节修改对照表。'),
 (24,'待申领','三类-平台自审','需整改',0,0,1,1,'叶宁','删除首富炫富羞辱桥段，重剪煽动代际对立的养老争执，突出长者自主选择。'),
 (25,'待申领','三类-平台自审','平台初审',1,1,1,1,'沈舟','剧本初审中，待补除夕灯会夜戏安全提示。'),
 (26,'待申领','三类-平台自审','待自检',1,1,1,1,'陆珊','待制片组提交供销社样片和商品标识清单。'),
 (27,'待申领','三类-平台自审','待自检',1,1,1,1,'许知秋','待核对尽调底稿虚构处理和个人信息遮挡。'),
 (28,'待申领','三类-平台自审','待自检',1,1,1,1,'叶宁','开机前核对语音直播打赏与未成年人保护提示。');

-- 分账回款按剧目分期登记，同月可分别结算保底与广告款。
INSERT INTO revenue_entries (drama_id, settlement_month, channel_type, amount, status, settled_date, handler, voucher_note) VALUES
 (1,'2026-04','保底买断',196.66,'已到账','2026-04-16','罗文静','HG-2604-01-01'),
 (1,'2026-05','IAA广告分账',69.70,'已到账','2026-05-14','罗文静','HG-2605-01-02'),
 (1,'2026-06','阶梯激励',64.52,'已到账','2026-06-14','罗文静','HG-2606-01-03'),
 (1,'2026-07','版权二轮',37.62,'已到账','2026-07-19','罗文静','HG-2607-01-04'),
 (2,'2026-04','保底买断',128.41,'已到账','2026-04-30','唐晓宁','HG-2604-02-01'),
 (2,'2026-05','IAA广告分账',80.68,'已到账','2026-05-28','唐晓宁','HG-2605-02-02'),
 (2,'2026-06','阶梯激励',28.81,'已到账','2026-06-28','唐晓宁','HG-2606-02-03'),
 (2,'2026-08','版权二轮',36.10,'已到账','2026-08-02','唐晓宁','HG-2608-02-04'),
 (3,'2026-05','IAA广告分账',95.78,'已到账','2026-05-14','陈雨','HG-2605-03-01'),
 (3,'2026-06','IAA广告分账',57.46,'已到账','2026-06-11','陈雨','HG-2606-03-02'),
 (3,'2026-07','版权二轮',26.88,'已到账','2026-07-12','陈雨','HG-2607-03-03'),
 (3,'2026-08','版权二轮',16.28,'已到账','2026-08-16','陈雨','HG-2608-03-04'),
 (4,'2026-05','保底买断',115.28,'已到账','2026-05-28','宋扬','HG-2605-04-01'),
 (4,'2026-06','IAA广告分账',56.77,'已到账','2026-06-25','宋扬','HG-2606-04-02'),
 (4,'2026-07','阶梯激励',29.04,'已到账','2026-07-26','宋扬','HG-2607-04-03'),
 (4,'2026-08','版权二轮',40.71,'已到账','2026-08-30','宋扬','HG-2608-04-04'),
 (5,'2026-06','保底买断',158.07,'已到账','2026-06-12','何嘉','HG-2606-05-01'),
 (5,'2026-07','IAA广告分账',70.18,'已到账','2026-07-10','何嘉','HG-2607-05-02'),
 (5,'2026-08','阶梯激励',31.30,'已到账','2026-08-10','何嘉','HG-2608-05-03'),
 (5,'2026-09','版权二轮',45.65,'已到账','2026-09-14','何嘉','HG-2609-05-04'),
 (6,'2026-06','IAA广告分账',66.07,'已到账','2026-06-25','沈佳','HG-2606-06-01'),
 (6,'2026-07','IAA广告分账',30.41,'已到账','2026-07-23','沈佳','HG-2607-06-02'),
 (6,'2026-08','版权二轮',10.34,'已到账','2026-08-23','沈佳','HG-2608-06-03'),
 (6,'2026-09','版权二轮',11.78,'已到账','2026-09-27','沈佳','HG-2609-06-04'),
 (7,'2026-07','保底买断',147.17,'已到账','2026-07-12','罗文静','HG-2607-07-01'),
 (7,'2026-08','IAA广告分账',110.76,'已到账','2026-08-08','罗文静','HG-2608-07-02'),
 (7,'2026-09','阶梯激励',84.07,'已到账','2026-09-06','罗文静','HG-2609-07-03'),
 (8,'2026-07','保底买断',33.55,'已到账','2026-07-26','唐晓宁','HG-2607-08-01'),
 (8,'2026-08','IAA广告分账',15.17,'已到账','2026-08-22','唐晓宁','HG-2608-08-02'),
 (8,'2026-09','阶梯激励',12.78,'已到账','2026-09-20','唐晓宁','HG-2609-08-03'),
 (9,'2026-08','IAA广告分账',169.13,'已到账','2026-08-17','陈雨','HG-2608-09-01'),
 (9,'2026-09','IAA广告分账',103.34,'已到账','2026-09-13','陈雨','HG-2609-09-02'),
 (9,'2026-10','版权二轮',140.13,'已到账','2026-10-12','陈雨','HG-2610-09-03'),
 (10,'2026-08','保底买断',127.51,'已到账','2026-08-30','宋扬','HG-2608-10-01'),
 (10,'2026-09','IAA广告分账',39.16,'已到账','2026-09-26','宋扬','HG-2609-10-02'),
 (10,'2026-10','阶梯激励',51.83,'已到账','2026-10-25','宋扬','HG-2610-10-03'),
 (11,'2026-09','保底买断',102.00,'已到账','2026-09-15','何嘉','HG-2609-11-01'),
 (11,'2026-10','IAA广告分账',59.13,'已到账','2026-10-12','何嘉','HG-2610-11-02'),
 (11,'2026-11','阶梯激励',45.27,'已到账','2026-11-10','何嘉','HG-2611-11-03'),
 (12,'2026-09','IAA广告分账',23.76,'已到账','2026-09-28','沈佳','HG-2609-12-01'),
 (12,'2026-10','IAA广告分账',11.74,'已到账','2026-10-25','沈佳','HG-2610-12-02'),
 (12,'2026-11','版权二轮',8.70,'已到账','2026-11-23','沈佳','HG-2611-12-03'),
 (13,'2026-10','保底买断',119.65,'已到账','2026-10-08','罗文静','HG-2610-13-01'),
 (13,'2026-11','IAA广告分账',94.36,'已到账','2026-11-04','罗文静','HG-2611-13-02'),
 (13,'2026-12','阶梯激励',83.99,'已到账','2026-12-03','罗文静','HG-2612-13-03'),
 (14,'2026-10','保底买断',103.69,'已到账','2026-10-22','唐晓宁','HG-2610-14-01'),
 (14,'2026-11','IAA广告分账',74.23,'已到账','2026-11-18','唐晓宁','HG-2611-14-02'),
 (14,'2026-12','阶梯激励',46.68,'对账中','2026-12-17','唐晓宁','HG-2612-14-03'),
 (15,'2026-11','IAA广告分账',102.09,'已到账','2026-11-03','陈雨','HG-2611-15-01'),
 (15,'2026-11','IAA广告分账',49.55,'已到账','2026-11-19','陈雨','HG-2611-15-02'),
 (15,'2026-12','阶梯激励',60.36,'已到账','2026-12-08','陈雨','HG-2612-15-03'),
 (16,'2026-11','保底买断',146.41,'已到账','2026-11-15','宋扬','HG-2611-16-01'),
 (16,'2026-12','IAA广告分账',41.21,'已到账','2026-12-01','宋扬','HG-2612-16-02'),
 (16,'2026-12','阶梯激励',59.18,'对账中','2026-12-20','宋扬','HG-2612-16-03'),
 (17,'2026-11','保底买断',102.26,'已到账','2026-11-26','何嘉','HG-2611-17-01'),
 (17,'2026-12','IAA广告分账',87.14,'对账中','2026-12-14','何嘉','HG-2612-17-02'),
 (18,'2026-12','保底买断',96.69,'已到账','2026-12-06','沈佳','HG-2612-18-01'),
 (18,'2026-12','IAA广告分账',71.31,'已到账','2026-12-23','沈佳','HG-2612-18-02'),
 (19,'2026-12','保底买断',113.62,'已到账','2026-12-15','罗文静','HG-2612-19-01'),
 (19,'2026-12','IAA广告分账',124.88,'对账中','2026-12-23','罗文静','HG-2612-19-02'),
 (20,'2026-12','保底买断',27.07,'已到账','2026-12-19','唐晓宁','HG-2612-20-01'),
 (20,'2026-12','IAA广告分账',31.13,'对账中','2026-12-23','唐晓宁','HG-2612-20-02'),
 (21,'2026-12','保底买断',37.07,'已到账','2026-12-21','陈雨','HG-2612-21-01'),
 (21,'2026-12','IAA广告分账',26.93,'已到账','2026-12-23','陈雨','HG-2612-21-02'),
 (22,'2026-12','保底买断',21.06,'已到账','2026-12-22','宋扬','HG-2612-22-01'),
 (22,'2026-12','IAA广告分账',18.44,'对账中','2026-12-23','宋扬','HG-2612-22-02');

-- 12 月 1 日提审样本，短集尚在剪辑，AI 剧两部已归档、两部待补证。
UPDATE dramas SET min_episode_seconds = 48 WHERE id = 23;
UPDATE dramas SET min_episode_seconds = 54 WHERE id = 24;
UPDATE dramas SET has_ai_content = 1 WHERE id IN (18, 19, 20, 21);
UPDATE compliance_audits
SET ai_proof_console = 1, ai_proof_assets = 1, ai_proof_prompts = 1, ai_proof_clips = 1,
    ai_proof_ref = 'HG-AI-2026-0' || drama_id
WHERE drama_id IN (18, 19);
UPDATE compliance_audits SET ai_proof_console = 1, ai_proof_assets = 1 WHERE drama_id = 20;
UPDATE compliance_audits SET ai_proof_console = 1, ai_proof_prompts = 1,
    ai_proof_assets = 1 WHERE drama_id = 21;

-- 7. 选取有代表性的历史操作，按变更时的剧目编号和剧名留存快照。
WITH history(did, entity, event, actor, detail, stamp) AS (VALUES
 (1,'drama','create','制片组','立项，核定预算 88.00 万元，共 86 集','2026-03-01 09:20:00'),
 (1,'schedule','status_change','周统筹','第 1 日通告 01-22场，拍摄中 → 已杀青','2026-03-10 19:10:00'),
 (1,'compliance','update','许知秋','已核对架空朝代声明，平台初审 → 审定通过','2026-04-10 14:20:00'),
 (1,'revenue','create','罗文静','登记 4 月保底买断 196.66 万元，待核对','2026-04-15 09:30:00'),
 (1,'revenue','status_change','罗文静','HG-2604-01-01，196.66 万元，对账中 → 已到账','2026-04-16 10:30:00'),
 (5,'revenue','status_change','何嘉','6 月保底买断 158.07 万元，对账中 → 已到账','2026-06-12 16:40:00'),
 (9,'drama','create','制片组','核定预算 95.00 万元，按三类平台自审立项','2026-06-28 10:00:00'),
 (9,'budget','create','刘制片','后期剪辑特效 15.11 万元，累计实支 75.50 → 90.61 万元','2026-07-17 09:40:00'),
 (9,'budget','create','赵统筹','宣发投流素材 11.08 万元，累计实支 90.61 → 101.69 万元','2026-07-21 10:15:00'),
 (9,'compliance','tier_escalated','赵统筹','【高优先级】实支 101.69 万元，越线提级，三类-平台自审 → 二类-省局审核','2026-07-21 10:15:01'),
 (9,'compliance','update','许知秋','补交决算单，平台初审 → 省局复审','2026-07-22 11:10:00'),
 (9,'revenue','status_change','陈雨','8 月广告分账 169.13 万元，对账中 → 已到账','2026-08-17 14:00:00'),
 (13,'revenue','status_change','罗文静','10 月保底买断 119.65 万元，对账中 → 已到账','2026-10-08 15:00:00'),
 (19,'schedule','status_change','何统筹','第 8 日通告 57-80场，拍摄中 → 已杀青','2026-11-14 20:20:00'),
 (20,'schedule','status_change','赵场记','第 8 日通告 51-85场，拍摄中 → 已杀青','2026-11-19 18:30:00'),
 (18,'drama','update','制片组','补充 AI 生成内容声明，否 → 是','2026-12-01 09:10:00'),
 (18,'compliance','update','许知秋','AI 证明补录，补齐分镜提示词和片段播放记录，归档 HG-AI-2026-018','2026-12-02 11:15:00'),
 (18,'compliance','update','许知秋','核验全套证明，平台初审 → 审定通过','2026-12-05 14:05:00'),
 (18,'revenue','status_change','沈佳','12 月保底买断 96.69 万元，对账中 → 已到账','2026-12-06 16:25:00'),
 (19,'compliance','update','叶宁','AI 证明补录，操作台和资产清单已核对，四项齐备，归档 HG-AI-2026-019','2026-12-11 10:20:00'),
 (19,'compliance','update','叶宁','核查生成画面与分镜，平台初审 → 审定通过','2026-12-13 09:15:00'),
 (19,'revenue','status_change','罗文静','12 月保底买断 113.62 万元，对账中 → 已到账','2026-12-15 17:00:00'),
 (20,'compliance','update','陆珊','核验 AI 操作台和资产清单，仍缺提示词与分镜播放证明','2026-12-17 11:20:00'),
 (21,'compliance','update','沈舟','平台初审 → 需整改，重剪投放素材并补齐 AI 分镜片段播放证明','2026-12-18 15:45:00'),
 (23,'drama','update','剪辑组','样片最短单集 75 → 48 秒，退回补剪','2026-12-20 09:20:00'),
 (24,'drama','update','剪辑组','样片最短单集 75 → 54 秒，暂缓提审','2026-12-21 13:40:00'),
 (25,'schedule','status_change','唐副导','第 7 日通告受天气影响，待拍摄 → 延期','2026-12-22 08:00:00'),
 (18,'revenue','status_change','沈佳','12 月广告分账 71.31 万元，对账中 → 已到账','2026-12-23 17:50:00')
)
INSERT INTO audit_logs (drama_id, drama_code, drama_title, entity_type, action, actor, summary, created_at)
SELECT d.id, d.drama_code, d.title, h.entity, h.event, h.actor, h.detail, h.stamp
FROM history h JOIN dramas d ON d.id = h.did ORDER BY h.stamp;

-- 为 28 部初始剧目绑定本地 9:16 电影质感竖版实景海报
UPDATE dramas
SET cover_path = 'seed/' || lower(drama_code) || '.jpg',
    cover_source = 'real_poster'
WHERE id BETWEEN 1 AND 28;

RELEASE SAVEPOINT seed_data;
-- 数据统计：studios=10, dramas=28, shoot_schedules=102, budget_entries=156, compliance_audits=28, revenue_entries=66, audit_logs=28
