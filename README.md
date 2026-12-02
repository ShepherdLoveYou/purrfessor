<a id="top"></a>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg">
  <img src="docs/banner-light.svg" width="100%" alt="Purrfessor · 喵教授 — your Canvas day, on one encrypted page / 每天一页，Canvas 上要做的事一目了然">
</picture>

<p align="center">
  <a href="https://github.com/ShepherdLoveYou/purrfessor/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/ShepherdLoveYou/purrfessor/test.yml?branch=main&label=tests&logo=githubactions&logoColor=white&style=flat-square" alt="Tests"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white&style=flat-square" alt="Python 3.11 | 3.12 | 3.13"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/ShepherdLoveYou/purrfessor?style=flat-square&color=2f6fd6" alt="MIT License"></a>
  <a href="https://github.com/ShepherdLoveYou/purrfessor/commits/main"><img src="https://img.shields.io/github/last-commit/ShepherdLoveYou/purrfessor?style=flat-square&logo=git&logoColor=white" alt="Last commit"></a>
  <a href="https://github.com/ShepherdLoveYou/purrfessor/stargazers"><img src="https://img.shields.io/github/stars/ShepherdLoveYou/purrfessor?style=flat-square&logo=github" alt="Stars"></a>
  <br>
  <img src="https://img.shields.io/badge/Canvas-LMS-E4032E?logo=instructure&logoColor=white&style=flat-square" alt="Canvas LMS">
  <img src="https://img.shields.io/badge/runs%20on-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white&style=flat-square" alt="Runs on GitHub Actions">
  <img src="https://img.shields.io/badge/hosted%20on-GitHub%20Pages-222222?logo=githubpages&logoColor=white&style=flat-square" alt="Hosted on GitHub Pages">
  <a href="https://ai.pydantic.dev"><img src="https://img.shields.io/badge/agent-PydanticAI-E92063?logo=pydantic&logoColor=white&style=flat-square" alt="PydanticAI"></a>
  <img src="https://img.shields.io/badge/Gemini-free%20tier-8E75B2?logo=googlegemini&logoColor=white&style=flat-square" alt="Gemini free tier">
  <img src="https://img.shields.io/badge/%F0%9F%94%92%20page-AES--256-2E7D32?style=flat-square" alt="AES-256 encrypted page">
  <img src="https://img.shields.io/badge/cost-%240-brightgreen?style=flat-square" alt="Cost: $0">
  <img src="https://img.shields.io/badge/docs-English%20%2B%20%E4%B8%AD%E6%96%87-red?style=flat-square" alt="English + 中文">
  <img src="https://img.shields.io/badge/dependabot-enabled-025E8C?logo=dependabot&logoColor=white&style=flat-square" alt="Dependabot">
</p>

<p align="center">
  <a href="https://github.com/ShepherdLoveYou/purrfessor/generate"><img src="https://img.shields.io/badge/Use%20this%20template-%E4%BD%BF%E7%94%A8%E6%A8%A1%E6%9D%BF-2f6fd6?style=for-the-badge&logo=github&logoColor=white" alt="Use this template / 使用模板"></a>
</p>

**Purrfessor** reads your **Canvas** four times a day and publishes one **password-protected** page to GitHub Pages:
what to attend, what is due, and what changed since the last update. You never have to open Canvas just to find
out what you forgot.

**喵教授**每天 4 次读取你的 **Canvas**，在 GitHub Pages 上发布一页**加密**网页：今天上什么课、什么作业快到期、
和上次比有什么变化。再也不用为了"我是不是漏了什么"去翻 Canvas。

It runs entirely on **GitHub Actions**: no server, and nothing runs on your computer. It works for **any school
that uses Canvas**, and **UC Riverside** is the first built-in preset.

全部跑在 **GitHub Actions** 上：不需要服务器，也不用开着自己的电脑。**所有使用 Canvas 的学校**都能用，
**UC Riverside（UCR）** 是第一个内置的学校预设。

> [!TIP]
> Set `language = "zh"` and English Canvas content (titles, announcement summaries) is translated with Gemini;
> `language = "en"` needs no translation. The wizard cat's caption follows the language.<br>
> 配置 `language = "zh"`，Canvas 上的英文内容（作业标题、公告摘要）会用 Gemini 翻译成中文；
> `language = "en"` 则不翻译。巫师猫的配文也跟着语言变。

<table>
  <tr>
    <th>English</th>
    <th>中文</th>
  </tr>
  <tr>
    <td><img src="docs/screenshot-en.png" width="400" alt="Purrfessor in English: stats, next class and deadline, the wizard-cat meme and today's brief"></td>
    <td><img src="docs/screenshot-zh.png" width="400" alt="喵教授中文界面：统计卡片、下一节课和截止、巫师猫表情包、今日简报"></td>
  </tr>
</table>
<p align="center"><sub>Demo with made-up courses. / 演示数据，课程均为虚构。</sub></p>

---

## ✨ What's on the page / 页面上有什么

| | |
|---|---|
| ☀️ **Today · 今天** | Today's and tomorrow's classes, with live countdowns to the next class and the next deadline.<br>今天和明天的课；离下一节课、下一个截止还有多久（实时倒计时）。 |
| ✅ **To-do · 待办** | Everything due in the next two weeks, grouped by day; overdue work (with the date and how long ago) and just-submitted work shown separately, and big work with no due date folded in below. Every unfinished task, in Canvas or not, has a checkbox you tick yourself (kept on this device only); "next deadline" and the counters follow it. Work the teacher has graded counts as done, work Canvas still takes late says until when, and a task whose time passes while the page is open moves to overdue by itself.<br>两周内要交的作业按天分组；逾期的写明日期和逾期多久，刚交掉的单独列出，没有截止日期的大作业折叠在下面。每个没交的任务（不管在不在 Canvas 上）都有一个自己打勾的框（只存在这台设备上），"最近的截止"和计数会跟着变。老师批改过的算已完成；过了截止时间 Canvas 还收的会写明几点关闭；页面开着时过了截止的任务会自己移到"逾期未交"。 |
| 🗓️ **Timetable · 课程表** | A full-term calendar. Class times, rooms and instructors come from the school's class schedule; each day's deadlines sit in the top row.<br>整个学期的日历。上课时间、教室、老师从学校选课系统读取，每天最上面一行是当天的截止。 |
| 📣 **Announcements · 公告** | Recent announcements. Deadlines mentioned in them ("survey due next Friday") become to-dos.<br>最近的公告；公告里提到的截止（如"下周五前填问卷"）会自动变成待办。 |
| 📊 **Grades · 成绩** | The grade per course (when the instructor shows it), a points rate from graded work with a bar, missing and late counts.<br>每门课的总成绩（老师公开时）、已批改作业的得分率（带进度条），以及缺交、晚交数量。 |
| 🧠 **Today's brief · 今日简报** | An AI agent picks what to do first and why, with a concrete first step. It checks whether yesterday's advice was followed and learns from it.<br>AI 智能体告诉你今天先做什么、为什么、第一步做什么；它还会核对昨天的建议有没有被执行，并从中总结经验。 |
| 🔁 **Since last update · 和上次比** | New assignments, submissions, new grades (the five biggest, "Lab 5 graded: 144/150"), moved deadlines, withdrawn work, new announcements, timetable changes. A "Feedback" badge marks work with a teacher's comment. One snapshot a day is kept for 30 days.<br>新作业、刚交的、新出的成绩（只列最大的五项，如"Lab 5 出分了：144/150"）、截止改了的、被撤下的、新公告、课表变化；有老师评语的作业有"有评语"标记。每天存一份快照，保留 30 天。 |
| 🕒 **Data time · 数据时间** | Under the header: when Canvas was last read ("Data updated 11/27 15:11 PST · 3 hours ago"), amber after 8 hours. When Canvas or the class schedule cannot be read, the page keeps the last good schedule, term dates and to-dos, and says so at the top.<br>页头下面写数据是什么时候读的（"数据更新于 11/27 15:11 PST · 3 小时前"），超过 8 小时变琥珀色。Canvas 或选课系统读不到时，页面沿用上一次读到的课表、学期日期和待办，并在顶部说明。 |
| 🆕 **What's new · 更新日志** | One quiet line under the header; when the page has changed since you last looked, it says so, names the newest three, and "Got it" folds it away (remembered on this device). The full list is one tap away. See [the changelog](#whatsnew).<br>页头下面一行小字；页面自从你上次看过之后有变化时，会标出"新"、列出最新的三条，点"知道了"就收起来（记在这台设备上），完整列表点一下就能展开。见[更新日志](#whatsnew)。 |
| 📱 **Made for a phone · 为手机设计** | Phone first: a one-line title, nothing scrolls sideways, tick boxes with a 44 px tap area, dark mode that follows the system (also while the page is open), text contrast of at least 4.5:1, and names for screen readers.<br>手机优先：标题一行、不会左右滚动、打勾框的点击区域约 44 像素、深色模式跟随系统（页面开着时也会切换）、文字对比度不低于 4.5:1，读屏软件也有名字可读。 |
| 🧙 **The wizard cat · 巫师猫** | *"Tip: in 2026, you've wasted 38 weeks"*: whole weeks since January 1, live.<br>"小提示：你已经在 2026 浪费了 38 个星期了"——从 1 月 1 日算起的整周数，实时更新。 |

---

<a id="quick-start"></a>

## 🚀 Quick start / 快速开始

About 10 minutes. You need a GitHub account, Python 3.11 or newer, and the [GitHub CLI](https://cli.github.com)
(`gh auth login`).

大约 10 分钟。需要一个 GitHub 账号、Python 3.11 或更新版本，并安装 [GitHub CLI](https://cli.github.com)
（运行 `gh auth login` 登录）。

1. Click **[Use this template](https://github.com/ShepherdLoveYou/purrfessor/generate) → Create a new repository**
   and make it **public**: GitHub Pages is free only for public repositories, and your page is still encrypted.<br>
   点击 **Use this template → Create a new repository**，选 **Public**：免费账号只有公开仓库能用 GitHub Pages，
   页面本身是加密的。
2. Clone it and install. / 克隆并安装：
   ```bash
   git clone https://github.com/<you>/<repo> && cd <repo>
   python3 -m venv .venv && . .venv/bin/activate && pip install -e .
   ```
3. Run the setup and answer its questions. / 运行配置向导，按提示回答：
   ```bash
   purrfessor init
   ```
   <img src="docs/init-demo.svg" width="720" alt="purrfessor init: asks for preset, language and name, checks the Canvas token, stores the secrets, turns on Pages and starts the first deploy">

   - School preset, language and name. / 学校预设、语言和名字。
   - A **Canvas token**, checked against Canvas right away (Canvas → Account → Settings → *New Access Token*).<br>
     **Canvas token**，会当场验证是否可用。
   - A **site password**. / **网站口令**。
   - Optionally, a free **Gemini API key** from [aistudio.google.com/apikey](https://aistudio.google.com/apikey).<br>
     可选的免费 **Gemini API key**。

   It stores everything as encrypted GitHub Secrets, turns on GitHub Pages and starts the first deploy.<br>
   它会把这些存成加密的 GitHub Secrets，开启 GitHub Pages，并触发第一次部署。
4. About 3 minutes later, open `https://<you>.github.io/<repo>/`, enter your password and tick *remember me*.<br>
   大约 3 分钟后打开 `https://<你>.github.io/<仓库>/`，输入口令，勾选"30 天内记住我"。

> [!NOTE]
> To change something later (course names, extra classes, weekly tasks), edit `purrfessor.toml` and run
> `purrfessor config-upload`. Every option is explained in [`purrfessor.example.toml`](purrfessor/templates/purrfessor.example.toml).<br>
> 以后要修改（课程简称、额外的课、每周固定任务），编辑 `purrfessor.toml`，然后运行 `purrfessor config-upload`。
> 所有选项都在 [`purrfessor.example.toml`](purrfessor/templates/purrfessor.example.toml) 里有中英文说明。

| Secret / variable | | What it's for | 用途 |
|---|---|---|---|
| `CANVAS_TOKEN` | required / 必需 | Reads your Canvas (read-only use) | 读取你的 Canvas（只读使用） |
| `SITE_PASSWORD` | required / 必需 | Unlocks the page | 网页口令 |
| `PURRFESSOR_CONFIG` | required / 必需 | Your `purrfessor.toml`, never committed | 你的 `purrfessor.toml`，不进仓库 |
| `GEMINI_API_KEY` | optional / 可选 | Translation, announcement reading, today's brief | 翻译、理解公告、今日简报 |
| `PURRFESSOR_ENABLED` (variable / 变量) | required / 必需 | `true` turns on the deploy workflow | 设为 `true` 才会部署 |

<details>
<summary><b>Your own pages, and moving an existing site over / 自己的页面，以及迁移已有网站</b></summary>
<br>

- **Other pages.** Files in a `site/` folder in your repo are published as they are, next to the dashboard. To keep
  your own home page at the site root, move the dashboard into a subfolder:<br>
  **其他页面。** 仓库里 `site/` 目录下的文件会原样发布，和今日页面放在一起。想在网站根目录保留自己的主页，
  就把今日页面放进子目录：
  ```toml
  [site]
  path = "today"   # https://<you>.github.io/<repo>/today/
  home = true      # a "Home" link back to the site root / 顶部加一个回到网站首页的链接
  ```
- **Already have a Staticrypt site?** Commit its `.staticrypt.json`. Its salt is then used instead of the per-repo
  one, so "remember me" keeps working and the first run can still decrypt your last page and carry on from it.<br>
  **已经有用 Staticrypt 加密的网站？** 把它的 `.staticrypt.json` 提交到仓库，就会沿用里面的盐："记住我"继续有效，
  第一次运行也能解密上一份页面，接着往下比较和记忆。
- **Running `purrfessor init` again** keeps the secrets you already set: press Enter at each one.<br>
  **再次运行 `purrfessor init`** 时，已经设置过的 secret 直接回车就会保留。
- **Framework updates.** `git remote add upstream https://github.com/ShepherdLoveYou/purrfessor.git`, then
  `git pull --no-rebase upstream main`. `init` always works on your `origin` repo, never on the template.<br>
  **更新框架。** 添加 upstream 远程后运行 `git pull --no-rebase upstream main`。`init` 只会操作你自己的 `origin` 仓库，不会动模板。

</details>

---

<a id="options"></a>

## 🎛️ Options / 可选开关

Everything is on by default. Turn a part off in your `purrfessor.toml` (then run `purrfessor config-upload`):<br>
默认全部开启。想关掉哪一块，在你的 `purrfessor.toml` 里改（然后运行 `purrfessor config-upload`）：

```toml
[features]
agent = true        # today's brief by the AI agent (needs GEMINI_API_KEY) / 今日简报
meme = true         # the wizard-cat year counter / 巫师猫表情包
grades = true       # the grades card / 成绩卡片
undated = true      # the folded list of big work with no due date / 折叠的"没有截止日期"列表
# undated_min_points = 25   # only work worth at least this many points is listed / 至少多少分才列出
translate = true    # Chinese UI only: translate assignment titles / 仅中文界面：翻译作业标题
whatsnew = true     # the "What's new" strip under the header / 页面顶部的"更新日志"条
```

---

<a id="whatsnew"></a>

## 🆕 The changelog / 更新日志

The strip under the header tells you what changed **on the page itself** (not in your Canvas data: that is "Since last update"). It
is one quiet line; when there are entries this device has not seen, written within 14 days of the page's build day, it shows a *NEW* panel
with the newest three and a **Got it** button. "Got it" stores the newest entry's id in this browser (`purrfessor-whatsnew-seen`, never a
smaller one; a value that is not an id counts as nothing seen; with the browser's storage blocked the 14-day window decides). "behind the
scenes" entries are listed in the full list but never make the strip say *new*. A snapshot page keeps the list of its own day and stores nothing.
Turn it off with `whatsnew = false`.<br>
页头下面的这一条告诉你**页面本身**有什么变化（Canvas 数据的变化在"和上次比"里）。平时只有一行；有这台设备没看过的、在页面生成当天之前 14 天内写的条目时，
会展开一个标着"新"的面板，列出最新的三条，并有一个**知道了**按钮。点"知道了"会把最新条目的 id 记在这个浏览器里（`purrfessor-whatsnew-seen`，只增不减；
存的值不是 id 就当没看过；浏览器不让存数据时，由 14 天的窗口决定）。"幕后"类的条目只出现在完整列表里，不会让这一条写"新"。历史快照保留它那一天的列表，不会存任何东西。
想关掉就设 `whatsnew = false`。

**For template users / 用模板的人.** The entries are in [`purrfessor/changelog.toml`](purrfessor/changelog.toml), inside the package, so
`git pull --no-rebase upstream main` brings the entries together with the code they describe. Do not add your own entries in a copy
that keeps pulling (both sides write at the top of the file, which conflicts), and keep private names out of it: the template is public.<br>
条目写在 [`purrfessor/changelog.toml`](purrfessor/changelog.toml)，放在包里，所以 `git pull --no-rebase upstream main` 会把条目连同它们描述的代码一起拿到。
会一直拉取更新的副本里不要自己加条目（两边都写在文件最上面，会冲突），也不要写私人名字：模板是公开的。

**For whoever changes the template / 改模板的人.** Add one entry for each change someone would notice, newest first, **in the same commit**:<br>
每个别人会注意到的改动写一条，最新的写在最上面，**和改动放在同一个提交里**：

```toml
[[entry]]
id = "2026-12-01.07"      # the day and a number for that day; newer = bigger / 日期加当天的序号，越新越大
tag = "fix"               # new | fix | tweak | infra (optional; "infra" never makes the strip say "new") / 可选
zh = { title = "……", body = "……" }
en = { title = "…", body = "…" }
```

A title is up to 24 (zh) / 56 (en) characters and a body up to 140 / 260; `tests/test_changelog.py` checks the format, the order, both
languages and that the English text has no Chinese in it. A build that cannot read the file only loses the strip.<br>
标题最多 24（中文）/ 56（英文）个字符，正文最多 140 / 260；`tests/test_changelog.py` 检查格式、顺序、两种语言，以及英文里没有汉字。
文件读不出来时，页面只是没有这一条，其他照常。

The date in the id is the day the change is made, and a device is told about an entry for 14 days counted from that day. A change that
reaches a copy later than that (a push that slipped, a merge that waited) would never show there as new: before you push it, change the
date in its id to the day it ships (the ids still go down the file). Dates in the future are fine up to tomorrow; the test that checks
them uses the real clock.<br>
id 里的日期是改动完成的那一天，设备在这一天之后的 14 天内会被告知这一条。改动到达某个副本时如果已经晚于这个期限（推送拖了、合并等了很久），
它在那里就永远不会显示为“新”：推送之前，把 id 里的日期改成它真正上线的那一天（id 仍然要从上往下递减）。日期最多可以比今天晚一天；
检查这一点的测试用的是真实的时钟。

---

## 🔒 Privacy and cost / 隐私与费用

- **Free.** Public repositories get unlimited GitHub Actions minutes; four runs a day take about 3 minutes each.
  Gemini's free tier is enough.<br>
  **免费。** 公开仓库的 GitHub Actions 分钟数不限；每天 4 次，每次约 3 分钟。Gemini 免费额度就够用。
- **Encrypted.** The page is encrypted with [Staticrypt](https://github.com/robinmoisson/staticrypt) (AES-256) and
  decrypted in your browser. The URL is public, but the content is unreadable without the password. Before each
  deploy, the workflow checks that the page decrypts back to exactly what was built.<br>
  **加密。** 页面用 [Staticrypt](https://github.com/robinmoisson/staticrypt)（AES-256）加密，在浏览器里解密。
  网址是公开的，但没有口令什么也看不到。每次发布前，工作流都会验证页面能用口令解密回原样。
- **No third party sees you open it.** The deployed page loads its styles, calendar and icons from its own site (see
  [front-end files](#front-end)), so no CDN learns your address or when you look.<br>
  **没有第三方知道你打开了页面。** 部署后的页面从自己的网站加载样式、日历和图标（见[前端文件](#front-end)），没有任何 CDN 知道你的地址和打开时间。
- **Nothing personal in the repo.** Your token, password and config live in GitHub Secrets. Workflow logs contain
  only counts, never titles or text. Snapshots live inside the encrypted page itself: no database, no commits.<br>
  **仓库里没有任何个人信息。** token、口令、配置都存在 GitHub Secrets；运行日志只记数量，不记标题和内容。
  快照就存在加密页面本身里：没有数据库，也不产生提交。

> [!IMPORTANT]
> With a Gemini key, assignment titles and announcement text are sent to Google's Gemini API, and the free tier's
> data may be used by Google to improve its products. Leave the key out and everything else still works, with
> rule-based deadline reading instead.<br>
> 配置了 Gemini key 后，作业标题和公告内容会发送到 Google 的 Gemini API；免费版的数据可能被 Google 用来改进产品。
> 不配置 key 时其他功能照常，截止日期改用规则识别。

---

<a id="how-it-works"></a>

## ⚙️ How it works / 工作原理

```mermaid
flowchart LR
  cron["⏰ GitHub Actions<br>4× a day · 每天 4 次"] --> test["🧪 pytest<br>fake data · 假数据"]
  test --> files["📦 front-end files · 前端文件<br>npm pack, on the site itself<br>放在本站，不用 CDN"]
  files --> prev["📥 last page · 上一份页面<br>decrypted on the runner<br>在临时机器上解密"]
  canvas[("🎓 Canvas API")] --> build
  banner[("🗓️ Class schedule<br>选课系统 (Banner)")] --> build
  prev --> build["🛠️ purrfessor build"]
  gemini[("✨ Gemini<br>free tier · 免费")] -.-> build
  build <--> agent["🧠 AI agent · 智能体<br>read-only tools · 只读工具"]
  build --> enc["🔒 Staticrypt<br>AES-256"] --> check["✅ decrypt check<br>解密自检"] --> pages["🌐 GitHub Pages"]
```

```mermaid
timeline
    title A day with Purrfessor (US Pacific) / 喵教授的一天（美西时间）
    Midnight 午夜 : A new day, a new page : 新的一天，新的一页
    6 AM 早上 6 点 : Morning brief before class : 上课前的晨间简报
    Noon 中午 : Midday refresh : 午间刷新
    6 PM 傍晚 6 点 : What is due tonight? : 今晚要交什么？
```

Failing tests block the deploy, so the live page keeps the last good version. When Canvas, the class schedule or
Gemini is down, the page is still built and shows the reason at the top.

测试不通过就不部署，线上保留上一个正常的版本。Canvas、选课系统或 Gemini 出问题时，页面照常生成，并在顶部说明原因。

**When it runs / 什么时候运行.** The four daily runs are at 01:43, 07:17, 13:43 and 19:17 UTC: off the round minutes on purpose,
because GitHub starts scheduled runs late when many are queued at once, and the start of an hour is the busiest (here they started
8 minutes to 6 hours late, 2 hours on the median). A UTC time is a different clock time in summer and in winter: for US Pacific it
is 18:43 / 00:17 / 06:43 / 12:17 in summer (PDT) and 17:43 / 23:17 / 05:43 / 11:17 in winter (PST). For another time zone, change the four
`cron` lines in `.github/workflows/deploy.yml`, keep the minutes off the multiples of 5, and change the comment above them (it has the same table).
Nothing else has to change: the tests that read the cron lines and that comment are marked `template`, which your deploy gate and your copy's Tests
workflow leave out (your copy runs `pytest -m "not template"`; a plain `pytest` also checks the template's own schedule and fails for yours).<br>
每天 4 次，UTC 时间 01:43、07:17、13:43、19:17：故意不放在整点附近，因为同一时刻排队的任务多，GitHub 就会推迟启动，整点最挤（这里晚了
8 分钟到 6 小时，中位数约 2 小时）。同一个 UTC 时间在夏令时和冬令时对应不同的钟点：美西夏令时（PDT）是 18:43 / 00:17 / 06:43 / 12:17，冬令时
（PST）是 17:43 / 23:17 / 05:43 / 11:17。别的时区请修改 `.github/workflows/deploy.yml` 里的四行 `cron`，分钟数不要选 5 的倍数，它们上面的注释（里面有同样的对照表）也一起改。
除此之外什么都不用改：读 cron 行和这段注释的测试标了 `template`，你的部署闸门和你仓库的 Tests 工作流都不跑它们（你的仓库跑的是
`pytest -m "not template"`；直接跑 `pytest` 会连模板自己的定时设置也检查，你改过时间就会失败）。

**When something hiccups / 偶尔出错时.** Fetching the previous page, and each of the three steps that run Staticrypt (decrypting the previous
page, encrypting the new one, the check that it opens), are tried up to 3 times, and a deploy that GitHub refuses ("Deployment failed,
try again later") is tried once more; a failed fetch fails the run, so a site is never published without its archive. A previous page that
does not decrypt (the site password was changed) is said plainly in the log and the run goes on without the comparison. Staticrypt and the
keepalive action are pinned to exact versions.<br>
取回上一份页面、以及三个用到 Staticrypt 的步骤（解密上一份、加密新的一份、检查它能打开）都最多试 3 次；GitHub 拒绝部署（"Deployment failed, try again later"）时再试一次；取回失败会让这次运行失败，所以不会发布一个没有历史归档的网站。
上一份页面解不开（改过网站口令）时日志里会明说，这次运行不做对比、照常继续。Staticrypt 和 keepalive 动作都钉在确切的版本上。

---

<a id="front-end"></a>

## 📦 Front-end files and icons / 前端文件和图标

The page is plain HTML with [Tabler](https://tabler.io) (styles), [FullCalendar](https://fullcalendar.io) (the timetable) and
[Tabler Icons](https://tabler.io/icons). It does not load any of them from a CDN once it is deployed, and a visitor makes no
request to a third party.<br>
页面是普通的 HTML，用 [Tabler](https://tabler.io)（样式）、[FullCalendar](https://fullcalendar.io)（课程表）和 [Tabler Icons](https://tabler.io/icons)（图标）。
部署之后，这些都不再从 CDN 加载，访问者也不会向任何第三方发请求。

- **Self-hosted.** The workflow step *Fetch the front-end files* runs `purrfessor vendor fetch`: `npm pack` at the exact versions in
  [`purrfessor/vendor.py`](purrfessor/vendor.py), keeps only the 7 files the page needs (and FullCalendar's licence), and minifies FullCalendar (its npm package has no
  minified file: 864 KB becomes 326 KB, as jsDelivr does on the fly, with a pinned `terser`). They are published beside the page, in
  `<page>/vendor/<name>-<version>/`. A missing or empty file fails the run, so a page without its styles is never published; a second step
  checks that every file the built page links to is on the site. The page links to them with an **absolute path** (`--vendor-base`, which
  `purrfessor ci-env` prints as `VENDOR_BASE`): a snapshot is one folder deeper than the page, and a relative path would be right for only one
  of them. Without `--vendor-base` (a local run, the tests) the page links to the same pinned jsDelivr URLs.<br>
  **放在本站。** 工作流的 *Fetch the front-end files* 一步运行 `purrfessor vendor fetch`：按 [`purrfessor/vendor.py`](purrfessor/vendor.py)
  里的确切版本 `npm pack`，只留页面要用的 7 个文件（和 FullCalendar 的许可证），再把 FullCalendar 压缩（它的 npm 包里没有压缩版：864 KB 压成 326 KB，jsDelivr 也是现场压缩，
  这里用钉死版本的 `terser`），放在页面旁边的 `<页面>/vendor/<名字>-<版本>/`。缺文件或文件是空的，这次运行就失败，不会发布没有样式的页面；
  后面还有一步检查构建出来的页面链接到的每个文件都在网站上。页面用**绝对路径**链接它们（`--vendor-base`，`purrfessor ci-env` 输出的 `VENDOR_BASE`）：
  历史快照比页面深一层，相对路径只能对其中一个。不加 `--vendor-base`（本地运行、测试）时，页面链接到同样版本的 jsDelivr。
- **Never held up by a file.** The scripts are deferred, so the countdowns, ticks and counters do not wait for them. If FullCalendar or its
  theme fails to load (without the theme the calendar is raw buttons and columns), or they have not come after 8 seconds, the timetable
  card lists this week's classes and deadlines instead of staying empty. The note over the list says which it is ("could not be loaded, a
  refresh usually fixes it", or "still loading"), and the list gives way to the calendar if the files arrive late.<br>
  **不会被文件卡住。** 脚本是 defer 的，倒计时、打勾和计数不用等它们。FullCalendar 或它的主题加载失败（没有主题的日历只是一堆没样式的按钮和文字列），
  或 8 秒还没到，课程表卡片会改用列表显示这一周的课和截止，不会一直是空的。列表上方的说明会写清是哪一种（“没有加载出来，刷新一下通常就好了”，
  或“还在加载”）；文件晚到了就换回日历。
- **Icons are part of the page.** Each icon is an entry of [`purrfessor/icons.py`](purrfessor/icons.py), made by `scripts/gen_icons.py` from
  `@tabler/icons` at a pinned version (MIT) and written into the page by `render.icon("name")`: no 504 KB icon font, no empty boxes while it
  loads, and a misspelled name is an error when the page is built.<br>
  **图标就在页面里。** 每个图标是 [`purrfessor/icons.py`](purrfessor/icons.py) 里的一项，由 `scripts/gen_icons.py` 从钉死版本的 `@tabler/icons`（MIT）
  生成，用 `render.icon("名字")` 写进页面：不用下载 504 KB 的图标字体，加载时也没有空白方框，名字写错在生成页面时就报错。
- **The trade-off.** The files now come from GitHub Pages (cached for 10 minutes) instead of a CDN (cached for a year), so a repeat visit
  asks again; in return nothing depends on a second server. After you change a pinned version, snapshots older than the change still point
  at the old folder, which is no longer published: they lose their styles until they age out (30 days).<br>
  **代价。** 文件现在来自 GitHub Pages（缓存 10 分钟）而不是 CDN（缓存一年），所以再次访问要重新确认；换来的是不依赖第二个服务器。
  改了钉死的版本之后，比这次改动更早的历史快照还指向已经不再发布的旧文件夹：它们在 30 天内过期之前会没有样式。
- **Upgrading.** Change the version in `purrfessor/vendor.py` (Tabler 1.7.5, FullCalendar 7.1.0 and terser are pinned there) or `VERSION` in
  `scripts/gen_icons.py`, run the tests and look at the page in light and dark. Dependabot cannot see these. Snapshots older than a bump
  lose their styles until they age out (the trade-off above), but stay complete: every row, tick box and the week list are there
  (checked on a snapshot with no Tabler file), so there is nothing to reset.<br>
  **升级。** 改 `purrfessor/vendor.py` 里的版本（Tabler 1.7.5、FullCalendar 7.1.0 和 terser 都钉在那里），或 `scripts/gen_icons.py` 里的 `VERSION`，
  跑测试，再在浅色和深色下看一眼页面。Dependabot 看不到这些。比这次升级更早的历史快照在过期前会没有样式（见上面的“代价”），但内容是完整的：
  每一行、每个打勾框和这一周的列表都在（用一份没有 Tabler 文件的快照试过），不用重置任何东西。

---

## 🧠 The AI agent / AI 智能体

Built with [PydanticAI](https://ai.pydantic.dev) on Gemini's free tier, following the usual practice for agents
that act on your data.

用 [PydanticAI](https://ai.pydantic.dev) 搭建，模型用 Gemini 免费版，遵循处理个人数据时的业界通行做法。

- **Code computes the facts.** States, countdowns, overdue work and changes all come from code; the agent only
  ranks and explains.<br>
  **事实由代码计算。** 作业状态、倒计时、是否逾期、有什么变化都由代码算出；智能体只负责排序和解释。
- **Read-only tools.** 7 tools list tasks, the schedule, changes, task details, grades, announcements and feedback.
  None of them writes anything.<br>
  **只读工具。** 共 7 个工具：作业、课表、变化、作业详情、成绩、公告和执行反馈；没有任何能写入的工具。
- **Typed, validated output.** An unknown task id triggers a retry; text lengths are capped.<br>
  **输出有类型、有校验。** 引用不存在的作业 id 会被要求重试；文字长度有上限。
- **Hard limits.** At most 7 requests and 14 tool calls, falling back from `gemini-3.5-flash-lite` to
  `gemini-3.6-flash` to `gemini-flash-latest`.<br>
  **硬性上限。** 最多 7 次请求、14 次工具调用；模型按 `gemini-3.5-flash-lite` → `gemini-3.6-flash` →
  `gemini-flash-latest` 依次回退。
- **Fail-safe.** If anything goes wrong, the brief is hidden and the rest of the page is unaffected.<br>
  **失败不影响页面。** 出任何问题都只是不显示简报，页面其他部分不受影响。
- **Announcements are trusted.** They are official information from instructors and override Canvas when newer.<br>
  **公告是可信信息。** 公告是老师发布的正式信息，比 Canvas 更新时以公告为准。
- **Self-improving.** On the next run, code checks each suggestion (*done*, *missed*, *not due yet*, *can't check*).
  The agent reads that record and keeps at most 5 lessons about your habits; its memory travels in the encrypted
  snapshot.<br>
  **自改进。** 下次运行时，代码逐条核对上次的建议（已交、错过、还没到期、看不到）。智能体读取这些结果，
  维护最多 5 条关于你习惯的经验；它的记忆存在加密快照里，一代代传下去。

---

## 🏫 Add your school / 添加你的学校

Create `purrfessor/presets/<school>.toml`, using [`ucr.toml`](purrfessor/presets/ucr.toml) as the example.

参照 [`ucr.toml`](purrfessor/presets/ucr.toml)，新建 `purrfessor/presets/<学校>.toml`。

- `[school]` needs a name, the Canvas URL and a time zone.<br>
  `[school]` 写学校名称、Canvas 网址和时区。
- If your school uses **Ellucian Banner 9**, add `[banner]` for automatic class times, rooms and instructors. The
  public class search URL ends in `/StudentRegistrationSsb/ssb`; the preset also needs a regex for Canvas section
  codes, plus the term codes.<br>
  如果学校用 **Ellucian Banner 9**，再加 `[banner]`，就能自动读取上课时间、教室和老师。公开选课查询的网址以
  `/StudentRegistrationSsb/ssb` 结尾；预设里还需要一个解析 Canvas 班号的正则，以及学期代码。
- Add the holidays. / 写上校历假期。

Without Banner, list your classes under `[[classes]]` in your config. Pull requests with new presets are very welcome.

没有 Banner 的学校，在配置里用 `[[classes]]` 手动填课表。非常欢迎提交新学校预设的 PR。

---

## 🧪 Development / 开发

```bash
mise run setup && mise run test      # or / 或者: pip install -e '.[test]' && pytest
```

The tests use a fake Canvas, a fake Banner and a scripted model (`FunctionModel`). They step through time to cover
the task state machine, page invariants, time-zone and DST edge cases, both languages, every agent guardrail, the
self-improvement loop, the `init` wizard and a headless-Chrome smoke test. Dependabot proposes upgrades weekly, and
tests run on every PR. The deploy gate runs `pytest -m "not network and not template"`: tests that need the real CDN (jsDelivr) are left out of it, because a
hiccup there once cancelled four scheduled deploys; the Tests workflow runs them (all of them on a PR, and alone on a push to a deployed copy,
where a failure is a red mark and not a lost deploy). Tests marked `template` check the cron lines and the comment above them, which a copy
changes for its time zone: only the template runs those. `python scripts/gen_icons.py --check` says whether `purrfessor/icons.py` is what the code
needs.

测试使用假 Canvas、假选课系统和脚本化的模型（`FunctionModel`），通过"时间快进"覆盖：作业状态机、页面不变量、
时区和夏令时边界、中英两种语言、智能体的每一条护栏、自改进闭环、`init` 向导，以及无头 Chrome 冒烟测试。
Dependabot 每周提出依赖升级，每个 PR 都会先跑测试。部署前的闸门运行 `pytest -m "not network and not template"`：需要真的 CDN（jsDelivr）的测试不在其中，
因为 CDN 抖一下就取消过 4 次定时部署；这些测试由 Tests 工作流运行（PR 上跑全部，推送到已部署的仓库时单独跑，失败只是一个红叉，不会丢掉一次部署）。
标了 `template` 的测试检查 cron 行和它们上面的注释，每个仓库都要按自己的时区改这两处：只有模板自己跑这些测试。
`python scripts/gen_icons.py --check` 会告诉你 `purrfessor/icons.py` 是不是代码需要的那一份。

---

## 🚧 Limits / 已知限制

- Canvas tokens expire according to your school's policy. The page then says so: create a new token and run
  `gh secret set CANVAS_TOKEN`.<br>
  Canvas token 会按学校的规定过期。过期后页面会提示：生成新 token，然后运行 `gh secret set CANVAS_TOKEN`。
- GitHub may delay scheduled runs at busy times (by 2 hours on the median here). The cron times are UTC and sit off the round minutes; for
  your time zone, see [when it runs](#how-it-works) and change `.github/workflows/deploy.yml`.<br>
  GitHub 在高峰时段可能推迟定时任务（这里中位数晚 2 小时）。cron 用的是 UTC 时间，而且避开了整点；别的时区请看上面的"什么时候运行"，并修改
  `.github/workflows/deploy.yml`。
- Many instructors hide course totals; the grades card then shows the points rate of graded work instead.<br>
  很多老师不公开总成绩，这时成绩卡片显示已批改作业的得分率。
- Purrfessor isn't affiliated with Instructure, Ellucian, Google or any university.<br>
  本项目与 Instructure、Ellucian、Google 及任何大学无关。

---

## 💐 Credits / 致谢

[Tabler](https://tabler.io) · [Tabler Icons](https://tabler.io/icons) · [FullCalendar](https://fullcalendar.io) ·
[Staticrypt](https://github.com/robinmoisson/staticrypt) · [terser](https://terser.org) · [PydanticAI](https://ai.pydantic.dev) ·
[google-genai](https://github.com/googleapis/python-genai) ·
[gh-workflow-keepalive](https://github.com/liskin/gh-workflow-keepalive) · [shields.io](https://shields.io)

The code is MIT-licensed. The wizard-cat picture (`purrfessor/assets/cat.jpg`) is a widely shared internet meme and
isn't covered by the MIT license; replace it or turn it off with `meme = false` if you prefer.

代码使用 MIT 协议。巫师猫图片（`purrfessor/assets/cat.jpg`）是网络上广泛流传的表情包，不在 MIT 协议范围内；
介意的话可以替换，或者用 `meme = false` 关掉。

Maintainer: [@ShepherdLoveYou](https://github.com/ShepherdLoveYou). Issues and pull requests are welcome.

维护者：[@ShepherdLoveYou](https://github.com/ShepherdLoveYou)。欢迎提 issue 和 PR。

## ⭐ Star history

<a href="https://star-history.com/#ShepherdLoveYou/purrfessor&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=ShepherdLoveYou/purrfessor&type=Date&theme=dark">
    <img src="https://api.star-history.com/svg?repos=ShepherdLoveYou/purrfessor&type=Date" width="600" alt="Star history">
  </picture>
</a>

---

<p align="center">
  <img src="purrfessor/assets/logo.svg" width="48" alt=""><br>
  <i>"Tip: in 2026, you've wasted 38 weeks." — the wizard cat</i><br>
  <i>"小提示：你已经在 2026 浪费了 38 个星期了。" —— 巫师猫</i><br><br>
  <sub>MIT © 2026 ShepherdLoveYou · <a href="#top">Back to top / 回到顶部 ↑</a></sub>
</p>
