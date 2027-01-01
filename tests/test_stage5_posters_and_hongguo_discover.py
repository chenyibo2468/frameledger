"""Stage 5 回归验收：三态真实影视海报、安全上传/SSRF 边界、红果全网检索、流水精算与 7 表一键入库。"""

from __future__ import annotations

import io
import re
import pytest
from PIL import Image

from src.services.cover_service import _is_safe_remote_image_url, cache_remote_cover, normalize_cover_path


def _make_image_bytes(fmt: str = "JPEG", size: tuple[int, int] = (480, 640), color=(185, 45, 35)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def test_seed_dramas_all_have_verified_real_posters_and_media_route(client):
    dramas = client.get("/api/dramas?per_page=50").json["data"]
    assert len(dramas) == 28
    for d in dramas:
        assert d["cover_source"] == "real_poster", d["drama_code"]
        assert d["cover_path"] == f"seed/{d['drama_code'].lower()}.jpg"
        assert d["cover_url"] == f"/media/covers/{d['cover_path']}"
        assert d["data_origin"] == "studio_ledger"

    # 抽样与首尾核验同源图片接口 200 OK、JPEG 魔数与安全 CSP
    for idx in (1, 9, 16, 19, 28):
        resp = client.get(f"/media/covers/seed/hg-2026-{idx:02d}.jpg")
        assert resp.status_code == 200
        assert resp.data[:3] == b"\xff\xd8\xff"
        assert "img-src 'self' data: blob:" in resp.headers["Content-Security-Policy"]


@pytest.mark.parametrize("bad_path", [
    "../schema.sql",
    "seed/../../data/schema.sql",
    "uploads/evil.svg",
    "unknown/hg-2026-01.jpg",
    "seed/not-exists-999.jpg",
    "%2e%2e/schema.sql",
])
def test_media_cover_route_blocks_traversal_and_unknown_files(client, bad_path):
    assert client.get(f"/media/covers/{bad_path}").status_code == 404


def test_normalize_cover_path_and_ssrf_allowlist():
    assert normalize_cover_path("seed/hg-2026-01.jpg") == "seed/hg-2026-01.jpg"
    assert normalize_cover_path("/media/covers/catalog/hg_abc123.jpg") == "catalog/hg_abc123.jpg"
    assert normalize_cover_path("../etc/passwd") == ""
    assert normalize_cover_path("uploads/bad.svg") == ""

    assert not _is_safe_remote_image_url("http://p6-novel.byteimg.com/a.jpg")
    assert not _is_safe_remote_image_url("https://127.0.0.1/a.jpg")
    assert not _is_safe_remote_image_url("https://localhost/a.jpg")
    assert not _is_safe_remote_image_url("https://169.254.169.254/latest/meta-data/")
    assert not _is_safe_remote_image_url("https://evil.example.com/poster.jpg")
    assert cache_remote_cover("https://evil.example.com/poster.jpg", allow_network=True) == ""


@pytest.mark.parametrize("fmt,ext", [("JPEG", "jpg"), ("PNG", "png"), ("WEBP", "webp")])
def test_drama_create_and_edit_upload_real_poster_and_switch_to_svg(client, fmt, ext):
    raw = _make_image_bytes(fmt=fmt, size=(540, 720))
    resp = client.post(
        "/dramas/new",
        data={
            "drama_code": f"HG-2026-UP-{ext.upper()}",
            "title": f"上传海报测试剧_{ext}",
            "genre": "甜宠",
            "channel": "女频",
            "episodes": "72",
            "min_episode_seconds": "75",
            "has_ai_content": "0",
            "stage": "筹备立项",
            "start_date": "2026-12-20",
            "budget_planned": "48.00",
            "studio_id": "1",
            "cover_palette": "jade",
            "cover_mode": "poster",
            "cover_file": (io.BytesIO(raw), f"poster.{ext}"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert f"上传海报测试剧_{ext}" in resp.text

    items = client.get(f"/api/dramas?q=HG-2026-UP-{ext.upper()}").json["data"]
    assert len(items) == 1
    drama = items[0]
    assert drama["cover_source"] == "uploaded"
    assert drama["cover_path"].startswith("uploads/up_")

    # 上传后自动标准化为 360x640 9:16 竖屏 JPEG
    img_resp = client.get(drama["cover_url"])
    assert img_resp.status_code == 200
    with Image.open(io.BytesIO(img_resp.data)) as im:
        assert im.size == (360, 640)

    # 仅修改简介时不丢弃已有海报
    edit_resp = client.post(
        f"/dramas/{drama['id']}/edit",
        data={
            "drama_code": drama["drama_code"],
            "title": drama["title"],
            "genre": "甜宠",
            "channel": "女频",
            "episodes": "72",
            "min_episode_seconds": "75",
            "has_ai_content": "0",
            "stage": "开机拍摄",
            "start_date": "2026-12-20",
            "budget_planned": "48.00",
            "studio_id": "1",
            "cover_palette": "jade",
            "cover_mode": "poster",
            "logline": "更新备注保留海报",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    after_edit = client.get(f"/api/dramas/{drama['id']}").json["data"]
    assert after_edit["cover_path"] == drama["cover_path"]
    assert after_edit["cover_source"] == "uploaded"

    # 显式切换回 9:16 艺术打板
    svg_resp = client.post(
        f"/dramas/{drama['id']}/edit",
        data={
            "drama_code": drama["drama_code"],
            "title": drama["title"],
            "genre": "甜宠",
            "channel": "女频",
            "episodes": "72",
            "min_episode_seconds": "75",
            "has_ai_content": "0",
            "stage": "开机拍摄",
            "start_date": "2026-12-20",
            "budget_planned": "48.00",
            "studio_id": "1",
            "cover_palette": "jade",
            "cover_mode": "svg_slate",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert svg_resp.status_code == 200
    after_svg = client.get(f"/api/dramas/{drama['id']}").json["data"]
    assert after_svg["cover_source"] == "svg_slate"
    assert after_svg["cover_path"] == ""


@pytest.mark.parametrize("filename,payload,expect_msg", [
    ("fake.jpg", b"<html><script>alert(1)</script></html>", "有效"),
    ("evil.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "JPG、PNG、WebP"),
    ("tiny.jpg", _make_image_bytes(size=(20, 20)), "分辨率过低"),
])
def test_drama_upload_rejects_malicious_or_invalid_covers(client, filename, payload, expect_msg):
    resp = client.post(
        "/dramas/new",
        data={
            "drama_code": "HG-2026-BAD-UP",
            "title": "异常封面拦截测试",
            "genre": "甜宠",
            "channel": "女频",
            "episodes": "70",
            "min_episode_seconds": "75",
            "has_ai_content": "0",
            "stage": "筹备立项",
            "start_date": "2026-12-20",
            "budget_planned": "50.00",
            "studio_id": "1",
            "cover_palette": "cinnabar",
            "cover_file": (io.BytesIO(payload), filename),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert expect_msg in resp.text
    assert client.get("/api/dramas?q=HG-2026-BAD-UP").json["total"] == 0


def test_discover_page_and_catalog_empty_state_bridge(client):
    page = client.get("/discover")
    assert page.status_code == 200
    assert "红果全网搜剧与制片流水精算" in page.text
    assert "好一个乖乖女" in page.text

    # 片单库搜不到本地未收录的红果热剧时，自动浮现直达红果精算页的引导入口
    empty_catalog = client.get("/dramas?q=好一个乖乖女")
    assert empty_catalog.status_code == 200
    assert "/discover?q=" in empty_catalog.text
    assert "好一个乖乖女" in empty_catalog.text


def test_hongguo_search_offline_snapshot_and_custom_draft_fallback(client):
    # 1. 离线精准命中真实红果爆款（含本地高清官方海报）
    res = client.get("/api/hongguo/search?q=好一个乖乖女").json
    assert res["ok"] is True
    data = res["data"]
    assert data["network_used"] is False
    assert data["catalog_size"] >= 50
    top = data["results"][0]
    assert top["title"] == "好一个乖乖女"
    assert top["cover_url"].startswith("/media/covers/catalog/")
    assert client.get(top["cover_url"]).status_code == 200
    assert top["in_ledger"] is False

    # 2. 模糊检索多集系列剧
    res2 = client.get("/api/hongguo/search?q=一品布衣").json["data"]
    assert any("一品布衣" in item["title"] for item in res2["results"])

    # 3. 检索离线库中完全没有的冷门新剧名：优雅返回自定义推演草案，永不空手报错
    res3 = client.get("/api/hongguo/search?q=赛博长安之量子钦天监").json["data"]
    assert len(res3["results"]) == 1
    draft = res3["results"][0]
    assert draft["source_type"] == "custom_draft"
    assert draft["title"] == "赛博长安之量子钦天监"

    # 4. 超长关键词拦截
    bad = client.get("/api/hongguo/search?q=" + "剧" * 81)
    assert bad.status_code == 400 and bad.json["ok"] is False


def test_estimator_exact_ledger_balance_tiers_and_compliance_rules(client):
    base = {
        "title": "好一个乖乖女",
        "genre": "甜宠",
        "channel": "女频",
        "episodes": 88,
        "hongguo_heat": 9280,
        "release_date": "2025-02-03",
        "stage": "红果热播",
    }

    light = client.post("/api/hongguo/estimate", json={**base, "production_tier": "light"}).json["data"]
    std = client.post("/api/hongguo/estimate", json={**base, "production_tier": "standard"}).json["data"]
    flag = client.post("/api/hongguo/estimate", json={**base, "production_tier": "flagship"}).json["data"]

    assert light["summary"]["budget_planned"] < std["summary"]["budget_planned"] < flag["summary"]["budget_planned"]
    assert std["benchmark"]["sample_count"] > 0

    # 严格核验平账：6 笔成本与 4 笔回款精确加和误差为 0.00，4 条通告连续覆盖全部 88 集
    for est in (light, std, flag):
        assert len(est["budget_entries"]) == 6
        assert round(sum(b["planned_amount"] for b in est["budget_entries"]), 2) == est["summary"]["budget_planned"]
        assert round(sum(b["actual_amount"] for b in est["budget_entries"]), 2) == est["summary"]["actual_cost"]
        assert len(est["revenue_entries"]) == 4
        assert round(sum(r["amount"] for r in est["revenue_entries"]), 2) == est["summary"]["revenue_actual"]
        end = 0
        for s in est["schedules"]:
            a, b = map(int, re.fullmatch(r"(\d+)-(\d+)场", s["scene_range"]).groups())
            assert end + 1 == a <= b <= 88
            end = b
        assert end == 88

    # 越线提级 / 60 秒红线 / AI 四证明联动核验
    risky = client.post(
        "/api/hongguo/estimate",
        json={**base, "custom_budget": 98.0, "production_tier": "flagship", "min_episode_seconds": 52, "has_ai_content": True},
    ).json["data"]
    assert risky["regulatory"]["planned_tier"] == "三类-平台自审"
    assert risky["regulatory"]["current_tier"] == "二类-省局审核"
    assert risky["regulatory"]["is_tier_escalated"] is True
    assert risky["regulatory"]["submission_ready"] is False
    blockers_text = " ".join(risky["regulatory"]["submission_blockers"])
    assert "60 秒" in blockers_text and "AI" in blockers_text and "提级" in blockers_text


def test_hongguo_one_click_import_seven_table_sync_and_dedup(client):
    before_analytics = client.get("/api/analytics/overview").json["data"]["summary"]
    before_studios = len(client.get("/api/studios").json["data"])

    search_top = client.get("/api/hongguo/search?q=好一个乖乖女").json["data"]["results"][0]
    imp_resp = client.post(
        "/api/hongguo/import",
        json={
            **search_top,
            "production_tier": "standard",
            "stage": "红果热播",
            "min_episode_seconds": 75,
            "create_studio_from_hint": True,
        },
    )
    assert imp_resp.status_code == 201
    imported = imp_resp.json["data"]
    assert imported["title"] == "好一个乖乖女"
    assert imported["data_origin"] == "hongguo_import"
    assert imported["cover_source"] == "real_poster"
    assert imported["cover_url"].startswith("/media/covers/catalog/")
    assert len(imported["budget_entries"]) == 6
    assert len(imported["revenue_entries"]) == 4
    assert len(imported["schedules"]) == 4
    assert imported["compliance"] is not None

    # 自动按公开出品方新建厂牌
    after_studios = client.get("/api/studios").json["data"]
    assert len(after_studios) == before_studios + 1

    # 7 图分析引擎实时同步，且净增量精确一致
    after_analytics = client.get("/api/analytics/overview").json["data"]["summary"]
    assert after_analytics["matched_count"] == before_analytics["matched_count"] + 1
    assert round(after_analytics["total_planned"] - before_analytics["total_planned"], 2) == imported["budget_planned"]
    assert round(after_analytics["total_actual"] - before_analytics["total_actual"], 2) == imported["actual_cost"]
    assert round(after_analytics["total_revenue"] - before_analytics["total_revenue"], 2) == imported["revenue_actual"]

    # 单剧详情页与 A4 决算单均正确呈现真实海报与来源提示
    detail_html = client.get(f"/dramas/{imported['id']}").text
    assert imported["cover_url"] in detail_html
    assert "红果直采" in detail_html
    assert "公开档案与精算口径提示" in detail_html

    # 再次检索即刻显示已在台账，重复导入被 409 拦截
    res_again = client.get("/api/hongguo/search?q=好一个乖乖女").json["data"]["results"][0]
    assert res_again["in_ledger"] is True
    assert res_again["ledger_drama_id"] == imported["id"]

    dup = client.post("/api/hongguo/import", json=search_top)
    assert dup.status_code == 409

    # 删除后恢复原剧目数并保留变更审计快照
    assert client.delete(f"/api/dramas/{imported['id']}").status_code == 200
    assert client.get("/api/dramas").json["total"] == 28
    audit_after = client.get(f"/api/audit-logs?q={imported['drama_code']}").json["data"]
    assert len(audit_after) >= 2
    assert all(row["drama_id"] is None and row["drama_title"] == "好一个乖乖女" for row in audit_after)
