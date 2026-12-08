# 独立双回读与台账补正

> 一句话：**脚本自报的任何「成功」都不是证据。**
> 唯一判据 = ① 已发表列表按标题命中 + ② 公开页 / 草稿箱正文回读。
> 两路都要做，缺一路就写「待核」，不许写「已发布」。

## 三段式判据

```
真发命令返回（HTTP 200 / articleId / rc=0 / exit 0 / 「成功 N」）
        ↓ 只算「已提交」，不算发成
① 平台侧列表按标题命中（带时间、带 id）
        ↓
② 公开页正文回读：标题片段 + --expect 5 个稳定词全命中 + 页头状态
        ↓
③ 台账落 state=published / remote_id / published_at
```

`全部(N)` 之类的计数包含回收站，不能当成功数；`today_count` 只做交叉校验。

## 各平台回读命令（2026-11-08 实测）

| 平台 | 列表回读 | 正文回读 |
|---|---|---|
| 公众号 | `scripts/_oneoff/verify_wechat_published.py`（已发表列表按标题 + `REMOTE_ID_<id> True`）；两本台账 `status=published` | 已发表列表即终点；FIFO 发布模式不推粉丝 |
| 小红书 | `data/xhs_published.json` 按标题 + 创作中心 `https://creator.xiaohongshu.com/new/note-manager`「全部(N)」首条 | 草稿在浏览器本地 IndexedDB，列表 UI 只有标题+时间，验正文要进 IndexedDB。**读出列表要用 `cdp.new_target(url)["id"]` + `connect_target(id)`**，不是 `cdp.open()` |
| B站一号 / 二号 | `data/bili_published.json` / 游戏仓 `data/publish_state.json` + 创作中心稿件列表按标题 | 同左；**aid 会重分配，按标题认亲**；发表时点认 `verified_at`，**`at` 可能是草稿同步时间** |
| 博客园 | `cnblogs_publish.py list --n 5` | `curl -sL https://www.cnblogs.com/thing-explainer/p/<id>.html` 再数关键词 |
| 知乎 | `zhihu_creator.py list` / `zhihu_drafts.json` | 终点是草稿，别找公开页 |
| CSDN | `csdn_publish.py list --query '<标题片段>'` | `verify_page.py --url https://blog.csdn.net/.../article/details/<id> --chrome csdn --expect ...` |
| 腾讯云 | `scripts/_oneoff/verify_tc_list.py --aid <id> --title-key <片段>`（同进程自起 9228 + `tc_manage.fetch_list`） | `verify_page.py --url https://cloud.tencent.com/developer/article/<id> --chrome tc --expect ... --show 200`；**改已发布文章**另用 `_oneoff/update_tc_article.py` 自带回读（长度 + 新旧词 + `<h2>` 数） |
| 阿里云 | `data/yun_finalize.json` 的 `al_draft`（只算已提交） | **匿名** `curl -sL https://developer.aliyun.com/article/<id>`，判三态 |

### `verify_page.py` 参数

```
--url      必填，公开页 URL
--expect   逗号分隔，**全部命中**才算过（写 5 个）
--title    标题必须包含的片段
--chrome   ⚠ 只有 {tc, csdn} 两个取值，缺省 tc；其余平台用 curl 或平台列表脚本
--wait / --show  等待秒数 / 打印正文前 N 字
```

`--expect` 关键词挑法：从稿件前 20 行里取**稳定、不会随改写变**的 5 个词（专有名词、文件名、技术术语、数字），
避开金额、时点、栏目名这类易变内容。⛔ **不许凭印象猜词** —— 猜的这个词稿里没有，就会假红（曾拿「引擎」验 Lichess 稿，
稿里没这词；换成「GitHub/modules/源码」后 5 词全中）。示例：

```
"服务端聚合,盐值轮换,物化视图,sendBeacon,自托管"          # 腾讯云 Plausible
"GPL-3.0,关卡编辑器,src/main.cpp,3182 star,零成本"         # CSDN SuperTux
"运输大亨,8440 star,station_cmd.cpp,NOASSERTION,版权与免责"  # 腾讯云 OpenTTD
```

⚠ Windows / Git Bash 下 `curl -o /tmp/x.html` 写的文件，Python 用 `/tmp/...` **读不到**（两套路径不互通）。
把输出落到项目内路径（如 `D:/ai-case-library/tmp/x.html`）再读，否则会误判成「页面没内容」。

## 阿里云三态（最容易把「已提交」说成「已发」）

| 状态 | 判据 | 台账 |
|---|---|---|
| 已提交 / 审核中 | 匿名公开页 **HTTP 404**；带登录态页头显示「内容审核中」 | `state=draft`（或 `auditing`）、`published_at=NULL` |
| **已发布** | 公开页 **200** + 正文关键词命中 + **无审核横幅** | `state=published` + `published_at` |
| 已发但改过 | 改已发布文章会**重新进审核** | 回落审核中，别写成新发一篇 |

```bash
curl -sL --max-time 30 "https://developer.aliyun.com/article/<aid>" \
  -o D:/ai-case-library/tmp/ali_<aid>.html -w "HTTP=%{http_code} SIZE=%{size_download}\n"
# 再数：Minetest / 体素 / Lua / 内容审核中 / 仅自己可见
```

⛔ 审核中**不再发第二篇**（阿里云当日配额 1，`decide('aliyun')` 已占额度）。过审后需重新独立回读才能补 `published`。

## 改稿双回读五项判据（两朵云）

`scripts/rewrite_yun_draft.py` 只负责写；`scripts/_oneoff/verify_tc_rewrite.py --register` 负责**独立只读回读 + 条件登记台账**。

```
① rid == 目标 draft id
② 标题一致
③ 新正文命中（归一化后比较）
④ 旧稿首句 OLD_GONE（用改稿前的备份做基准）
⑤ 草稿总数 before == after（没有新建第二份）
```

⚠ **④ 有个失效条件**：新旧稿**首句相同**时（改稿往往只补段落，开头没动），这一项永远假红、判成「只追加没替换」。
此时改用「同帧长度 ≈ 新稿长度，且明显不同于旧稿长度」——2026-11-14 改腾讯云 Minetest 稿就是这么判的（#171）。

⚠ 归一化必须做：平台 `plain` 字段压掉空格并剥掉 Markdown `>`，
`> OpenTTD 是经典…` 会变成 `OpenTTD是经典…`。判据用
`norm = lambda s: "".join(s.split()).lstrip(">")`，否则必然假红，且失败分支不登记台账。
⚠ `Y._connect()` 只起端口**不 attach 页面**，回读前必须先 `cdp.open()`，否则 `ws=None`。

## 改已发布文章回读（腾讯云实测，PRD #171）

四条判据，缺一条就写「待核」：

| # | 判据 | 怎么取 |
|---|---|---|
| ① | 编辑器长度 ≈ 新稿长度（±15%），且与旧稿长度**明显不同** | 同帧 `cm-content` 的 `textLength` |
| ② | 渲染正常：浏览器 `innerText` 无字面 `##`，`<h2>` 个数 = 稿件 `##` 标题数 | 页面 eval，⛔ 不看 HTML 源码 |
| ③ | 新稿独有词 ≥5 个全命中；旧稿独有句不再出现 | `verify_page.py --expect` 或脚本自带 probe |
| ④ | 页头「发布于 / 修改于 HH:MM」+ 平台列表状态 | 公开页 + 创作中心列表 |

⛔ **两个错判据（都实测误判过）**：
- HTML 里出现 `\n\n##` **不代表**渲染失败 —— 那是 JSON `content` 字段里 markdown 源文的转义，页面实际渲染正常。只有浏览器 `innerText` 里出现字面 `##` 才算坏。
- 「旧稿首句还在不在」**不能**用来判是否只追加 —— 新旧稿首句可能一字不差。用长度比对。

⚠ 摘要字段**不随正文更新**：编辑抽屉里的摘要是旧稿首段，改正文后摘要仍然是旧的。要统一得单独改摘要（用户确认后再动）。

### 只改摘要（PRD #173，工具 `_oneoff/set_tc_abstract.py`）

摘要**只在发布抽屉里**（`textarea.editor-publish-drawer__textarea-main`，React 受控 ⇒ 必须 value setter + `input` 事件；编辑页正文区没有摘要字段），改完必须点「确认发布」才保存 ⇒ 文章重新进一次审核。但 `createTime` / `publishTime` 不变，只刷新 `updateTime`（实测 13:53:37 → 14:41:59）。平台上限 **200 字**（读 `maxLength`）。

```bash
# 干跑：只读抽屉摘要 / 字数上限 / 四要素
CHROME_HEADED=1 python -X utf8 scripts/_oneoff/set_tc_abstract.py --article <id>
# 改 + 提交 + 回读（--cover 必给，否则封面被清）
CHROME_HEADED=1 python -X utf8 scripts/_oneoff/set_tc_abstract.py --article <id> \
    --text-file <txt> --cover out/toutiao/<case>/cover.png --go --confirm
```

🚨 **唯一可信的摘要回读源 = 公开页 `<div class="mod-header2__summary-content">`**（文章页顶部「概述」就是摘要）。两个错判据，都实测误判过：
- **编辑页抽屉回填的是旧快照**：提交成功后重开编辑页点「去发布」，抽屉里读回**仍是旧摘要**（实测旧值 174 字），会误判成「没生效」而重发一遍。
- **`<meta name="description">` 是平台运营文案，与抽屉摘要不同源**（实测抽屉 174 字 / meta 92 字、措辞也不同），改摘要它不变。

⚠ 封面：编辑已发布文章时抽屉封面恒读回 `is-empty`（不回填），提交时**必须重新注入同一张图**，否则线上封面被清空。提交后 `pic` 的 COS key 会换新（同一张图重新上传，`e60a07bf…` → `edb5b427…`），别把 URL 变了当成「封面被换掉」。

💡 公开页 HTML 里直接 grep 就能拿到 `"pic"`（封面 URL）、`"createTime"`、`"updateTime"`、`"plain"`（正文纯文本），验封面/验时间不必再开浏览器。

## 台账对账：六类差异（S7，2026-11-20 全平台实测）

对账是**平台列表 × 本地台账**的双向比对，判据只有一处：平台侧列表。

| 类别 | 定义 | 处置 | 工具 |
|---|---|---|---|
| **STALE** | 本地 `remote_id` 不在线上已发列表 | 按标题唯一命中 → 换真 id | `bili_published_reconcile.py` / `toutiao_published_reconcile.py` |
| **ORPHAN** | 线上有这篇、本地没登记 | 按标题唯一命中 → 补 `published` | 同上（`DUP_PUB` 除外，交人） |
| **PROMOTE** | 台账 `draft`、线上已发 | 改 `published` —— **不发这一步就会重发** | 同上 |
| **GHOST** | 已 published，但 `draft_remote_id` 指向的稿已不在草稿箱 | 清掉草稿 id | 同上 |
| **NO_ID** | `published` 但 `remote_id` 空 | 按标题补 id | B站/头条→对账脚本；小红书→`_oneoff/xhs_backfill_noid.py`；公众号→`wechat_backfill_appmsgid.py` |
| **DUP** | 两本账记**同一个远端 ID** | 合并，草稿侧时间写进 note | `ledger_health.py --apply`（仅此类） |

⚠ **双 ID 并存不是 DUP**：B站一篇已发 `53xxxxxx` + 草稿箱残留 `34xxxx` 是两个真实对象。
旧 `duplicates()` 按「case id 有交集」判冗余，会误合并 20 条；现口径只在「同一个远端 ID」时报，草稿侧读不到 id 的平台（小红书）仍按有交集算。

⚠ **另外五家走另一支**（CSDN / 博客园 / 知乎 / 阿里云 / 腾讯云）：台账只在 `platform_posts`，
用 `pub_reconcile.py`。前三家能拉已发列表 ⇒ 同样是上面这六类；两朵云**没有列表接口** ⇒
只能逐篇匿名公开页核验，多出四类：`TITLE_MISSING`（台账 title 为空 → 回填）、
`TITLE_DRIFT`（发后改过标题，只报告）、`GONE`（真 404）、`AUDITING`（有审核横幅）。
**空标题不是「线上没有」的证据** —— 判成 STALE 就会把真发过的稿改成未确认。
写盘行还要显式带 `published_at`（`upsert_post` 默认填 now，历史稿补账会吃掉当日档期）。

⚠ **PROMOTE 是重复发布的唯一根因**：B站一号 11-18 已发 `53985214` 却记 `draft`，11-20 只凭台账又发一篇 `53996900`，删除也不返还额度。**发前跑一次 `--online`，比发后补账便宜得多。**

## 台账补正标准流程

真值在 SQLite `data/ledger.db` 的 `platform_posts`（`cases.json` 只是镜像）。

```bash
# ① 先备份（必须）
cp data/ledger.db tmp/ledger_backup_<YYYYMMDD_HHMM>.db
```

```python
# ② 单行 UPDATE，⛔ 绝不调用 Manifest.save() 整本落盘（#82 会洗掉 remote_id/url/draft_id）
c.execute("update platform_posts set state=?, remote_id=? "
          "where case_id=? and platform=? and state='draft'", (st, rid, cid, p))
# 终点是草稿的行：清掉误填的 published_at，保留 state=draft 并写 note
c.execute("update platform_posts set published_at=NULL, note=? "
          "where case_id=? and platform=? and state='draft'", (note, cid, p))
```

```bash
# ③ 复核：三条都要做
#   a) 逐行读回 state / remote_id / published_at
#   b) publish_guard.check_dupe(p, cid) → ok=False（会拦明天重发）
#   c) publish_slot.decide(p) → today_count 不变（计数真值在 publish_kind_log.json）
#   d) 全库扫：select count(*) from platform_posts where state!='published' and published_at is not null
```

`published_at` **只属于 published 行**；draft 误填会让档期假满、或让明天按 dedupe 重发同案例。
2026-11-08 只按授权补正了当日 3 条，全库另有 **205 条历史** draft 行带 `published_at` —— 清理需另行确认，别顺手全改。

### 🚨 `Manifest.save()` 为什么会洗台账 / 冲真值

`data/publish_manifest.json` 是 `platform_posts` 的镜像，`Manifest.save()` 落盘前会 `load()`：
**只要 db 里有对应行，就用 db 的 `state`（`_norm_state(updated_at)`）和 `at` 覆盖 manifest 现值**。
所以：

| 你以为在做 | 实际发生 |
|---|---|
| 改一条记录的 note | 全表按 db 重算一遍 —— db 里 `published_at` 空的 `published` 行会回落成 `draft_saved` |
| 顺手同步一下契约 | 24 条 `at` 被 `updated_at` 顶掉（`nutria/bilibili` 11-18 13:30 实发 → 10-14 13:29） |
| 用 `m.remove()` 删一行 | 该 case 其它平台的 `remote_id/url/draft_id` 可能一起丢（#82 是 `save()` 整本落盘时丢的） |

⛔ **单条改动不要碰 `Manifest` 类**：直接改 `data/publish_manifest.json`（文本级定点替换，保住 LF / indent / 无尾换行）+ 一条 SQL 补 db。
已经被刷坏：`scripts/_oneoff/repair_manifest_at_regression.py`（干跑优先）—— 以 `git show HEAD:data/publish_manifest.json` 为基准，
只做两件事：状态回退（按 `_STATE_RANK` 比）与「state 未变但 `at` 变早」的还原；**真推进（状态升级）一律保留**。

## 项目内回读 / 改稿工具清单

⚠ 路径按 2026-11-13 实测核正：一次性脚本在 `scripts/_oneoff/`、常驻脚本在 `scripts/`，**本清单里的工具全部已入库**；`tmp/` 只放产物（截图 / 抓包 / 备份 json / 日志），不要再往里写脚本。调用前先确认文件存在。

| 工具（相对 `D:/ai-case-library/`） | 用途 |
|---|---|
| `scripts/wechat_fifo.py --list` / `--go` | 公众号只读对账 / 真发（`--go` 自起有头 9222、两次扫码同一条命令） |
| `scripts/_oneoff/verify_wechat_published.py` | 公众号已发表列表按标题 + id 独立回读 |
| `scripts/rewrite_yun_draft.py` | 两朵云旧稿就地改稿（全选 + insertText） |
| `scripts/_oneoff/verify_tc_rewrite.py --register` | 腾讯云改稿独立只读回读 + 条件登记台账 |
| `scripts/_oneoff/verify_tc_list.py --aid --title-key` | 腾讯云创作中心列表首条回读（同进程自起 9228） |
| `scripts/list_tc_drafts.py` / `scripts/list_ali_drafts.py` | 两朵云草稿箱全量只读列举（找最久未发；11-13 由 tmp/ 提升为常驻）。⚠ 阿里云版依赖登录态：页面跳 `account.aliyun.com/login` 会 `LOGIN_REQUIRED` exit 3，先跑 `scripts/yun_login_keep.py --check` |
| `scripts/_oneoff/verify_tc_list.py --aid --title-key` / `scripts/_oneoff/probe_yun_login.py` | 标题字段 / 登录态只读探针；原 `tmp/check_tc_title.py` 硬编码 `draftId=342800`，已废弃，用通用版 |
| `scripts/_oneoff/update_tc_article.py --article <id> --file <md> --case <cid> [--go] [--confirm]` | **改已发布文章正文**（2026-11-14 新增）：替换正文 → 开抽屉 → 注入封面 → 四要素齐全才提交 → 独立回读（长度 + 新旧词 + `<h2>` 数） |
| `scripts/_oneoff/set_tc_abstract.py --article <id> [--text-file <txt>] [--cover <png>] [--go] [--confirm]` | **只改已发布文章摘要**（2026-11-14 新增）：缺 `--go` 只读抽屉（原摘要字数 / `maxLength` / 原创 / 标签 / 封面态）；`--cover` 无默认值，必给否则清封面；回读走公开页概述区 |
| `scripts/_oneoff/verify_tc_feed_md.py [md]` | 只读验证建稿「导入MD」：返回 ok + 首段命中 + `Ctrl+End` 跳文末末段命中（⛔ 不比 `innerText` 长度，CM6 虚拟滚动） |
| `scripts/_oneoff/probe_tc_import_md.py` | 只读探针：枚举 file input 并对比「直接喂 / 页内造 File / 拦截+点击」三条路的实际效果 |
| `scripts/_launch_9223.py` | 起 9223 有头窗口（toutiao / bilibili / xhs 共用 profile）。⛔ 别用 `wechat_publish._autostart_chrome_if_needed(port=9223)`，它套公众号 profile |
