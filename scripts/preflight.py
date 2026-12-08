#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例库发布前的只读体检（S0）。

零依赖、零写盘、不 import 项目代码、不调用任何 get_*/decide() —— 避免
「读函数带写副作用」这条红线。只做五件事：

  1. 探测四个 CDP 端口是否在线（端口不在线 ≠ 登录态掉了，本机 Chrome 每轮被回收）
  2. 读 SQLite platform_posts，列当日已发 / 待发行
  3. 扫「state != published 但带 published_at」的异常行（会让档期假满、明天重发）
     ＋ CSDN 专项：draft 行带 published_at 时提示查 remember() 是否被回退（PRD #170）
  4. 扫「updated_at 是今天、published_at 却早于昨天」的时点错位行（B站曾把草稿同步
     时间当发表时点，真值看 bili_published.json 的 verified_at，PRD #169）
  5. 打印下一步该跑的只读命令（含两朵云必须有头、改已发布文章走 update_tc_article）

⚠ 档期与配额的**唯一事实源**是项目的 `scripts/publish_slot.py`；
本脚本不复刻它，只在结尾提示去跑。

用法：
    python preflight.py
    python preflight.py --repo D:/ai-case-library --day 2026-11-08
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import socket
import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

DEFAULT_REPO = os.environ.get("CASE_LIBRARY_ROOT", r"D:/ai-case-library")

# 端口 → 用途。profile 必须成对给，串号会发到错的账。
PORTS = [
    (9222, "公众号 / %LOCALAPPDATA%\\Google\\ChromeCDP"),
    (9223, "头条·B站一号·小红书 / chrome-debug-profile"),
    (9224, "B站二号 / chrome-bili2-profile（必须与 profile 成对）"),
    (9228, "腾讯云·阿里云 / chrome-yun-profile"),
]

# 提示用快照，真值以 publish_slot.DAILY_QUOTA 为准。
QUOTA_HINT = {
    "wechat": 1, "toutiao": 3, "xhs": 1, "bilibili": 1, "bilibili2": 1,
    "cnblogs": 2, "zhihu": 1, "csdn": 2, "tencentcloud": 3, "aliyun": 1,
}


def port_online(port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except (OSError, TimeoutError):
        return False


def readonly_db(path: Path):
    """以只读 URI 打开；绝不创建文件、绝不写。"""
    if not path.exists():
        return None
    uri = path.as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def check(repo: Path, day: str) -> int:
    print("=" * 72)
    print("案例库发布 S0 只读体检   repo=%s   day=%s" % (repo, day))
    print("=" * 72)

    if not repo.is_dir():
        print("\n✗ 仓库目录不存在：%s" % repo)
        print("  用 --repo 指定，或设置环境变量 CASE_LIBRARY_ROOT")
        return 1

    # ---- 1. CDP 端口 ----------------------------------------------------
    print("\n[1] CDP 端口（不在线是常态，本机 Chrome 每轮结束被整组回收）")
    for port, use in PORTS:
        print("  %-5s %-7s %s" % (port, "在线" if port_online(port) else "离线", use))
    print("  ⚠ 端口离线 ≠ 登录态掉了；起浏览器 + 发布 + 回读要前台一条命令内完成")

    db_path = repo / "data" / "ledger.db"
    con = readonly_db(db_path)
    if con is None:
        print("\n✗ 找不到只读台账：%s" % db_path)
        return 2
    con.row_factory = sqlite3.Row

    try:
        cols = {r[1] for r in con.execute("pragma table_info(platform_posts)")}
        need = {"case_id", "platform", "state", "published_at"}
        if not need.issubset(cols):
            print("\n✗ platform_posts 缺字段：%s" % sorted(need - cols))
            return 2

        # ---- 2. 当日台账 ------------------------------------------------
        print("\n[2] 当日台账（published_at 命中 %s）" % day)
        rows = list(con.execute(
            "select platform, case_id, state, remote_id, published_at "
            "from platform_posts where date(published_at)=? order by platform",
            (day,)))
        if not rows:
            print("  （无）")
        for r in rows:
            flag = "  ⚠ draft 带 published_at" if r["state"] != "published" else ""
            print("  %-13s %-28s %-10s %-14s %s%s"
                  % (r["platform"], r["case_id"], r["state"],
                     r["remote_id"] or "-", r["published_at"], flag))

        # ---- 3. 异常行 --------------------------------------------------
        print("\n[3] 异常行：state != published 却带 published_at")
        total = con.execute(
            "select count(*) from platform_posts "
            "where state!='published' and published_at is not null "
            "and published_at!=''").fetchone()[0]
        today = con.execute(
            "select count(*) from platform_posts "
            "where state!='published' and date(published_at)=?", (day,)).fetchone()[0]
        print("  全库 %d 条 / 当日 %d 条" % (total, today))
        for r in con.execute(
            "select platform, case_id, state, published_at from platform_posts "
            "where state!='published' and date(published_at)=? order by platform",
                (day,)):
            print("   ⚠ %(platform)-13s %(case_id)-28s %(state)-8s %(published_at)s" % dict(r))
        if total:
            print("  ⚠ published_at 只属 published 行；补正用单行 UPDATE，"
                  "⛔ 禁止 Manifest.save() 整本落盘")
            print("  ⚠ 历史行超出当次授权范围时只记录，别顺手全改")

        # CSDN 专项：draft 行带 published_at 曾是 remember() 硬编码所致（PRD #170）
        csdn_bad = con.execute(
            "select count(*) from platform_posts where platform='csdn' "
            "and state='draft' and published_at is not null "
            "and published_at!=''").fetchone()[0]
        if csdn_bad:
            print("  ⚠ CSDN 有 %d 条 draft 行带 published_at ⇒ 先看 "
                  "scripts/csdn_publish.py 的 remember() 有没有把 state 改回 'draft'"
                  "（2026-11-14 已修为 published，PRD #170）" % csdn_bad)

        # ---- 3b. 时点错位（B站曾把「草稿同步」时间当发表时点）--------------
        if "updated_at" in cols:
            print("\n[3b] 时点错位：今天动过、published_at 却早于昨天")
            stale = list(con.execute(
                "select platform, case_id, state, published_at, updated_at "
                "from platform_posts where date(updated_at)=? and state='published' "
                "and published_at is not null and published_at!='' "
                "and date(published_at) < date(?, '-1 day') order by platform",
                (day, day)))
            if not stale:
                print("  （无）")
            for r in stale:
                print("  ⚠ %-13s %-28s pub=%s upd=%s"
                      % (r["platform"], r["case_id"], r["published_at"], r["updated_at"]))
            if stale:
                print("  ⚠ 发表时点真值：B站看 data/bili_published.json 的 verified_at，"
                      "不看 at（at 可能是草稿同步时间）；档期读 verified_at，计数不受影响")

        # ---- 4. 配额快照 ------------------------------------------------
        print("\n[4] 日配额快照（提示用；真值跑 publish_slot.py）")
        full = []
        for p, q in QUOTA_HINT.items():
            n = con.execute(
                "select count(*) from platform_posts "
                "where platform=? and state='published' and date(published_at)=?",
                (p, day)).fetchone()[0]
            if n >= q:
                full.append(p)
            print("  %-13s %s/%s%s" % (p, n, q, "  ← 已满" if n >= q else ""))
        print("  ⚠ db 计数不覆盖独立 json 台账（B站 / 小红书 / 游戏仓）与审核中稿件，"
              "别拿它当档期结论")
        print("  ⚠ 头条冻结至 2026-12-03（11-02 22:26 起禁言 30 天，PRD #141）；"
              "掘金已停发；档期计数真值在 data/publish_kind_log.json")
        if full:
            print("  ⚠ 已满平台（%s）想验稿别硬跑：加 --day <明天> 隔日预演，"
                  "否则档期先拦、后面的闸一道都不跑" % ", ".join(full))
    finally:
        con.close()

    # ---- 5. 下一步 ------------------------------------------------------
    print("\n[5] 下一步（全部只读）")
    print("  cd %s" % repo)
    print("  /c/Python315/python.exe -X utf8 scripts/publish_slot.py")
    print("  /c/Python315/python.exe -X utf8 scripts/publish_one.py --all")
    print("  /c/Python315/python.exe -X utf8 scripts/publish_one.py --all --json")
    print("  /c/Python315/python.exe -X utf8 scripts/yun_login_keep.py --check")
    print("\n  ⚠ 两朵云建草稿必须 CHROME_HEADED=1（默认无头拿不到编辑器，PRD #168）")
    print("  ⚠ 改已发布文章别走 publish_one：用 scripts/_oneoff/update_tc_article.py"
          "（路径式 write-new/<id> + <!--markdown--> 前缀 + 封面不回填，PRD #171）")
    print("  ⚠ 真发前先跟用户确认范围；需扫码 / 滑块 / 数字裁定的平台，"
          "用户不在场时全部停住")
    print("=" * 72)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="案例库发布 S0 只读体检")
    ap.add_argument("--repo", default=DEFAULT_REPO, help="案例库根目录")
    ap.add_argument("--day", default=_dt.date.today().isoformat(),
                    help="YYYY-MM-DD，缺省今天")
    a = ap.parse_args()
    return check(Path(a.repo), a.day)


if __name__ == "__main__":
    raise SystemExit(main())
