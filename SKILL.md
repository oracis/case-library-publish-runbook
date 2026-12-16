---
name: case-library-publish-runbook
slug: case-library-publish-runbook
displayName: 案例库全平台发布实战 SOP
description: 把 D:/ai-case-library 的案例稿按档期规则发到九个内容平台的**可执行 SOP**：「档期判定 → FIFO 选稿 → 旧稿改稿 → 逐闸干跑 → 真发 → 独立双回读 → 台账落盘」，含每个平台的具体命令、人工介入点（扫码 / 滑块 / 数字裁定）、发布成功唯一判据、阿里云三态口径、两朵云建稿/改稿陷阱、已发布文章正文/摘要更新（腾讯云）与**台账对账**（STALE / ORPHAN / PROMOTE / GHOST / NO_ID / DUP 六类、重复稿删哪条、按标题补 id）。当用户说「全平台按规则发布文章」「今天发什么」「继续发」「我回来了，继续发」「发各个平台」「按档期发」「这个平台为什么没发」「发布失败要不要重发」「草稿箱有旧稿怎么办」「发完对一下台账」「按规则全发」「把已发布那篇改一下 / 补技术段落 / 同步线上正文」「只改摘要 / 摘要不对 / 摘要跟正文对不上」「批量改台账」「台账跟平台对不上」「体检报 STALE / ORPHAN / NO_ID」「这篇是不是重复稿」时使用。⚠ 只管案例库这条链路的**执行**；抽象编排原理见 `multiplatform-publish-core`，平台接口差异与合规红线见 `cn-social-platform-adapters`。
category: content-creation
subCategories: [content-social-media]
platforms: [WorkBuddy, Claude Code, Codex]
license: MIT
agent_created: true
version: 1.2.10
---

# 案例库全平台发布实战 SOP

> **定位**：把「按规则发一轮」从每次重新判断，变成照着命令走完的固定流程。
> 所有命令在 `D:/ai-case-library` 下执行，解释器统一 `/c/Python315/python.exe -X utf8`
> （WindowsApps 里的 python 是存根）。在其他工作区被触发时，先切到该目录。
> 十个入口（含冻结的头条）、九个平台在跑；掘金已停发，**不要按「十平台」找它**。

## 与另外两个 skill 的边界

| Skill | 管什么 | 什么时候读 |
|---|---|---|
| `multiplatform-publish-core` | 抽象编排：状态机、幂等、现役闸表、独立双回读判据（**v0.5.7**） | 设计 / 排查发布系统时 |
| `cn-social-platform-adapters` | **九平台**接口能力、认证门槛、合规红线与被拒案例（**v0.6.3**，现役速查见 `references/platform-matrix.md`） | 判断某平台能不能 API 直发 / 会不会违规时 |
| **本 skill** | **案例库这条链路怎么跑完一轮**：命令、判据、人工点、台账、**改已发布文章** | 用户说「发」「继续发」「按规则全发」「把线上那篇改一下」时 |

三者互补，不互相覆盖。本 skill 只写**已在本机实测跑通**的做法，未跑通的一律标注「未验证 / 轮空」。

## 十一条铁律（缺一条就会重演事故）

| # | 铁律 | 反面教材 |
|---|---|---|
| 1 | **真发前先确认范围**：发布 / 覆盖平台草稿 / 批量改文案 / 推远端都要用户明确点头；只读扫描随便跑。**但「补稿」是内部动作、不需要确认**——用户说「全平台发布 / 无稿写稿发」本身即已授权补稿真发，别把「本地无稿」当成要用户拍板的轮空项 | 12-08 把 B站二号/博客园/CSDN/两朵云/腾讯云列成「无稿阻塞」等用户质问才补做（MEMORY #6；用户 12-06/07/08 连纠三次）|
| 2 | **默认干跑，`--yes` 才真发；一次一个平台、串行** | 一次 `--all --yes` 等于拿九个平台的限额和审核一起赌 |
| 3 | **前台一条命令内跑完**：起浏览器、跑发布、回读在同一进程树；后台任务会被本机整组回收 | 扫完码窗口被回收 ⇒ 白扫；`tc_manage.py status` 自己不起 Chrome |
| 4 | **发布成功唯一判据 = 已发表列表按标题命中 + 公开页/草稿箱独立回读** | HTTP 200、`articleId`、`rc=0`、`exit 0`、脚本自报「成功 N」全都不是证据 |
| 5 | **三问**：「成功」是谁说的？计数包含什么（`全部(N)` 含回收站）？凭什么说修好了（没跑通不许写成已修好） | 假绿十九连 |
| 6 | **FIFO 是默认入口**：草稿箱非空先发最久且未发的一篇，箱空才新写；`state=draft` 不论 `remote_id` 是否非空都不算已发 | 计划表显示新写 case，真跑却发箱里最久那条 —— 计划表 ≠ 实际执行 |
| 7 | **旧稿不合规则就在旧稿上改稿再发，不许另起新稿**（用户 11-08 裁定，两朵云同样适用） | 误建 `342800` / `1709459` 后被迫停发，改回旧稿 `338076` / `1701411` |
| 8 | **真值在 SQLite**：`case_library` / `platform_posts`；`cases.json` 只是镜像。补台账用单行 `UPDATE`，⛔ 禁止 `Manifest.save()` 整本落盘 —— 它的 `load()` 会**先按 db 覆盖 `state` 与 `at`**，为改一条记录调用一次就把全表重刷 | 一次整本落盘洗掉全库 `remote_id/url/draft_id`（#82）；11-20 改 clawlink 一条，带出 11 条 `published→draft_saved` + 24 条 `at` 回退（`nutria/bilibili` 11-18 实发被刷成 10-14，PRD #203） |
| 9 | **改已发布文章 ≠ 发新稿**：入口是路径式 `write-new/<id>`、封面不回填、正文必须带 `<!--markdown-->` 前缀、提交后重新进审核 ⇒ 单独按 **S6** 走；**改摘要也一样，且摘要回读只认公开页概述区**（抽屉回填旧快照、`<meta description>` 是运营文案） | `write-new?articleId=xxx` 打开的是**空白编辑器且不报错**，照它写正文会发一篇空稿（#171）；按抽屉读回判摘要会把已生效的改动判成失败，差点重发一遍（#173） |
| 10 | **两朵云建稿 / 改稿一律 `CHROME_HEADED=1`**：`yun_draft_cdp.py` / `rewrite_yun_draft.py` 默认无头，无头下阿里云拿不到编辑器（`#title` 不出现），失败还白记一条 `ok:false` attempt | 无头建阿里云草稿超时一次，改有头后一次通过（#168） |
| 11 | **台账不是平台真相：发前先对账，发后才补账**。`state=draft` 不等于没发过，`published` 的 `remote_id` 也可能是草稿 id（`34xxxx` 六位）。发前跑 `ledger_health.py --online --platform <p>`，看到 STALE / PROMOTE / ORPHAN 先处置再发；重复稿**删早留新**，删之前必须读两篇公开页的发表时间 | B站一号 11-18 已发 `53985214` 却记 `draft`，11-20 只凭台账就重发 `53996900`；删掉也不返还额度，当日该号直接报废（PRD #203） |

配套口径（详细判据见 `references/verification.md`）：

- **阿里云三态**：跳转 `/article/<aid>` 只算「已提交」；审核中匿名公开页 404、带登录态页头显示「内容审核中」；只有**公开页 200 + 正文命中 + 无审核横幅**才落 `published`，否则 `auditing / published_at=NULL`。改已发布文章会重新进审核。
- **计数**：`published_at` 只属于 `published` 行（draft 误填会让档期假满）；`today_count` 只做交叉校验，真值是平台侧双回读；档期计数真值在 `publish_kind_log.json` 按 `(日期, case_id)` 去重。
- **B站发表时点认 `verified_at`，不认 `at`**：`bili_published.json` 的 `at` 可能是当初「草稿同步」的时间（曾把今天发的记成 2026-10-14）；档期读的是 `verified_at`，所以计数不会错，但 db 的 `published_at` 要按 `verified_at` 修。
- **数字**：金额必须带时点 + 口径且不许编；收入是快照不是现值，一律回源；「累计数」当「当期数」最易漏；**改写归模型、事实裁定归代码**，发布前人工裁定数字。**库里没有的指标一个都不许写**（没有用户数就别写「百万级用户」）。
- **🚨 正文出处句（2026-12-05 用户红线，MEMORY #30）**：任何稿件正文都**不许**出现「出处：TrustMRR、xxx 官方官网（2026-10-05 快照）。」这类显式来源行——它是审核判「营销导流」的高危特征。来源信息只放 **HTML 注释**（`make_article.py` 早这么做了；`gen_case_drafts.py` 12-05 已改）。代码闸 `publish_guard.EXPOSED_SOURCE` → `scan_content` 的「正文出处行」对所有平台 block；别把带时点的合法 `数据来源：…（2026-10 快照）` 一起误伤（那支是 `CANNED_SOURCE`，放行带时点的）。
- **🚨 薄稿不直接发（2026-12-05 用户红线，MEMORY #31）**：字数太少的稿（几百字的模板拼装稿）先按深度母版重写厚再发，**不许先薄后灌水凑字**。当天 easymix 643 字薄稿被驳回、同标题 2000+ 工程拆解版才过审。生成稿 `--gen` 是薄稿，**只是草稿起点，不是可发成品**，必须人工加厚成工程拆解视角再进发布。
- **标题**：产品说明式、九平台禁金额、禁破折号（`——`）；草稿账里的 `title` 是建稿时提交给平台的**标题镜像**，改本地 h1 别顺手改台账。
- **报 failed 先查列表，别重发**；报 success 先双回读，别庆祝。小红书点发布后「30 秒未跳 success 页」是已知假失败（#169）。

## 八阶段 SOP（S0–S7）

### S0 · 前置只读自检（不写任何数据）

```bash
cd D:/ai-case-library
/c/Python315/python.exe -X utf8 <skill>/scripts/preflight.py          # 只读体检：端口 + 台账 + 异常 draft 行 + 时点错位
/c/Python315/python.exe -X utf8 scripts/publish_slot.py                # 档期与当日配额（唯一事实源）
/c/Python315/python.exe -X utf8 scripts/publish_one.py --all           # 全平台计划表（干跑）
/c/Python315/python.exe -X utf8 scripts/publish_one.py --all --json    # 机器可读，用于逐平台核
```

`<skill>` 即本 skill 目录（`~/.workbuddy/skills/case-library-publish-runbook`）。
`preflight.py` 只读（stdlib、不写盘、不 import 项目代码），档期交给 `publish_slot.py`。
额外核五件事：

1. **人工是否在场**：公众号要扫码、阿里云要滑块、生成稿要人工裁定数字；不在场就把这几条全部停住，只跑全自动部分。
2. **CDP 端口**：`9222` 公众号 / `9223` 三平台（toutiao·bilibili·xhs）/ `9224` B站二号（**必须与 profile `chrome-bili2-profile` 成对给**）/ `9228` 两朵云（`chrome-yun-profile`）。端口不在线不等于登录态掉了 —— 本机 Chrome 每轮结束被回收是常态。
3. **登录态**：阿里云跑 `scripts/yun_login_keep.py --check`（只读）；反复要人工的是**滑块 `aliyunCaptcha` 不是登录**。
4. **冻结与配额**：头条曾因禁言冻结至 2026-12-03（11-02 22:26 起 30 天，PRD #141），**该冻结期已于 12-03 结束、12-05 起可发**——此行是历史注记，实时冻结状态**一律以 `publish_slot.decide()` 的 `frozen` 字段为准**，别再拿本行当硬闸（12-05 本可发却照旧注释误判过一次）。冻结 / 当日配额是真硬闸，「轮到的类无稿」只约束新写。
5. **今日是否已发满**：`today_count == quota` 的平台，`publish_one` 会**先被档期拦住、后面的闸一道都不跑**。只想验稿（改稿后 / 补技术段落）时加 `--day <明天>` 隔日预演，别把「档期满」当成「稿有问题」。
6. **发前对账**（铁律 11）：`scripts/ledger_health.py --online --platform <p>`。看到 PROMOTE（台账 draft / 线上已发）或 STALE 就说明台账与平台已脱节，**先走 S7 处置再发** —— 否则 FIFO 会把已经发过的再发一遍，删掉也不返还额度。

### S1 · 定范围（必须问用户）

把 S0 的计划表摊成一张清单再确认：哪些平台真发、误建草稿留着还是删、需人工的平台是否现在做。**一次问清，不要边发边问**。

🚨 **「无稿 / 空产物闸红」不是停住理由，是触发自己补稿的信号**（MEMORY #6；用户 12-06/07/08 连纠三次）：有旧稿就在旧稿上改稿再发（走官方通道，不另起新稿），没有就按深度母版写 2000+ 厚稿再发，**默认自己补，不问用户「发不发 / 补不补」**——写稿是内部动作，别被铁律 1 的「发布先确认」误覆盖（发布才需确认，补稿不需）。**只有三类才可报阻塞 / 剔除**：① 真·平台硬限（当日额度用完 / 审核中 / 冻结）② 内容禁区（宗教、被用户明确否决的稿，进 `TOPIC_BLOCK` 永久剔除）③ 需要用户数字裁定且数字缺失。**绝不允许**把「本地无稿」列成「轮空 / 待用户决定」甩回去。

用户不在场时照常执行「补稿 + 全自动 + 数字无需裁定」的子集，只把扫码 / 滑块 / 数字裁定这几条真需要人的停住，并如实报出停住了哪些——**「无稿」不在需停住的清单里**。

**代码闸兜底（2026-12-09，#326）**：上面这条已编译进代码——`publish_slot.decide()` 真无稿返回 `need_new_draft=True`（不再静默 blocked），`publish_one` 退出码 **4**（参数错误 2 / 普通失败 1），见码 4 立即新写稿再发、不许当「今天不发」收工；`--allow-same-kind` 显式改发另一类是合法出口。`publish_slot --draft-gaps` / `ledger_health --draft-gaps` 是当日轮空缺口的体检闸（有缺口 rc≠0），补稿重发后自动消解；豁免只认 `data/no_draft_waivers.json`（用户明确否决该篇才写，默认零豁免）。详见 `docs/RECORD-2026-12-09-blocked-audit.md`。

### S2 · 选稿

| 情形 | 做法 |
|---|---|
| FIFO 四入口（`wechat` / `bilibili` / `bilibili2` / `xhs`） | 草稿箱非空 ⇒ 发最久未发的一篇；统一 `fifo_dedupe.py` 按 `(case_id, platform)` 剔已发。**别按会变的标题或草稿号认亲** |
| 档期候选（博客园 / 知乎 / CSDN / 两朵云） | `publish_one --platform <p>` 干跑看它选哪篇；游戏仓现成稿在 `D:/open-source-games/content/<slug>/platform/<p>.md` |
| AI 稿缺货 | `--gen` 只对 `GEN_PLATFORMS = (cnblogs, zhihu, csdn, aliyun)` 有效；腾讯云**只收人工技术向稿**，不在生成器里 ⇒ 按技术向口径手写 |
| **草稿箱有旧稿但不合规则** | 在旧稿上就地改稿（铁律 7）。两朵云用 `scripts/rewrite_yun_draft.py`，⚠ **「导入MD」在已有草稿上不替换正文**，必须编辑器全选 + `Input.insertText`；改完双回读 id 不变 / 草稿总数不变，原文备份 `tmp/yun_draft_backup_*.json` |
| 缺封面（`cover` 闸红） | `scripts/mk_cover.py --out out/articles/<case>-cover.png`（600×360 纯几何、零依赖、不调生图 API）；⛔ 腾讯云缺封面点发布是**静默失败** |
| 生成稿数字硬伤 | 按库内真值重写：删掉「原文未证实」的推论、只留可回源数字并带时点与口径；不让模型做除法。**先核字段存在性**：`case_library.metrics` 里没有的指标（用户数 / DAU / 增长率）一律不写，标题里也不许出现 |
| **要改一篇已发布的文章** | ⛔ 不走 `publish_one`。按 **S6** 走。改**正文**：本地稿 → `--day` 隔日预演过闸 → 编辑页替换 → 独立回读（`scripts/_oneoff/update_tc_article.py`）。只改**摘要**：不动正文、不必过闸，直接 `scripts/_oneoff/set_tc_abstract.py`，但 `--cover` 必给、回读只认公开页概述区 |

### S3 · 过闸干跑（每平台一次）

```bash
/c/Python315/python.exe -X utf8 scripts/publish_one.py --platform <p> --case <cid> --force
# 当日配额已满 / 已发过，只想验稿时：隔日预演（档期按明天算，闸照跑）
/c/Python315/python.exe -X utf8 scripts/publish_one.py --platform <p> --day <YYYY-MM-DD> --case <cid> --force
```

`--force` **只绕 `dedupe` 闸**（标题 / 形态 / 封面 / remote 仍硬拦），用于补发或绕过失败批次造成的假红；⛔ 绝不用 `gen_platform_md.py --overwrite`。各道闸全绿才进 S4；闸名与拦什么见 `references/platforms.md`。

⚠ 干跑的输出**按闸的顺序**逐条给，档期（slot）在最前面：看到第一个 `✗` 就停在那里，后面的闸根本没跑 —— 别把「档期满 / remote 已发过」读成「稿子有毛病」。

### S4 · 真发（串行、前台、逐篇）

```bash
# 通用（默认无头即可）
NO_PROXY='*' timeout 540 /c/Python315/python.exe -u -X utf8 scripts/publish_one.py --platform <p> --yes

# 需人工：有头窗口，脚本会原地等滑块 / 扫码
CHROME_HEADED=1 NO_PROXY='*' timeout 560 /c/Python315/python.exe -u -X utf8 \
    scripts/publish_one.py --platform aliyun --case <cid> --force --yes

# 两朵云建远端草稿：⛔ 必须 CHROME_HEADED=1（默认无头拿不到编辑器）
CHROME_HEADED=1 NO_PROXY='*' timeout 540 /c/Python315/python.exe -u -X utf8 \
    scripts/yun_draft_cdp.py --file <abs md> --case <cid> --platforms <p>

# 公众号：先只读对账，再同一条前台命令内起有头 9222 完成发表（两步扫码）
NO_PROXY='*' timeout 300 /c/Python315/python.exe -u -X utf8 scripts/wechat_fifo.py --list
NO_PROXY='*' timeout 560 /c/Python315/python.exe -u -X utf8 scripts/wechat_fifo.py --go
# `--go` 自设 CHROME_HEADED=1；`--notify` 才是群发，默认发布模式不推粉丝、不占额度

# B站二号：唯一固定入口（端口 9224 + profile 成对）
NO_PROXY='*' CHROME_HEADED=1 /c/Python315/python.exe -u -X utf8 scripts/bili2_fifo_once.py --go
```

`-u` 是必须的（批处理输出块缓冲，接 `| tail -N` 会全程零输出）。每篇发完立刻进 S5，**不要攒一批再回读**。

⚠ **小红书掉登录时脚本不会等人扫码**，只提示「请先人工登录」。起 9223 窗口必须用 `scripts/_launch_9223.py`；⛔ 别用 `wechat_publish._autostart_chrome_if_needed(port=9223)` —— 它会把**公众号 profile** 套到 9223 上，起来的是别的登录态。

### S5 · 独立双回读 + 台账落盘

```bash
# 公开页正文（各平台 --chrome 值见 references/verification.md）
/c/Python315/python.exe -X utf8 scripts/verify_page.py \
    --url <公开页 URL> --title "<标题片段>" --expect "词1,词2,词3,词4,词5" --chrome <p> --show 200
```

判据与命令全表见 `references/verification.md`。收尾核三件事：

1. `platform_posts` 里 `state` / `remote_id` / `published_at` 与平台侧一致；**draft 行不许带 `published_at`**。
2. 补正**先分类再选工具**：① 只补空 `remote_id` → `scripts/backfill_remote_id.py --in <清单.json>`；② 陈旧 `published_at` 打回真时点（**只前进、拒绝回拨**）→ `scripts/fix_published_at.py --in <清单.json>`。两者**默认干跑只读校验、`--apply` 才写**（自带备份 + rowcount + 零漂移回读，别再手写 `cp` + 单行 `UPDATE`）；真值从平台侧回读核验后由调用方写进清单，工具不猜不联网。③ `state` / `note` / `title` 与 rid/pt 在**同一条原子 UPDATE** 的混合修复（如 PROMOTE 改 published）不属于 A/B，仍手写单行 `UPDATE`（先 `cp data/ledger.db tmp/ledger_backup_<ts>.db`）。写完一律跑 `publish_guard.check_dupe()` 验证会拦重发、`publish_slot.decide()` 确认计数不变。⛔ 已 published 行的 `published_at` 不许被旧值回拨（#330 `db._later_ts`）。
3. 写 `docs/PRD.md` 新编号（贴**实测命令 + 响应**，不写「已修好」的结论）与当日流水 `.workbuddy/memory/YYYY-MM-DD.md`。提交 / 推远端需另行确认。
4. 台账与平台对不上（体检报 STALE / ORPHAN / NO_ID / DUP，或 `git diff` 里 manifest 大量状态回落）⇒ **先走 S7**，别直接改。

### S6 · 改已发布文章（腾讯云实测，PRD #171 / #173）

改已发布文章**不是发新稿**：它是「编辑器里的高危写操作 + 重新审核」，和 `publish_one` 完全不是一条链路。阿里云另需滑块、且改完必然回落审核态。**改正文 / 只改摘要分成两条路，别混着跑**（改正文的脚本会连带做长度校验和封面注入，改摘要用不着）。

#### S6-a · 改正文

```bash
# ① 本地稿先过闸（配额已满用 --day 隔日预演）
/c/Python315/python.exe -X utf8 scripts/publish_one.py --platform tencentcloud --day <明天> --case <cid> --force

# ② 替换正文 → 开抽屉 → 注入封面；先不带 --confirm，核对四要素
NO_PROXY='*' CHROME_HEADED=1 timeout 300 /c/Python315/python.exe -u -X utf8 \
    scripts/_oneoff/update_tc_article.py --article <id> --file <abs md> --case <cid> --go

# ③ 四要素齐全（原创 = True / 标签非空 / 摘要字数正常 / 封面 landed|staged）后再提交
NO_PROXY='*' CHROME_HEADED=1 timeout 450 /c/Python315/python.exe -u -X utf8 \
    scripts/_oneoff/update_tc_article.py --article <id> --file <abs md> --case <cid> --go --confirm
```

四个必须记住的点（每一个都实测翻过车）：

| # | 事实 | 不这么做的后果 |
|---|---|---|
| 1 | 编辑入口是**路径式** `…/write-new/<articleId>`（从公开页点「编辑」跳过去） | `write-new?articleId=xxx` 打开的是**空白编辑器且不报错**，照它写正文会发一篇空稿 |
| 2 | 正文注入的内容 = `<!--markdown-->` + `> 摘要` + 正文 | 漏前缀 ⇒ 平台按**纯文本**存，线上直接吐字面 `## 先说清楚` 和 `\n\n` |
| 3 | 抽屉里封面读回 `is-empty` / `files.length=0` **都不可信**，编辑场景不回填原封面 | 直接确认发布会**把线上封面清掉**；必须 `inject_cover()` 拿到 `landed` 或 `staged`（`staged` = 文件已被接受，真上传发生在确认那一刻） |
| 4 | 「原创」radio 要**点击后再读 `checked`** | 首屏读回是 `null`，会误判成「原创没选上」而反复重试 |

两条判据修正（否则必然误判）：

- ⛔ **别拿「HTML 里出现 `\n\n##`」判渲染失败** —— 那是 JSON `content` 字段里 markdown 源文的转义。判渲染只认浏览器 `innerText`（有没有字面 `##`）与 `<h2>` 个数。
- ⛔ **别拿「旧稿首句是否还在」判追加** —— 新旧稿首句可能一字不差（本次就是），会误判成「只追加没替换」。用**同帧长度**比对（编辑器长度 ≈ 新稿长度，且与旧稿长度明显不同）。

提交后：平台若显示「修改于 HH:MM + 审核中」而 URL 仍 200 可访问，台账**保留 `state=published`**、`note` 记明重审中；出现「当前非审核时段，工作日 8:00 / 非工作日 9:00 恢复审核」时不要反复提交，等下一个时段再核一次正文。

#### S6-b · 只改摘要

摘要**只在发布抽屉里**（`textarea.editor-publish-drawer__textarea-main`，React 受控 ⇒ value setter + `input` 事件），编辑页正文区没有这个字段。改完必须点「确认发布」才保存 ⇒ 同样重新进一次审核，但 `createTime` / `publishTime` **不变**，只刷新 `updateTime`。上限 **200 字**（读 `maxLength`）。

```bash
# ① 干跑：只读抽屉现状（原摘要字数 / 上限 / 原创 / 标签 / 封面态），不写任何东西
NO_PROXY='*' CHROME_HEADED=1 timeout 300 /c/Python315/python.exe -u -X utf8 \
    scripts/_oneoff/set_tc_abstract.py --article <id>
# ② 写入 + 提交 + 独立回读（--cover 必给，该脚本没有默认封面路径）
NO_PROXY='*' CHROME_HEADED=1 timeout 420 /c/Python315/python.exe -u -X utf8 \
    scripts/_oneoff/set_tc_abstract.py --article <id> \
    --text-file <摘要 txt> --cover out/toutiao/<case>/cover.png --go --confirm
```

三条必须记住（都实测翻过车）：

| # | 事实 | 不这么做的后果 |
|---|---|---|
| 1 | 摘要唯一可信回读源 = 公开页 `div.mod-header2__summary-content`（顶部「概述」） | 编辑页抽屉回填的是**旧快照**，提交成功后仍读回旧值 ⇒ 会误判成没生效而重发一遍 |
| 2 | `<meta name="description">` 是**平台运营文案**，与抽屉摘要不同源（实测 174 字 vs 92 字） | 拿它验摘要必然判失败；反过来它变了也不代表摘要改了 |
| 3 | 抽屉封面在编辑场景恒读回 `is-empty`，`--cover` 必给 | 空着提交会**清掉线上封面**。提交后 `pic` 的 COS key 会换新（同一张图重传），URL 变化 ≠ 封面被换 |

摘要文本先落 `drafts/newbatch/tencentcloud/<articleId>.abstract.txt` 再传，别用 `--text` 现拼（引号、全角标点容易被 shell 吃掉）。

### S7 · 台账对账（体检红了 / 怀疑重复稿时）

对账的判据是**平台侧列表**，不是本地任何一本账。离线体检只能抓结构矛盾，抓不到「线上已发但记账写成 draft」——那类必须拉线上。

```bash
# ① 离线体检（只读）：状态自洽 / 字段缺失 / 双 ID / 记录一致性
/c/Python315/python.exe -X utf8 scripts/ledger_health.py --verbose
# ② 线上体检：拉平台真实列表比对（起浏览器 + 跑必须同一条命令内）
export CHROME_HEALED=1 && /c/Python315/python.exe -X utf8 scripts/_launch_9223.py --hold 900 > tmp/l9223.log 2>&1 &
LPID=$!; sleep 12
/c/Python315/python.exe -X utf8 scripts/ledger_health.py --online --platform bilibili --platform toutiao --platform xiaohongshu
kill $LPID 2>/dev/null; echo DONE
# 公众号换 9222：scripts/_launch_9222.py；两朵云换 9228
```

体检只报问题，**改账要在平台上取证**。六类差异与处置：

| 类别 | 含义 | 处置 / 工具 |
|---|---|---|
| **STALE** | 本地 `remote_id` 不在线上已发表列表（典型：`34xxxx` 六位草稿 id 被记成已发 id） | 按标题在线上**唯一命中**后换真 id：`bili_published_reconcile.py` / `toutiao_published_reconcile.py` |
| **ORPHAN** | 线上有这篇，本地压根没登记 | 同上，按标题在本地唯一命中才补；**已有已发 id 的 case 又冒出同标题 ⇒ 重复稿，交人裁定，不覆盖** |
| **PROMOTE** | 台账 `state=draft`，线上其实已发布 | 一并改 `published`。**这类最危险：FIFO 会当它没发过再发一遍** |
| **GHOST** | 已 published，但 `draft_remote_id` 指的稿已不在草稿箱（发布后就没了） | 清掉该草稿 id，否则 `_bucket_item` 一直写一行、体检永远报「双 ID 并存」 |
| **NO_ID** | 记着 `published`，`remote_id` 却是空 | 按标题补：B站/头条→对账脚本、小红书→`_oneoff/xhs_backfill_noid.py`、公众号→`wechat_backfill_appmsgid.py` |
| **DUP** | 两本账记的是**同一个远端 ID** | 合并成一条，草稿侧时间写进 `note` 留痕。⛔ **双 ID 并存不是 DUP**（见下） |

> 🚨 **第七类：审计字段被洗 —— 体检脚本抓不到，只能靠 diff**。公众号台账
> `data/wechat_published.json` 里 `publish_type / published_appmsgid / sent_via /
> send_reason / note / verified_at` 这几列**只有 JSON 有、db 里没有列**，任何
> 「从 db 重建 dict 再整本写回」都会让它们消失（11-24 实测丢 wagiff-app / homy
> 各 6 键共 12 处，PRD #224；同源 #203 的 `Manifest.save()`）。
> **发完一轮顺手 `git diff data/*.json`，两种丢失都要查**：「值被清空」**和**
> 「整个键被删」——只查前者会漏（11-24 第一版扫描漏报 12 处）。
> 修复用 `scripts/_oneoff/repair_ledger_field_drop.py`（只补 HEAD 有值、当前缺失或
> 为空的键，不 checkout 回滚）。代码侧两道回归已固化：`test_wechat_publish.
> LoadPublishedMergeTest`（读侧不许造窄视图）/ `SavePublishedMergeTest`（写侧必须合并）。

### S7-b · 另外五家（CSDN / 博客园 / 知乎 / 阿里云 / 腾讯云）

这五家的台账**只存在 SQLite `platform_posts`**（没有 per-platform JSON，也不走 `ledger.load`），
判据分两套，统一入口 `scripts/pub_reconcile.py`（`ledger_health --platform <p>` 也转发到这里）：

```bash
/c/Python315/python.exe -X utf8 scripts/pub_reconcile.py                 # 五家全跑，只读
/c/Python315/python.exe -X utf8 scripts/pub_reconcile.py --platform cnblogs --apply
/c/Python315/python.exe -X utf8 scripts/pub_reconcile.py --apply --apply-cloud   # 两朵云连状态降级
```

| 平台 | 能拿到什么 | 对账深度 |
|---|---|---|
| CSDN | `csdn_publish.list_published()`（cookie + HTTP） | 全类：NO_ID / STALE / PROMOTE / ORPHAN / DUP_PUB |
| 博客园 | `metaWeblog.getRecentPosts`（`cnblogs_publish.recent_posts`） | 同上 |
| 知乎 | `/api/v4/members/<token>/articles`（`zhihu_ledger_sync.fetch_published`） | 同上 |
| 阿里云 / 腾讯云 | **没有「我的文章」列表接口**（只有 CDP 才能翻的 UI 页） | 只能逐篇匿名公开页核验 ⇒ **做不到 ORPHAN** |

四条必须记住的：

1. **跨平台标题语料**：认亲不能只用本平台台账的 `title`。博客园 10-29~11-05 那批是**建台账之前**发的，
   本地 cnblogs 行根本不存在；靠 `title_corpus()`（全平台用过的标题）才认得出 11 篇漏登。
   仍要求**候选唯一**，`match_cases()` 命中 0 个或多个一律进 unclaimed。
2. **写盘行必须显式带 `published_at`**：`upsert_post` 在调用方没带这个字段时会给非 draft 行填 **now**
   ⇒ 历史稿补账被算成「今天发的」，直接吃掉当日档期。取线上真实时点（博客园 `dateCreated`、CSDN `postTime`、知乎 `created`）。
3. **两朵云要节流**：连续打响 31 条会全部回 **987 字节风控插页**（单条隔 3 秒就正常 59KB）。
   `--delay` 默认 1.5s + 每篇 3 次退避；插页算「没取到证据」，**不算「线上没有」**。
4. **空标题不是「线上没有」的证据**：`markdown-structure` / `shipfast` / `trustmrr` 三条阿里云行的病是 `title=''`，
   公开页好好的。所以分 `TITLE_MISSING`（回填标题）/ `TITLE_DRIFT`（发后改过标题，只报告）/
   `GONE`（真 404）/ `AUDITING`（有审核横幅）。**状态降级要 `--apply-cloud` 显式放行**。

博客园早期两行把 url 写进了 `title`（`cnblogs.com/thing-explainer/p/23511986`），id 用 `id_from_url()` 抠回来；
CSDN 作者名随账号不同，URL 前缀沿用旧行。

五条判据 / 红线：

1. **唯一命中才动**，全部走 `scripts/title_match.py`（归一化 + 唯一命中），绝不按相似度投票；命中 0 个或多个都进 `unclaimed` 交人。
2. **双 ID 并存是合法的**：B站一篇已发 `53xxxxxx` + 草稿箱残留 `34xxxx` 是**两个真实对象**，`_bucket_item` 故意两边都写。把「有交集」当重复会误合并 20 条（11-20 踩过，`duplicates()` 已改成只在「同一个远端 ID」时报）。
3. **公众号 `appmsgid` 群发后会变**（`100000xxx` 草稿 id → `2247xxxxxx`），已发表侧只能按标题认亲；`wechat_sync.apply_fixes` 只改 status、不补 id。
4. **重复稿删早留新**：先分别打开两篇公开页读发表时间，再删。B站删除 `bili_article_delete.py --aid <aid> [--yes]`（`POST member.bilibili.com/x/web/article/delete`，`aid` + `csrf=bili_jct`；无 csrf 返 `-111`）。⚠ **删除不返还当日投稿额度**，删完当天该号等于报废。
5. **改完必核「记录没丢」**：`git show HEAD:data/<平台>_*.json` 与现状比 case 集合，三平台应是零丢失（11-20 基线：B站 78 / 小红书 70 / 头条 84）；再看 `git diff --cached --stat` 里 `data/*.json` 有没有大幅删行。

⛔ **别为改一条记录调 `Manifest.set()`**：`save()` 前的 `load()` 会按 db 覆盖 `state`（`_norm_state(updated_at)`）和 `at`，一次无关写整本重刷 —— 11-20 实测带出 11 条 `published→draft_saved` + 24 条 `at` 回退（PRD #203）。单条改动 = 直接改 `data/publish_manifest.json` + 一条 SQL 补 db；已经刷坏了用 `_oneoff/repair_manifest_at_regression.py`（以 `git show HEAD:` 为基准，只修 state 降级与 `at` 回退，不碰真推进）。

## 人工介入矩阵

| 人工动作 | 平台 / 场景 | 前置条件 | 能否省掉 |
|---|---|---|---|
| 扫码登录 + 管理员扫码验证（**两次**） | 公众号 FIFO | `scripts/wechat_fifo.py --go` 自起有头 9222，登录与发表同一条前台命令 | ❌ |
| 扫码登录小红书 | xhs FIFO（9223 掉登录） | `scripts/_launch_9223.py` 起有头窗口，扫完同一条命令内接着发 | ❌ 脚本不等人 |
| 拖滑块 `aliyunCaptcha` | 阿里云发布、改已发布文章 | `CHROME_HEADED=1` | ❌ 存 cookie 解决不了；CDP 模拟被 `isTrusted` 打回 |
| 裁定生成稿数字 | `--gen` 出来的 AI 稿 | 用户看完库内真值 | ❌ 模型不做事实裁定 |
| 确认覆盖旧草稿 | 两朵云改稿 | 只读回读箱 + 明确授权 | ❌ 覆盖不可逆 |
| 确认同步线上正文 / 摘要 | 改已发布文章（腾讯云/阿里云） | 本地稿过闸 + 用户看过新稿 | ❌ 改完重新进审核，期间可能短暂不可见 |
| 确认删除 / 推远端 | 误建草稿、git push | 明确授权 | ❌ |
| 裁定重复稿删哪条 / 批量改台账 | 对账后的 STALE / DUP_PUB / 幽灵行 | **先出只读清单**（哪条对哪条、各自时间），用户点头才写盘；删除还要单独确认 | ❌ 删重不返还额度，且台账一改就影响档期 |

✅ **已从本表移除**：腾讯云建稿时手动点掉「文件选择框」——`_feed_md_file()` 用 `Page.setInterceptFileChooserDialog` 拦在 CDP 里，现在全自动（PRD #172，`references/pitfalls.md §腾讯云导入MD`）。

用户说「我不在电脑旁边」时，把上表涉及的全部停住，只发剩余全自动平台，并在回复里逐条列出**停住了什么、为什么**。

## 事故决策树（先查表，别现场猜）

| 症状 | 第一步动作 | 结论方向 |
|---|---|---|
| 脚本报 failed | **按标题查已发表列表**；命中就回写台账 | 别重发（多数是假失败） |
| 脚本报 success / `articleId` / `exit 0` | 跑 S5 双回读 | 没回读前一律不算发成 |
| CSDN 自报 `article_id=None` | 用 `csdn_publish.py list --query` + `verify_page.py` | 列表命中才算 |
| 阿里云公开页 404 / 页头「内容审核中」 | 落 `auditing / published_at=NULL` | 已提交未公开，**不再发第二篇** |
| 阿里云两篇稿「同一标题一篇驳一篇过」就推断「改写可过审」 | 别信——12-05 深度工程拆解版改写后**仍被驳回两次** | 驳回不吐具体理由；平台写法口径会变，过审与否只认双回读，不靠推断 |
| 用户口头说「审核通过」/ 脚本自报成功 | **登录态文章页看文案**：「内容审核中，请耐心等待」= 审核中；「抱歉,您所发布的内容未能通过审核」= 驳回 | 匿名页 404 只能判「未公开」，**区分不了审核中/驳回**；驳回文案比匿名页快，绝不口头补 published（12-05 用户说通过、独立回读实为驳回） |
| 两朵云草稿箱出现 2 条同标题同 md5 | 建稿脚本补点造成（第一次已落库、埋点回读太早）| 已加复核：`yun_draft_cdp` 补点前用 listDraft 多轮回读确认；发前仍回读草稿箱，重复稿删早留新（删草稿 `GET deleteDraft?aid=&p_csrf=`；删已发布文章是 `POST deleteArticle?articleId=&p_csrf=`，**必须 method:'POST'** 否则 405——两者别混） |
| `sync_longtail --publish` 发表成功后查不到台账 | 它只写 `yun_finalize.json`，**不写 db platform_posts** | 备份 db 后 `yun_state.record_aliyun_publish(case,draft,article,title)` 单行落 auditing；否则 dedupe 认为没发过 |
| 正文出现「出处：…官方官网（快照日）」 | `publish_guard` 的「正文出处行」block 拦下，来源改放 HTML 注释 | 审核判营销导流的高危特征，用户红线 #30；生成稿已改注释版 |
| 改稿脚本报「正文没换成新稿」 | 独立回读草稿箱（平台 `plain` 会压空格、剥 `>`） | 判据归一化，别重复覆盖 |
| 回读脚本 WebSocket 为 `None` | 先 `cdp.open()` attach 页面再 eval | `Y._connect()` 只起端口不 attach |
| Chrome 端口全不在线 | 前台一条命令内自起 + 发布 + 回读 | 别开后台任务 |
| 档期显示满额但列表没东西 | 查 draft 行是否误填 `published_at` | 定点清掉，别改档期逻辑 |
| 生成稿出现「百万用户」等夸张数字 | 回 `case_library` 核 `metrics` / `metric_note` | 重写，不带未证实推论；库里没有的指标一个都不写 |
| 小红书点发布后 30 秒没跳 success 页（退出码 2） | 查创作中心 `/new/note-manager`「全部(N)」首条 | 已知假失败：首条命中就补台账，**绝不重发**（#169） |
| 两朵云建草稿报「等不到编辑器（`#title` 不出现）」 | 先确认 9228 有没有被无头实例占住，再 `CHROME_HEADED=1` 重跑；重跑前只读核箱里有没有半成品 | 无头拿不到编辑器；失败那次只记 `ok:false` attempt、不污染台账（#168） |
| 改已发布文章后线上吐字面 `##` / `\n\n` | 检查注入内容有没有 `<!--markdown-->` 前缀 | 被当纯文本存了，补前缀重提（#171） |
| `write-new?articleId=` 打开是空白编辑器 | 改成路径式 `write-new/<id>`（从公开页点「编辑」跳） | query 参数无效且**不报错**，照它写会发空稿 |
| 回读 HTML 里有 `\n\n##`，怀疑没渲染 | 看浏览器 `innerText` 有没有字面 `##`、`<h2>` 有几个 | HTML 里那是 JSON `content` 字段的 markdown 源文，不是渲染失败 |
| 改完摘要重开编辑页读回**还是旧摘要** | 换回读源：匿名 GET 公开页 grep `mod-header2__summary-content` | 抽屉回填旧快照，多半已生效 ⇒ **别重发**（#173） |
| 摘要改了，`<meta name="description">` 一字未变 | 那是平台运营文案，与抽屉摘要不同源 | 不拿它当判据；同一刻公开页概述区已是新摘要 |
| 只改摘要 / 改正文之后线上封面没了 | 编辑场景抽屉封面恒 `is-empty`，空着提交就清空 | 提交前必给 `--cover` 重新注入同一张图；`pic` 的 COS key 会换新，不代表被换掉 |
| 小红书卡在「请先人工登录」 | 用户扫码；窗口用 `scripts/_launch_9223.py` 起 | 不是箱空，是 9223 登录态掉了 |
| 台账 `state=draft` 但感觉发过 / 发前不确定 | `ledger_health.py --online --platform <p>` 拉线上列表，看有没有 PROMOTE | **只凭台账就发 = 重复发布**（B站一号 11-20 事故）；发前必须先对账 |
| 体检报一堆 DUP，但都是「已发 `53xxxxxx` + 草稿 `34xxxx`」 | 这是**合法的双 ID 并存**，两个真实对象 | 别 `--apply` 合并；`duplicates()` 已改成只在「同一个远端 ID」时报 |
| 体检说小红书「线上没有」25 条，可它在 | `posted_notes` 的 `page_size` 不生效，固定 10 条/页 | 探针 `pages` 给 6（60 条）；`ledger_health._remote_xhs` 已改 |
| 想判两篇同标题哪篇发得早 | 打开 `read/cv<aid>` 读 `innerText` 里的「YYYY年MM月DD日 HH:MM」 | `x/article/viewinfo`、`x/article/cards` **都不给 `publish_time`**（cards 返 `{}`） |
| 删了重复稿，当天还是发不了 | 删除**不返还**当日投稿额度 | 当日该号按已用完排期，别等额度回来 |
| `git diff` 里 manifest 大片状态回落 / `at` 变早 | `Manifest.save()` 的 `load()` 按 db 覆盖了 state 与 at | 以 `git show HEAD:` 为基准修（`_oneoff/repair_manifest_at_regression.py`），以后单条改直接改 JSON + SQL |
| 一篇稿的 id 段跟账号对不上（`376928` 记在一号） | 一号草稿 id `342xxx–345xxx`、二号 `379xxx` | 先按 id 段判账号：该稿实为二号 10-31 已发 `cv53699085`，一号那行是串号幻影 |

完整事故台账与复现命令见 `references/pitfalls.md`。

## 资源导航

| 文件 | 什么时候读 |
|---|---|
| `references/platforms.md` | 动手前查某平台的档期、命令、终点、回读口、特有坑；含各道闸释义与端口映射 |
| `references/verification.md` | 发完之后选回读命令、写 `--expect` 关键词、判三态 / 假绿 / 台账补正 |
| `references/pitfalls.md` | 报错、判据假红、字段被洗、覆盖旧稿、改已发布文章等异常时按症状查根因 |
| `scripts/preflight.py` | 每轮 S0 跑一次；只读，输出档期 / 端口 / 今日台账 / 异常 draft 行 |

项目内工具不随本 skill 分发，均位于 `D:/ai-case-library/scripts/`，调用前先确认文件存在。
1.2.10（2026-12-16）更正 1.2.9 沿革措辞：源码仓随后已推到 1.2.9、再随本版推到 1.2.10，SkillHub / ClawHub / GitHub **三平台版本对齐**；内容除沿革与版本号外不变。
1.2.9（2026-12-16）frontmatter `description` 从 YAML 块标量（`|`）改为单行普通标量，消除发布预检的「块标量 / 过短 1 字符」两条 WARN（预检工具用朴素解析读块标量会读成 1 个字符；平台解析实务无差异）。文字内容不变，仅写法修正。发布当日先只重发两市场，源码仓一度保持 1.2.8；随后补齐——源码仓先推 1.2.9、本版再推 1.2.10，三平台已对齐（见 1.2.10）。
1.2.8（2026-12-16）S7 补正收口到两个正式工具：只补空 `remote_id` 走 `backfill_remote_id.py`、
陈旧 `published_at` 走 `fix_published_at.py`（均默认干跑、`--apply` 才写、自带备份与零漂移回读）；
混合原子写仍手写单行 UPDATE。配套 `published_at` 只前进不回退（#330 `db._later_ts`）。
1.2.7（2026-12-09）把红线 #6「无稿补稿再发」的**代码闸**写进 S1——`decide()` 真无稿返回 `need_new_draft` / `publish_one` 退出码 4 / `--draft-gaps` 体检闸 / `no_draft_waivers.json` 豁免，详见 `docs/RECORD-2026-12-09-blocked-audit.md`。
1.2.4（2026-12-05）固化两朵云驳回事故的三条红线与对应代码闸：①**正文出处句禁写**
（`gen_case_drafts` 改 HTML 注释 + `publish_guard.EXPOSED_SOURCE` 全平台 block，用户红线 #30）；
②**薄稿不直接发**（`--gen` 只是草稿起点，须人工加厚成工程拆解版，#31）；③**建草稿补点前
复核草稿箱**（`yun_draft_cdp` 用 listDraft 多轮回读，杜绝同 md5 重复稿）。另修正 S0 第 4 条
头条冻结的过期注记（12-03 已解冻，实时以 `publish_slot.frozen` 为准），并在事故决策树补
「驳回 ≠ 审核中」「用户口头通过须双回读」「发表脚本不写 db」三条判据。
1.2.3 把「审计字段被洗」写成 S7 的**第七类**：体检脚本抓不到，只能靠
`git diff data/*.json` 同时查「值被清空」和「整个键被删」；代码侧两道回归已固化
（`LoadPublishedMergeTest` 读侧 / `SavePublishedMergeTest` 写侧，PRD #224）。
1.2.2 只补两条判据到 `pitfalls.md`：「CSDN 这篇还在不在」只能看**已发列表**
（匿名 521 既非 200 也非 404）＋ 落 `deleted` 会永久占位、FIFO 不再重发。
1.2.1 新增的是**另外五家的已发侧对账**（S7-b：`pub_reconcile.py`）；
1.2.0 那批台账对账工具（S7）与 1.1.3 那批改已发布文章的工具仍在用：

| 工具 | 用途 |
|---|---|
| `ledger_health.py [--online] [--platform <p>] [--verbose] [--apply]` | 台账体检：离线查结构 / 状态 / 双 ID；`--online` 拉平台真实列表比 STALE / ORPHAN / PROMOTE |
| `bili_published_reconcile.py [--apply] [--json <f>]` | B站已发侧对账（STALE 换 id / ORPHAN 补登 / PROMOTE 改 published / GHOST 清幽灵草稿 id）；同一 case 已有已发 id 还冒同标题 ⇒ `DUP_PUB` 交人 |
| `toutiao_published_reconcile.py [--apply]` | 头条同上 + NO_ID（台账 title 空，标题取自 `out/toutiao/<case>/meta.json`） |
| `wechat_backfill_appmsgid.py [--apply]` | 公众号补 `appmsgid`（已发表侧只能按标题认亲，群发后 id 会从 `100000xxx` 变 `2247xxxxxx`） |
| `_oneoff/xhs_backfill_noid.py [--apply]` | 小红书补 `note_id`；补 `remote_id` 的空行优先用下面 `backfill_remote_id.py`（清单驱动、只补空、串号拒写） |
| `backfill_remote_id.py --in <清单.json> [--apply]` | **只补空 `remote_id`** 的正式入口（#333）：清单驱动、真值由调用方回读核验、只补空不覆盖、串号/重复/缺行/非 published 拒写；默认干跑，`--apply` 才写（备份 + 单条 UPDATE + manifest 单条 patch + rowcount + 零漂移回读） |
| `fix_published_at.py --in <清单.json> [--apply]` | **陈旧 `published_at` 打回真时点**的正式入口（#334）：只前进、拒绝回拨（早于 db 现值整批拒），草稿/deleted 行拒写；默认干跑，`--apply` 才写（备份 + 单字段 UPDATE + manifest `at` 单条 patch + rowcount + 零漂移回读） |
| `bili_article_delete.py --aid <aid> [--show] [--yes]` | B站删专栏（`x/web/article/delete` + `csrf`）；默认干跑、删后独立回读。⚠ 不返还额度 |
| `pub_reconcile.py [--platform <p>] [--apply] [--apply-cloud] [--delay <s>]` | **另外五家**已发侧对账：CSDN/博客园/知乎拉列表做全类对账；阿里云/腾讯云逐篇匿名公开页核验（没有列表接口，做不到 ORPHAN）。默认只读；`--apply-cloud` 才允许把「公开页看不到」的 published 落 auditing |
| `test_pub_reconcile.py` | 上面那支的纯函数回归锁（16 项：id 抠取 / 空标题不算证据 / 重复稿不覆盖 / 跨平台认亲 / 缺 case 不补登） |
| `title_match.py` | 共享标题判据（归一化 + 唯一命中），三个对账脚本共用，⛔ 别各写一份 |
| `_oneoff/repair_manifest_at_regression.py [--apply]` | manifest 整本重刷后修真值（以 `git show HEAD:` 为基准修 state 降级与 `at` 回退） |
| `_launch_9222.py` / `_launch_9223.py` | 有头窗口（公众号 / 三平台共用）；同一条命令内起 + 用 + 关。⛔ 别用 `_autostart_chrome_if_needed(port=9223)`（会套公众号 profile） |
| `_oneoff/update_tc_article.py --article <id> --file <md> --case <cid> [--go] [--confirm]` | 改已发布文章**正文**（替换 → 抽屉 → 封面 → 四要素 → 回读）；`--cover` 缺省 `out/toutiao/<case>/cover.png` |
| `_oneoff/set_tc_abstract.py --article <id> [--text-file <txt>] [--cover <png>] [--go] [--confirm]` | 只改**摘要**；⛔ 没有默认封面路径，`--cover` 必给 |
| `_oneoff/verify_tc_feed_md.py [md]` | 只读验证建稿「导入MD」是否零弹框 + 全文载入（跳文末验末段，不比 innerText 长度） |
| `_oneoff/probe_tc_import_md.py` | 只读探针：枚举 file input、对比「直接喂 / 页内造 File / 拦截+点击」三条路 |
| `yun_draft_cdp.py --platforms <p>` | 两朵云建稿，必须 `CHROME_HEADED=1`；`_feed_md_file()` 已拦掉文件选择框 |
