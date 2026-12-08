# 事故台账：按症状查根因

> 全部来自 `D:/ai-case-library` 的真实翻车，证据在 `docs/PRD.md` 编号条目与
> `.workbuddy/memory/2026-*.md` 当日流水。**没跑通的不许写成「已修好」**。

## 假绿（脚本说成功，其实没成）

| 症状 | 根因 | 正确做法 |
|---|---|---|
| `articleId` / `post_id` / `rc=0` / `exit 0` 都拿到了，公开页 404 | 接口成功 ≠ 立即可见 ≠ 已发表 | 按标题查已发表列表；CSDN 带封面提交会重新过审约 10 分钟 |
| CSDN 自报 `article_id=None` | 返回值不是判据 | `csdn_publish.py list --query` + `verify_page --chrome csdn` |
| 「保存: OK (NO_EL)」/「标题注入 ok」 | 按钮没点到、字段没落库也返回 OK 文字 | 独立回读草稿箱标题 / 正文字段（`scripts/_oneoff/verify_tc_list.py --aid <id> --title-key <片段>`；原 `tmp/check_tc_title.py` 硬编码 `draftId=342800`，已废弃） |
| `yun_finalize.json` 有 `published_at`，db 却是 draft | 提交记录被当成发表证据 | 三态判据：公开页 200 + 正文命中 + 无审核横幅 |
| 全量重传脚本自报「成功 N / 失败 0 / ETag 通过 N」 | 自报不是证据 | 独立匿名 GET 全量对象逐个比 ETag + 字节（PRD #97 实测 482/482） |
| `state=draft` 却带 `published_at` | 误填让档期假满 / 明天按 dedupe 重发 | 单行 UPDATE 清零；别改档期逻辑 |
| CSDN 发完台账停在 `state=draft`、`remote_id` 空 | `csdn_publish.remember()` 曾把 `state` 硬编码成 `"draft"`，同时又写 `published_at`（自相矛盾） | **2026-11-14 已修根因**（改 `state="published"`，PRD #170）。再出现先看 `remember()` 有没有被回退；`test_csdn_publish.py` 不断言 state，所以单测绿≠没退化 |

## 假失败（脚本说失败，其实成了）

| 症状 | 根因 | 正确做法 |
|---|---|---|
| 真发报 failed，但列表里有 | 判成功只看点按钮 / 返回值 | **按标题查列表 → 命中就回写台账，别重跑** |
| 改稿脚本报「正文没换成新稿」 | 平台 `plain` 压空格、剥 `>`，原判据带空格必然假红 | 归一化 `norm=lambda s:"".join(s.split()).lstrip(">")`；另跑独立回读脚本 |
| 刷新类操作报「超时 / 连接断开」 | warn 常伴随实际成功 | 回读核实，别看日志级别 |
| 建稿第一次报「未抓到建稿接口」，第二次成功 | 有头/无头实例差异 | 先只读回读草稿箱确认有没有建出来，再决定重试；别连建两份 |
| `longtail_sync.json` 里 `ok:false` 的批次键把 `dedupe` 染红 | 失败批次被当成已发 | `--force` 只绕 dedupe，其余闸仍硬拦 |
| 小红书点发布后 **30 秒没跳 success 页、退出码 2** | 判据只看成功页跳转，平台实际已发 | **别重发**：查创作中心 `/new/note-manager`「全部(N)」首条是否命中 → 命中就补 `data/xhs_published.json` + db 单行，再跑 `check_dupe('xhs', cid)` 确认拦得住（#169 实测「全部 39」首条即它） |
| CSDN 公开页匿名 GET 返回 **521** | CDN 层错误，**不是**「文章不存在」 | 用带登录态 `verify_page.py --chrome csdn` 判（当日 200 / 发布于 13:16 / 5 词全中，实为已发表） |
| 要判「CSDN 这篇还在不在」 | 匿名页 521 既不是 200 也不是 404，**永远拿不到证据** | 唯一判据是**已发列表** `pub_reconcile.pull_csdn(pages=6)`（CSDN 是 10 条/页，24 条 6 页到 11-02）；列表里没有 + **作者本人确认删除**才落 `deleted`，工具 `scripts/_oneoff/fix_csdn_trustmrr_deleted.py`（db/manifest/`csdn_drafts._deleted` 三处单条 patch） |
| 把台账落成 `deleted` 后**再也发不出去** | `deleted` 在 `_STATE_RANK=5`（最高档）+ `fifo_dedupe.OCCUPIED_STATES` 里，`upsert_post` 不许回退 | 落 `deleted` 前先想清楚要不要重发；要重发得人工 `force_state=True` 或删行放开占位，别指望下一次发布自动冲掉 |
| 回读 `--expect` 有一个词没命中，其余全中 | 关键词是凭印象猜的，稿件里根本没这个词 | 词必须**从稿件正文取**（前 20 行的专有名词 / 文件名 / 技术术语）；曾拿「引擎」验 Lichess 稿而稿里没这词，换「GitHub/modules/源码」后全中 |

## 选稿 / 改稿

| 症状 | 根因 | 正确做法 |
|---|---|---|
| 计划表显示新写 case，实际发了箱里最久那条 | `--all` 走 FIFO 分支，计划表 ≠ 实际执行（#88） | 真发前单独跑 `publish_one --platform <p>` 看实际选谁 |
| 草稿箱有旧稿却另建了一篇新的 | 沿用「无稿 ⇒ 新建」的旧口径 | **用户 11-08 裁定：旧稿不合规则就在旧稿上改稿再发，不许另起新稿**（两朵云同样适用） |
| 「导入MD」后编辑器仍是旧文 | 已有草稿上导入 MD **不替换正文**，静默留旧文 | 编辑器全选 + `Input.insertText`；改完双回读 id 不变 / 总数不变 |
| 腾讯云旧商务体稿发出去被驳 | 「技术无关内容」体裁（PRD #89） | 改成技术向稿，别只换标题；腾讯云不在 `GEN_PLATFORMS` |
| B站一号/二号串号、发到错的账 | 端口 9224 与 profile 没成对给 | 二号固定 `9224 + %USERPROFILE%\chrome-bili2-profile`，判重读游戏仓 |
| 按 aid / 旧标题认亲失败 | B站 aid 会重分配；草稿账标题是平台镜像 | 按产物 h1 / `(case_id, platform)` 认亲；改本地 h1 别顺手改台账 |
| B站台账 `published_at` 记成几个月前 | 取的是 `bili_published.json` 的 `at`（当初**草稿同步**时间），不是发表时刻 | 认 `verified_at`；单行修正 `published_at`，note 保留草稿同步说明。档期本就读 `verified_at`，所以计数没错（#169） |
| 干跑只报「档期满 / remote 已发过」，看不到后面的闸 | 档期在闸链最前面，第一个 `✗` 之后的闸根本没跑 | 只想验稿就加 `--day <明天>` 隔日预演（#171），别改稿子去迁就它 |

## 内容 / 数字

| 症状 | 根因 | 正确做法 |
|---|---|---|
| 生成稿标题「支撑百万用户」，库里只有 115 活跃订阅 | LLM 把数字放大 | 回 `case_library` 核 `metrics` / `metric_note`，按真值重写 |
| 生成稿写「百万级用户」「年化数百万美元」，库里**根本没有这两个指标** | 模型从 MRR 与累计收入自行外推；`metric_note` 还明写「累计收入不可年化」 | **先核字段存在性再核数值**：`metrics` 里没有的指标（用户数 / DAU / 增长率）一个都不许写，标题里也不许；外推结论整段删（#168、#169） |
| 「倍数自然低」来自 1.6x | `metric_note` 明确标注**原文未证实** | 删掉整段推论，别润色 |
| `$10K` 被拼成「10 美元K」；金额 6 处 > CSDN 上限 3 | 生成器不做单位换算 / 不数密度 | 金额压到一句带时点背景；**改写归模型、事实裁定归代码**，不让模型做除法 |
| 标题带金额 / MRR | 腾讯云 `genre` 闸、九平台通用禁金额 | 标题 = 产品说明；改标题同步 `retone_drafts.HTML_TITLES` |
| 收入写成现值 | 收入是**快照**不是现值；ARR 是折算值不是独立 MRR | 一律回源 + 带时点与口径；「累计数」当「当期数」最易漏 |

## 台账 / 落盘

| 症状 | 根因 | 正确做法 |
|---|---|---|
| 一次保存洗掉全库 `remote_id/url/draft_id` | `Manifest.save()` 整本落盘（#82） | 单行 `UPDATE`；`repair_manifest_fields.py` 可修 |
| 调 `auth.get_secret({})` 抹掉 `admin.json` 的 `password_hash` | 「读」函数带写副作用 | 调别人的 `get_*` 前先确认无副作用 |
| 补台账后 `today_count` 虚高 | 误以为档期读 db 的 `published_at` | 档期真值在 `publish_kind_log.json` 按 `(日期, case_id)` 去重；只做交叉校验 |
| 整份重写 `data/*.json` 与晋升/发布并发 | 写盘竞争 | 串行；写盘走 `atomicio`；换口径先 `cp` 副本；⛔ 永远不要 `checkout/restore` 回滚数据台账 |
| 删掉重复草稿后计数没扣 | 计数口径含回收站 | `published_at` 只属 published 行；撤回的重复稿要扣 |
| **`git diff` 里 manifest 大片 `state` 回落、`at` 变早** | 为改一条记录调了 `Manifest.set()`；`save()` 前的 `load()` 会按 db 覆盖 `state`（`_norm_state(updated_at)`）与 `at` | 11-20 实测：改 clawlink 一条带出 **11 条 `published→draft_saved`** + **24 条 `at` 回退**（`nutria/bilibili` 11-18 实发被刷成 10-14）。⛔ 单条改动 = 直接改 JSON + 一条 SQL；已刷坏的用 `_oneoff/repair_manifest_at_regression.py`（以 `git show HEAD:` 为基准） |
| 体检报 20+ 条 DUP，点开都是「已发 `53xxxxxx` + 草稿 `34xxxx`」 | 旧 `duplicates()` 按「两本账 case id 有交集」判冗余；B站双 ID 是**两个真实对象** | 新口径只在「两本账记的是同一个远端 ID」时报；⛔ 别拿 `--apply` 去合并双 ID（11-20 误合并过一次，已从备份回滚） |
| DUP 修完 `verified_at` 全变成今天、note 被整条覆盖 | `ledger_health` 的 DUP 分支走了 `L.mark()`，mark 会盖 note + 刷 `verified_at` | 直接改记录再 `save()`；mark 只用于真正的状态推进 |
| 打完 `UPDATE draft_id=''`/`remote_id=''` 回读还是旧值 | `db.upsert_post` 有「空字段回填」（`if not row.get(k) and old.get(k)`），空值会被旧值救回来 | **清空只能走一条 SQL `UPDATE`**，写完单独回读；与 #82 `deleted` 盖不掉 `remote_id` 同源，11-20 清串号 `draft_id` 又踩一次 |
| 博客园补账后历史稿被算成「今天发的」，当日档期直接占满 | 调用方没带 `published_at`，`upsert_post` 给非 draft 行默认填 **now** | 补登/改状态一律显式带线上真实时点（博客园 `dateCreated`、CSDN `postTime`、知乎 `created`）；`pub_reconcile.py` 已内建 |
| 腾讯云 31 篇公开页全返回 987 字节空页 | 连续打响触发风控插页（单条隔 3 秒就正常 59KB） | 节流 + 退避；插页算「没取到证据」，**不算「线上没有」** |
| 小红书体检报 25 条「线上没有」，其实都在 | `posted_notes(page_size=)` **不生效**，固定 10 条/页（pages=2→20 / 3→30 / 5→45） | 探针 `pages=6`（60 条）；`_remote_xhs` 已改 |

## 台账对账（2026-11-20 全平台实测，PRD #203）

> 判据永远在**平台侧列表**。离线体检只能抓结构矛盾，抓不到「线上已发、记账写成 draft」。

| 类别 | 症状 | 根因 / 正确做法 |
|---|---|---|
| **STALE** | 本地 `remote_id` 不在线上已发列表 | 典型是六位草稿 id（B站 `342371`）被记成已发 id；按标题**唯一命中**换真 id |
| **ORPHAN** | 线上有、本地没登记 | 按标题在本地唯一命中才补；**已有已发 id 的 case 又冒同标题 ⇒ 重复稿，交人，不覆盖** |
| **PROMOTE** | 台账 `draft`，线上已发布 | 最危险的一类：FIFO 会当它没发过再发一遍（11-20 B站 7 条）。改 `published` |
| **GHOST** | 已 published，`draft_remote_id` 指的稿已不在草稿箱 | 发布后草稿会从箱里消失；不清就一直被 `_bucket_item` 写一行、体检永远报双 ID |
| **NO_ID** | `published` 但 `remote_id` 空 | 各平台一个补账口：B站/头条→对账脚本、小红书→`_oneoff/xhs_backfill_noid.py`、公众号→`wechat_backfill_appmsgid.py` |
| **DUP** | 两本账记同一个远端 ID | 合并成一条，草稿侧时间写进 note；**双 ID 并存不是 DUP** |

三条硬判据：

1. **唯一命中才动**（`scripts/title_match.py`）：0 个或多个命中都进 `unclaimed` 交人，绝不按相似度投票、绝不「看着像就换」。
2. **公众号 `appmsgid` 群发后会变**（`100000xxx` 草稿 id → `2247xxxxxx`），已发表侧只能按标题认；`wechat_sync.apply_fixes` 只改 status、不补 id。
3. **改完核「记录没丢」**：`git show HEAD:data/<平台>_*.json` 比 case 集合（11-20 基线 B站 78 / 小红书 70 / 头条 84），再看 `git diff --cached --stat` 有没有大幅删行。

### B站重复稿：先读发表时间，再删

- 发表时点**只能读公开页** `https://www.bilibili.com/read/cv<aid>` 的 `document.body.innerText`（形如「2026年10月30日 17:46」）。🚨 `api.bilibili.com/x/article/viewinfo` 与 `/x/article/cards` **都不返回 `publish_time`**（cards 返 `{}`），别在那两条接口上耗。
- 删除：`scripts/bili_article_delete.py --aid <aid>` 干跑 → `--yes` 真删。端点 `POST member.bilibili.com/x/web/article/delete`，参数 `aid` + `csrf`（取 `bili_jct` cookie）；**无 csrf 返 `-111`**，也正好证明端点存在。
- 判据只认独立回读：删后重拉已投稿列表，目标 aid 消失 + 条数 −1（11-20 实测 44→43）。
- 🚨 **删除不返还当日投稿额度**：删完当天这个号就报废了，别指望删了能再发一篇。
- **跨账号串号**：一号草稿 id 段 `342xxx–345xxx`、二号 `379xxx`。台账里出现「id 段对不上账号」的行，先去另一个号找（`clawlink` 的 `376928` 实为二号 10-31 已发 `cv53699085`，一号那行是幻影）。


## 本机 / 环境

| 症状 | 根因 | 正确做法 |
|---|---|---|
| 起好浏览器 / 扫完码，下一步窗口没了 | 本机后台任务被整组回收 | 起浏览器 + 发布 + 回读**前台一条命令内完成** |
| 回读脚本 `ws=None` / WebSocket 连不上 | `Y._connect()` 只起端口不 attach 页面 | 先 `cdp.open()`；`tc_manage.py status` 也不自起 Chrome（PRD #91） |
| `curl -o /tmp/x.html` 后 Python 读不到 | Git Bash 与 Windows 的 `/tmp` 不是同一路径 | 输出落到项目内 `D:/ai-case-library/tmp/` |
| `WinError 32` 读 Cookies 库 | Chrome 运行时独占文件 | 磁盘回读挪到「`Browser.close` 后、重启前」窗口；只读自检降级为 `BUSY` 提示 |
| CDP WebSocket `10053` / `TimeoutError` | 本地系统代理掐断 WS；20+ 标签页堆积 | 入口 pop 掉 `http_proxy`；单 tab 复用、结束即关；**批量必须串行** |
| `CHROME_HEADED=1` 却看不到窗口 | 9228 已被无头实例占住，`_connect()` 直接复用 | 先确认端口归属，必要时正常关闭再重起 |
| 两朵云建草稿报「等不到编辑器（`#title` 不出现）」 | `yun_draft_cdp.py` 默认无头，无头下拿不到编辑器（阿里云实测必现） | `CHROME_HEADED=1` 重跑；**重跑前先只读核草稿箱有没有半成品**，别连建两份。失败那次台账只记 `ok:false` attempt（#168） |
| 9223 起来后登录态不对 / 像是别的账号 | 用 `wechat_publish._autostart_chrome_if_needed(port=9223)` 起，它套的是**公众号 profile** | 起 9223 只用 `scripts/_launch_9223.py`；掉登录时脚本只提示「请先人工登录」、不等人扫码（#169） |
| 批处理接 `\| tail -N` 全程零输出 | 块缓冲 | `python -u` + `flush=True`，可接 `tee` |
| PowerShell 命令不回显 | 本机环境特性 | 走 Bash + `/c/Python315/python.exe -X utf8`；`.bat/.cmd` 不写中文 |
| 腾讯云建稿时**弹出 Windows 文件选择框**、无人值守整条命令卡住 | 点「导入MD」那一下会打开系统对话框（旧代码只能靠人工点取消） | 已修：`_feed_md_file()` 先 `Page.setInterceptFileChooserDialog` 再点，对话框被 CDP 拦掉（#172）。见下方「腾讯云导入MD」 |
| 腾讯云正文 30 秒仍空、`.cm-content` 只有 1 字 | 「不点按钮直接 `DOM.setFileInputFiles`」或「页内造 `File` 赋 `input.files`」—— 点击前那个常驻 input **没挂 onChange**，两条都静默无效 | 必须先点击「导入MD」（input 会被 React 重建），再喂文件。别为了躲弹窗去绕开点击 |
| 长稿注入后以为「只进了一部分」 | CodeMirror 6 **虚拟滚动**：`.cm-content.innerText` 只含视口行，3878 字的稿子读回 768~1452 字 | 别用 innerText 长度判全文；`Ctrl+End` 跳文末再验末段特征串（或落库后读平台正文） |

## 改已发布文章（腾讯云实测，PRD #171）

> 改已发布文章 = 编辑器高危写操作 + 重新审核，**不是**发新稿。别复用「建草稿」的假设。

| 症状 / 风险 | 根因 | 正确做法 |
|---|---|---|
| `write-new?articleId=<id>` 打开是**空白编辑器**，标题正文双空、还不报错 | 编辑入口是**路径式** `…/write-new/<articleId>` | 从公开页点「编辑」跳到正确地址；照 query 参数写正文会发一篇空稿 |
| 线上直接显示字面 `## 先说清楚` 和 `\n\n` | 正文注入漏了 `<!--markdown-->` 前缀，平台按**纯文本**存 | 注入内容 = `<!--markdown-->` + `> 摘要` + 正文；补前缀重提（`content` 字段变成 `<!--markdown-->\n> …` 才对） |
| 抽屉里封面显示空 / `is-empty` / `files.length=0` | 编辑场景**不回填原封面**，这几个信号都是假的 | 跑 `yun_finalize.inject_cover()`，只认 `landed`（qcloudimg 正式地址）或 `staged`（blob/裁剪框 = 文件已被接受，真上传在确认那一刻）。⛔ 空着直接确认会清掉线上封面 |
| 「原创」读回 `null` | radio 的首屏状态读不出来 | 先点击再读 `checked`；无该控件时按「不要求」处理 |
| 回读 HTML 里有 `\n\n##`，以为没渲染 | 那是 JSON `content` 字段里 markdown 源文的转义，不是页面显示内容 | 判渲染只看浏览器 `innerText` 有没有字面 `##`、`<h2>` 有几个 |
| 替换后被判「只追加没替换」 | 新旧稿**首句完全相同**，用「旧稿开头是否还在」判断必然误判 | 用同帧**长度**比对（编辑器长度 ≈ 新稿长度，且明显不同于旧稿） |
| 提交后平台显示「修改于 HH:MM + 审核中」 | 改已发布文章会重新进审核 | URL 仍 200 可访问时台账保留 `state=published`、note 记重审；出现「当前非审核时段，工作日 8:00 / 非工作日 9:00 恢复」就等下一时段再核，别反复提交 |
| 改完摘要，重开编辑页抽屉读回**还是旧摘要**，像是没生效 | 抽屉回填的是**旧快照**，不是服务端现值 | 摘要只认公开页 `div.mod-header2__summary-content`（顶部「概述」）；抽屉值永远别当判据（#173 实测误判过一次） |
| 改了摘要，`<meta name="description">` 一字未变 | meta description 是**平台运营文案**，与抽屉摘要不同源（实测 174 字 vs 92 字） | 别拿 meta 验摘要；同理别因为它没变就以为改失败 |
| 只改了摘要/正文，线上封面却没了 | 编辑已发布文章时抽屉封面恒读回 `is-empty`，空着提交就清空 | 提交前必须 `inject_cover()` 重新注入同一张图。⚠ 提交后 `pic` 的 COS key 会换新（同一张图重新上传），URL 变化不等于封面被换 |

工具：`scripts/_oneoff/update_tc_article.py --article <id> --file <md> --case <cid> [--go] [--confirm]`
（替换正文 → 开抽屉 → 注入封面 → 四要素齐全才提交 → 独立回读新旧词 + `<h2>` 个数）。

## 腾讯云「导入MD」：不弹文件选择框的正确姿势（PRD #172）

脚本自述 `yun_draft_cdp._feed_md_file(cdp, md_path)`，全程无需人工点取消：

1. `Page.enable` + `DOM.enable`
2. `Page.setInterceptFileChooserDialog {enabled: True}` ← **弹窗就在这里被拦掉**（页面收不到系统对话框，`onChange` 照常触发）
3. 真实点击「导入MD」（`_click_by_text`）→ `sleep(2)` 等 React 重建 input
4. `DOM.getDocument` → `DOM.querySelector('input[type=file]')` → `DOM.setFileInputFiles {nodeId}`
5. `finally` 关拦截；再等 `.cm-content` 有正文（>20 字），超时则重取一次 input 再喂

实测对比（2026-11-14，3878 字稿，探针 `scripts/_oneoff/probe_tc_import_md.py` + 验证 `scripts/_oneoff/verify_tc_feed_md.py`）：

| 路径 | 结果 |
|---|---|
| 不点击，直接 `DOM.setFileInputFiles(nodeId)` | ✗ 30 秒正文仍空（静默无效） |
| 不点击，页内造 `File` 赋 `input.files` + 派发 `input`/`change` | ✗ 同样无效 |
| **拦截 fileChooser + 点击 + 喂文件** | ✓ 2~7 秒载入，首段与末段特征串都命中 |

⛔ **别再试图「绕开点击」**：`input[type=file][accept=".md,.markdown"]` 虽然页面加载就常驻（`display:none`，父节点 `.cdc-article-editor__tool-list`），但只有点击那一刻 React 才重建它并挂上 `onChange`（实测 nodeId 57 → 58）。绕开点击 = 正文永远空。

## 授权边界（别替用户决定）

- 发布 / 覆盖平台草稿 / **改已发布文章正文** / 批量改文案 / 推远端 ⇒ **先确认**；删完全重复草稿副本可直接做。改已发布文章要提前说清「会重新进审核、期间可能短暂不可见」。
- 不擅自 `auth.py --set` 轮换 secret；免密核验走 `verify_cookie.py`。
- 用户说「不在电脑旁边」⇒ 所有需扫码 / 滑块 / 人工裁定数字的平台**全部停住**，并逐条报出停住原因。
- 超出当次授权范围的历史数据（如 205 条 draft 带 `published_at`）只记录，不顺手清理。
