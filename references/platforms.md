# 平台速查表（十入口 / 九平台在跑）

> 数据源：`scripts/publish_one.py` 的 `GATES` / `TERMINAL` / `VERIFY_HINT` / `FIFO_PLATFORMS`，
> `scripts/publish_slot.py` 的 `PLATFORMS` / `DAILY_QUOTA`。**改代码前以源码为准**，
> 下表是 2026-11-08 实测快照。
> 掘金已停发（不在 `PLATFORMS` 里），头条冻结至 2026-12-03（11-02 22:26 起禁言 30 天，PRD #141）—— 别按「十平台」逐个找。

## 总表

| 平台 | 选稿方式 | 日配额 | 脚本终点 | 人工点 | 独立回读口 |
|---|---|---|---|---|---|
| `wechat` 公众号 | **FIFO**（最久未发） | 1 | `published`（FIFO send） | **两次扫码**：登录 + 管理员验证 | 已发表列表按标题命中 + `scripts/_oneoff/verify_wechat_published.py` |
| `toutiao` 头条 | 档期候选 | 3 | `published` | 冻结中 | 「已发表」列表（内容管理里的草稿不算） |
| `xhs` 小红书 | **FIFO** | 1 | `published` | 无 | `data/xhs_published.json` 按标题 + 创作中心笔记列表 |
| `bilibili` B站一号 | **FIFO** | 1 | `published` | 无 | `data/bili_published.json` + 创作中心稿件列表 |
| `bilibili2` B站二号 | **FIFO**（固定游戏） | 1（**按号独立算**） | `published` | 无 | 游戏仓 `data/publish_state.json` 的 bilibili2 列 + 二号稿件列表**按标题** |
| `cnblogs` 博客园 | 档期候选 / `--gen` | 2 | `published` | 生成稿数字需人工裁定 | `cnblogs_publish.py list --n 5` + 公开页 curl |
| `zhihu` 知乎 | 档期候选 / `--gen` / **积压消化** | 1 | **`published`**（2026-11-19 起，publish 端点实测可用） | 无 | `zhihu_creator.py articles`（登录态已发表列表）+ `zhihu_creator.py list`（草稿箱移出）；**匿名公开页被反爬全挡，不可当回读** |
| `csdn` CSDN | 档期候选 / 游戏仓现成稿 | 2 | `published` | 无 | `csdn_publish.py list --query` + `verify_page.py --chrome csdn` |
| `tencentcloud` 腾讯云 | **人工技术向稿 / 旧稿改稿** | 3 | `published` | 覆盖旧稿需确认 | `scripts/_oneoff/verify_tc_list.py` + `verify_page.py --chrome tc` |
| `aliyun` 阿里云 | 档期候选 / 旧稿改稿 | 1 | `published`（**有审核态**） | **滑块** + 覆盖旧稿确认 | `data/yun_finalize.json` + 匿名 curl 公开页 |

`--gen` 只对 `GEN_PLATFORMS = (cnblogs, zhihu, csdn, aliyun)` 有效。
腾讯云**不在生成器里**：只收人工技术向稿，商务体旧稿曾被判「技术无关内容」驳回（PRD #89）。

⚠ 台账与平台对不上（体检报 STALE / ORPHAN / NO_ID / DUP）先走 `SKILL.md §S7`，判据表在 `references/verification.md §台账对账`。

## 端口 / profile 映射（成对给，串号会发错账）

| 端口 | 平台 | profile | 备注 |
|---|---|---|---|
| `9222` | 公众号 | `%LOCALAPPDATA%\Google\ChromeCDP` | 与三平台登录态互不可见 |
| `9223` | toutiao / bilibili / xhs | `%USERPROFILE%\chrome-debug-profile` | 三平台共用一份登录态 |
| `9224` | **bilibili2** | `%USERPROFILE%\chrome-bili2-profile` | ⛔ 端口与 profile 必须成对，否则串进一号账 |
| `9228` | tencentcloud / aliyun | `%USERPROFILE%\chrome-yun-profile` | 两朵云共用；`yun_login_keep.py --check` 只读自检 |

- 端口不在线是常态（本机 Chrome 每轮结束被整组回收），**不等于登录态掉了**。
- `_connect()` 只看端口在不在：9228 已被无头实例占住时，`CHROME_HEADED=1` 会直接复用它 ⇒ 用户看不到窗口，会误判成「又要登录」。
- 起浏览器 + 发布 + 回读必须**前台一条命令内完成**；后台任务会被整组回收。

## 闸释义（`GATES` 执行顺序即下表顺序，各平台子集不同，最多 10 道）

| 闸 | 拦什么 | 事故来源 |
|---|---|---|
| `dedupe` | `(case_id, platform)` 已发过 / 已有草稿 | 重复稿；`--force` 只绕这一闸 |
| `draft` | 稿件产物不存在 | 「有稿」判据与发布取稿不是同一处 ⇒ 打空 |
| `link` | 自家域名 / 索引站口气 / 引流话术 | 头条按「营销推广」禁言 30 天、下架 2 篇（禁言实为 11-02 22:26 起 30 天，「7 天」是误读，PRD #141） |
| `katex` | KaTeX 平台一段里两个 `$` 把数字吃成公式 | `$7,306` → 整段变斜体数学式 |
| `rules` | CSDN 金额密度 / 商业词表 | 生成稿金额 6 处 > 上限 3 被拦 |
| `tt` | 头条社区规范 block 级命中 | 文末「加社群」、可行性评分、内部核验日志 |
| `genre` | 腾讯云标题带金额 / MRR | 商务体裁被驳「技术无关」 |
| `title` | 标题非产品说明 / 带金额 | 九平台禁金额；改标题要同步 `retone_drafts.HTML_TITLES` |
| `template` | 形态闸：模板腔 / 机械栏目 / 内部黑话 | 「scrub_jargon」；「候选人/候选集」是正当术语，别误杀 |
| `cover` | 封面不存在 / 不是 `ok` | 腾讯云缺封面点发布是**静默失败**；`unknown` 永远不算通过 |
| `cover_remote` | 封面没在平台侧落库 | 本地有图但平台卡片为空 |
| `remote` | 两朵云没有远端草稿 id / 已发过 | 没上传就发 = 没有对象；已发再发 = 第二篇 |

## 各平台要点

### FIFO 四入口（wechat / bilibili / xhs / bilibili2）

统一走 `scripts/fifo_dedupe.py` 按 `(case_id, platform)` 剔已发；**`state=draft` 不论 `remote_id` 是否非空都不算已发**；别按会变的标题 / 草稿号认亲。

```bash
# 一号 / 小红书（publish_one 会自动进 FIFO 分支）
/c/Python315/python.exe -u -X utf8 scripts/publish_one.py --platform xhs --yes
# 二号唯一入口
/c/Python315/python.exe -u -X utf8 scripts/bili2_fifo_once.py --go
# 公众号唯一入口：--list 只读对账 / --go 真发（--go 自起有头 9222，两次扫码同一条命令）
/c/Python315/python.exe -u -X utf8 scripts/wechat_fifo.py --list
/c/Python315/python.exe -u -X utf8 scripts/wechat_fifo.py --go
```

⚠ **计划表 ≠ 实际执行**：`--all` 计划表里公众号/二号显示的是新写 case，真跑 `--all --yes` 会走 FIFO 发箱里最久那条（#88 同型坑）。
⚠ 二号五条口径：封面只能在建草稿时写 / 判重必须读**游戏仓**台账 / 认亲按产物 h1 不用 `make_title` / `-b2` 是产物后缀不是新 case / 别按台账旧标题认亲。
⚠ B站发表后 `aid` 会被重分配 ⇒ 按标题命中记账，不按 aid。
⚠ `--go` 会自设 `CHROME_HEADED=1`，由 `read_remote()` 拉起有头 9222，登录与发表在同一条前台命令内完成；但 `read_remote()` 拿不到 token 会直接 `SystemExit`、**不等人扫码** ⇒ 登录态已掉时先在窗口里登录公众号后台再重跑，别干等。
⚠ **小红书点发布后可能报假失败**：30 秒未跳 success 页、退出码 2，实际已发。**别重发**，查创作中心 `/new/note-manager`「全部(N)」首条（列表按时间倒序）—— 命中就补 `data/xhs_published.json` + db 单行，再 `check_dupe('xhs', cid)` 验拦得住（#169）。
⚠ 9223 掉登录时脚本只提示「请先人工登录」、**不等人扫码**；起窗口用 `scripts/_launch_9223.py`，⛔ 别用 `wechat_publish._autostart_chrome_if_needed(port=9223)`（会套公众号 profile）。

### B站：已发台账对账与删稿（2026-11-20 实测，PRD #203）

```bash
# 对账（干跑优先）：STALE 换真 id / ORPHAN 补登 / PROMOTE 改 published / GHOST 清幽灵草稿 id
/c/Python315/python.exe -X utf8 scripts/bili_published_reconcile.py [--apply]
# 删一篇（默认干跑；--show 只看详情）
/c/Python315/python.exe -X utf8 scripts/bili_article_delete.py --aid <aid> [--show] [--yes]
```

- **双 ID 并存是合法的**：一篇已发 `53xxxxxx` + 草稿箱残留 `34xxxx` 是**两个真实对象**，`_bucket_item` 故意两边都写。⛔ 别当重复合并（旧 `duplicates()` 就栽在这，误判 20 条）。
- **草稿 id 段能判账号**：一号 `342xxx–345xxx`、二号 `379xxx`。台账里 id 段与账号不符 ⇒ 大概率串号（`clawlink` 的 `376928` 实为二号 10-31 已发 `cv53699085`）。
- **发布后草稿会从箱里消失** ⇒ 台账 `draft_remote_id` 成幽灵（GHOST 22 条），不清就一直被写回草稿账。
- **发表时点只能读公开页** `read/cv<aid>` 的 `innerText`（「2026年10月30日 17:46」）；`x/article/viewinfo`、`x/article/cards` 都不返回 `publish_time`（cards 返 `{}`）。
- 删除端点 `POST member.bilibili.com/x/web/article/delete`（`aid` + `csrf=bili_jct`）→ `{"code":0}`；无 csrf 返 `-111`。判据 = 删后重拉已投稿列表，目标消失 + 条数 −1。
- 🚨 **删除不返还当日投稿额度**：删完当天这个号就废了，别指望「删了再发一篇」。

### cnblogs / zhihu

```bash
/c/Python315/python.exe -X utf8 scripts/publish_one.py --platform cnblogs --yes
/c/Python315/python.exe -X utf8 scripts/cnblogs_publish.py list --n 5
/c/Python315/python.exe -X utf8 scripts/zhihu_creator.py list
```

博客园走官方 MetaWeblog XML-RPC（`categories` 必含 `[Markdown]`），是接入成本最低的一路。

知乎（**2026-11-19 用户裁定，推翻 PRD #25**）：终点 = **发表**。规则固定为
**每天一篇消化积压**——`publish_one --platform zhihu` 优先发表台账（platform_posts
zhihu state=draft）里**最久**的一条（`zhihu_publish.py publish --id <rid> --case <cid>`，
走 `PUT zhuanlan/api/articles/<id>/publish` body `{}`，实测免 x-zse-96）；草稿积压 0
才按当日档期新写，且 `draft` 命令建稿后**自动发表**（`--draft-only` 是逃生口）。
⚠ 别把「建了草稿」说成「已发布」——发表判据 = 登录态已发表列表命中 + 草稿箱移出；
匿名公开页（API 404 / curl 403 / 无头渲染 40362）全被知乎反爬挡，**不可当回读通道**。

### csdn

```bash
/c/Python315/python.exe -X utf8 scripts/publish_one.py --platform csdn --yes
/c/Python315/python.exe -X utf8 scripts/csdn_publish.py list --query '<标题片段>'
/c/Python315/python.exe -X utf8 scripts/verify_page.py --url <url> --chrome csdn --expect '<5 词>'
```

⚠ `saveArticle` 没有真草稿语义，`pubStatus:"draft"` 会被无视直接发表；日配额 2 按**发表**计。
⚠ 脚本自报 `article_id=None` 是常态 ⇒ 必须靠「列表按标题命中 + 公开页」判。
⚠ 带封面提交会触发重新过审：接口返回成功但约 10 分钟不在列表、公开页 404 ⇒ **勿重发**。
✅ 2026-11-14 已修台账根因：`csdn_publish.remember()` 原先把 `state` 硬编码 `"draft"`、同时又写 `published_at`，导致每发一篇都要手工补；现改 `state="published"`（PRD #170）。若又出现 draft 行，先确认这个修复有没有被回退。

### tencentcloud / aliyun（两朵云）

```bash
# 建远端草稿（仅在箱空且用户确认新建时）；⛔ 必须 CHROME_HEADED=1，默认无头拿不到编辑器
CHROME_HEADED=1 /c/Python315/python.exe -u -X utf8 scripts/yun_draft_cdp.py --file <md> --case <cid> --platforms <p>
# 旧稿就地改稿（默认路径：箱里有旧稿）
CHROME_HEADED=1 /c/Python315/python.exe -u -X utf8 scripts/rewrite_yun_draft.py --platform <p> --draft <id> --file <md> --case <cid> --go
# 真发
/c/Python315/python.exe -u -X utf8 scripts/publish_one.py --platform <p> --case <cid> --force --yes
```

- ⛔ **两朵云建稿/改稿一律 `CHROME_HEADED=1`**：`yun_draft_cdp._connect()` 默认无头，无头下阿里云拿不到编辑器（报「等不到阿里云编辑器（`#title` 不出现）」）并白记一条 `ok:false` attempt。重跑前先只读核箱里有没有半成品（PRD #168）。
- ✅ **建稿时「导入MD」不再弹 Windows 文件选择框**（2026-11-14 修，PRD #172）：`_feed_md_file()` 先 `Page.setInterceptFileChooserDialog` 再点按钮，等 React 重建 input 后 `DOM.setFileInputFiles` 喂文件。⛔ 别改成「不点按钮直接喂 / 页内造 File」—— 实测两条都静默无效（点击前那个常驻 input 没挂 onChange），正文 30 秒仍空。⚠ 验证全文别比 `.cm-content.innerText` 长度：CM6 虚拟滚动只渲染视口（3878 字稿读回 768~1452），要 `Ctrl+End` 跳文末验末段。详见 `references/pitfalls.md §腾讯云导入MD`。
- ⛔ **「导入MD」在已有草稿上不替换正文**（静默留旧文）⇒ 必须走编辑器全选 + `Input.insertText`。
- 改完双回读五项判据：id 不变 / 标题一致 / 新正文命中 / 旧文首句消失 / 草稿总数不变；原文备份 `tmp/yun_draft_backup_*.json`。⚠ 若新旧稿首句完全相同，第 4 项会**永远假红** ⇒ 用「同帧长度 ≈ 新稿长度」代替（#171 实测）。
- 平台草稿列表的 `plain` 字段会**压掉空格并剥掉 Markdown `>`** ⇒ 判据必须归一化，否则必然假红（见 `references/pitfalls.md`）。
- 腾讯云 `tc_manage.py status` **自己不起 Chrome**，发布完浏览器被回收就会连不上 ⇒ 同进程包一层 `Y._connect()`（PRD #91）。
- 阿里云**登录态已固化**（`scripts/yun_login_keep.py --keep`，PRD #99）；反复要人工的是滑块 `aliyunCaptcha`（行为风控），存 cookie 解决不了。
- 阿里云三态详见 `references/verification.md`；改已发布文章会重新进审核。
- 🚨 **阿里云封面回读只有一个口：个人主页动态卡片的 `div.dynamic-image`**（`scripts/aliyun_cover_probe.py --aid <aid>`；退出码 0=有封面 / 2=卡片无封面 / 3=列表未展示=还在审核）。有封面的卡片里 `<img src=ucc.alicdn.com/pic/developer-ecology/<uid>_<hash>.jpg>`，没封面时**该节点根本不存在**。⛔ 别再拿「公开页有没有图」（无首图位、`og:image` 恒为默认图标）、「`draftDetail.coverUrl`」（对已发布文章读不到）、「编辑页文章图片列表」（页面态、重载即空）、「我的文章列表缩略图」（纯文字）当判据 —— 四个全证伪；传图本身只 PUT 到 OSS 预签名地址、**不调用任何落库接口**（PRD #192）。

### 改已发布文章（腾讯云实测，PRD #171）

改已发布文章**不能走 `publish_one`**，走 `scripts/_oneoff/update_tc_article.py`。四件必须知道的事：

| 项 | 事实 |
|---|---|
| 编辑入口 | **路径式** `https://cloud.tencent.com/developer/article/write-new/<articleId>`（公开页点「编辑」跳过去）。⛔ `write-new?articleId=xxx` 是**空白编辑器且不报错** |
| 正文格式 | 注入内容必须 `<!--markdown-->` + `> 摘要` + 正文；漏前缀 ⇒ 按纯文本存、线上吐字面 `##` 与 `\n\n` |
| 封面 | 抽屉读回 `is-empty` / `files.length=0` 都是假的（不回填原封面）⇒ `inject_cover()` 拿到 `landed`/`staged` 才算有，空着提交会清掉线上封面 |
| 原创 | radio 要先点击再读 `checked`，首屏读回是 `null` |

判据：编辑器长度 ≈ 新稿长度（新稿与旧稿可能首句相同，别用「旧稿首句是否还在」判断）；渲染看浏览器 `innerText` 有无字面 `##`，不看 HTML（HTML 里的 `\n\n##` 是 JSON `content` 字段的源文）。提交后进审核时 URL 仍 200 ⇒ 台账保留 `state=published` + note 记重审。

**只改摘要**用 `scripts/_oneoff/set_tc_abstract.py --article <id> --text-file <txt> --cover <png> --go --confirm`（缺 `--go` 只读抽屉、不写盘；上限 200 字；`--cover` 无默认值，必带否则封面被清）。🚨 摘要回读只认公开页 `div.mod-header2__summary-content`：编辑页抽屉回填的是旧快照、meta description 是运营文案，两者都会把成功的改动判成失败（PRD #173，`references/verification.md §只改摘要`）。

## 公众号：改已发表文章摘要（2026-11-10 UI 改版实测）

- 🚨 **修改页 URL 必须带 `token`**：不带显示「请重新登录」，但那**不是掉登录**（同 profile 列表接口 / `_connect_mp()` 都正常）。
- 旧 `#js_description` textarea 在**已发表文章修改页**已不存在；摘要是 Vue 逐字符 `span.digest_char`，点单字只弹「修改/删除」且一次只准替换 1 个字；底部「修改封面和摘要」只是 `.back-to-top-btn` 悬浮滚动锚点，点封面只有「裁剪/替换」。
- 正解：`scripts/wechat_set_digest.py --appmsgid <id> --text-file <txt>`（缺省干跑：改编辑态 → `preview=1` 校验 → 恢复，不消耗次数），`--yes` 才提交；链路 `content_check(digest=最终摘要全文)` → `submit(seq)`。每篇 3 次修改机会、摘要 ≤120 字、**新摘要只在新转发卡片生效**。
- 判据只认**独立进程**回读 `appmsgpublish` 原始 `publish_info.appmsg_info[0].digest` 逐字命中 ＋ `remain_modify_count` 递减；⛔ 匿名公开页 `mp.weixin.qq.com/s/...` 是「环境异常／去验证」墙（HTTP 200 但无正文），不能当回读源。
- 边界：新建草稿编辑器的 `#js_description` 是否仍有效**未复测**，别擅自打开 `appmsg_edit` 新建页（会在平台侧凭空建空白草稿）。详见 `docs/PLATFORM_NOTES.md` §4 / PRD #125。

- 🚨 **标题禁破折号**（2026-11-10 用户裁定）：`publish_guard.scan_title()` 对新稿 block，已发表产物降 warn。微信已发表文章标题**最多改 3 个字**、正文最多 120 字，想整句重写只能「删了重建」；删除已发表文章强制 `mp-qrcheck` 管理员扫码 （API 直调 `operate_appmsg?sub=del` 无效），建议人在浏览器里点删。细节 `docs/PLATFORM_NOTES.md` 公众号节 / PRD #126。

## 冻结 / 停发

| 项 | 状态 |
|---|---|
| 头条 | 冻结至 **2026-12-03**（11-02 22:26 起禁言 30 天，推算 12-02 结束、本地闸保守多留一天；「11-10 解冻」是误读，从未解冻过，PRD #141），档期是真硬闸；禁言期内只读、九平台按八平台排期 |
| 掘金 | 已停发，不在平台表里 |
| 「轮到的类无稿」 | 只约束**新写**，不约束 FIFO（箱里有稿照发最久那条） |
