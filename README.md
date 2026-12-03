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
  <img src="https://img.shields.io/badge/runs%20on-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white&style=flat-square" alt="Runs on GitHub Actions">
  <img src="https://img.shields.io/badge/hosted%20on-GitHub%20Pages-222222?logo=githubpages&logoColor=white&style=flat-square" alt="Hosted on GitHub Pages">
  <a href="https://ai.pydantic.dev"><img src="https://img.shields.io/badge/agent-PydanticAI-E92063?logo=pydantic&logoColor=white&style=flat-square" alt="PydanticAI"></a>
  <img src="https://img.shields.io/badge/%F0%9F%94%92%20page-encrypted-2E7D32?style=flat-square" alt="Encrypted page">
  <img src="https://img.shields.io/badge/docs-English%20%2B%20%E4%B8%AD%E6%96%87-red?style=flat-square" alt="English + 中文">
  <img src="https://img.shields.io/badge/dependabot-enabled-025E8C?logo=dependabot&logoColor=white&style=flat-square" alt="Dependabot">
</p>

<p align="center">
  <a href="https://github.com/ShepherdLoveYou/purrfessor/generate"><img src="https://img.shields.io/badge/Use%20this%20template-%E4%BD%BF%E7%94%A8%E6%A8%A1%E6%9D%BF-2f6fd6?style=for-the-badge&logo=github&logoColor=white" alt="Use this template / 使用模板"></a>
</p>

**Purrfessor** reads your **Canvas** up to four times a day and publishes one **encrypted** page to your own GitHub
Pages: what to attend, what is due, and what changed since the last update. You never have to open Canvas just to
find out what you forgot. The encrypted file is public, so the page is only as safe as your password.

**喵教授**每天最多 4 次读取你的 **Canvas**，把一页**加密**网页发布到你自己的 GitHub Pages：今天上什么课、什么作业快到期、
和上次比有什么变化。再也不用为了"我是不是漏了什么"去翻 Canvas。加密文件本身是公开的，页面有多安全，取决于你的口令。

> [!IMPORTANT]
> **Will it work for you? A two-minute check. / 适合你吗？两分钟自查。**
> 1. In Canvas open Account → Settings. If **New Access Token** is missing or disabled, or your school says students may not create tokens, this tool is not for you. Do not ask anyone to make one for you.<br>
>    在 Canvas 里打开 Account → Settings。如果没有 **New Access Token**，或者被禁用，或者学校规定学生不能创建 token，这个工具不适合你；也不要请别人替你创建。
> 2. The code only makes read (GET) requests, but a Canvas access token has your full permissions: treat it like a password. Canvas says student tokens expire after 30 days, so expect to renew yours about monthly.<br>
>    代码只发起读取（GET）请求，但 Canvas token 拥有你的全部权限，请当作密码保管。Canvas 规定学生 token 30 天后过期，大约每月要换一次。
> 3. Use a long site password (16 characters or more).<br>
>    请用足够长的网站口令（16 位以上）。
> 4. Built-in school preset: **UC Riverside**. At other schools you enter your classes and term dates yourself, or add a preset.<br>
>    内置的学校预设只有 **UC Riverside（UCR）**；其他学校要自己填课表和学期日期，或者添加预设。
> 5. Instructure's developer documentation says that asking any other user to manually generate a token and enter it into your application is a violation of its [API Policy](https://www.instructure.com/policies/api-policy). Here you create your own token for your own copy: I can't tell whether the policy covers that, so read it and your school's rules.<br>
>    Instructure 的开发者文档写明：要求其他用户手动生成 token 并填进你的应用，违反其 [API 政策](https://www.instructure.com/policies/api-policy)。这里是你自己为自己的那份项目创建 token：我无法判断政策是否涵盖这种情况，请读一读政策和你学校的规定。

No server of your own to run: it runs on **GitHub Actions** and GitHub Pages, and you run the setup command once on your computer. Free to run on a free GitHub account with a public repository; the Gemini key is optional (see *Privacy and cost* below). An early release by one person: expect rough edges. Not affiliated with Instructure, Google or any university.

不用自己的服务器：跑在 **GitHub Actions** 和 GitHub Pages 上，只需要在自己电脑上运行一次配置命令。在免费的 GitHub 账号 + 公开仓库上不用花钱；Gemini 密钥是可选的（见下面的“隐私与费用”）。这是一个人开发的早期版本，难免有粗糙的地方。本项目与 Instructure、Google 及任何大学无关。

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
    <td><img src="docs/screenshot-en.png" width="420" alt="Purrfessor in English, two looks side by side. Left: the default look with the wizard-cat meme. Right: a custom theme with a before/after picture card. The theme switch is at the top of each."></td>
    <td><img src="docs/screenshot-zh.png" width="420" alt="喵教授中文界面，两种外观并排。左：默认外观和巫师猫梗图。右：自定义主题和前后对比卡片。每种外观顶部都有主题开关。"></td>
  </tr>
</table>
<p align="center"><sub>Demo with made-up courses. Left: the default look with the wizard-cat meme (not under the MIT licence). Right: a custom theme with a before/after picture card; its pictures belong to their owners and are not part of the template. / 演示数据，课程均为虚构。左：默认外观和巫师猫梗图（不在 MIT 授权内）。右：自定义主题和前后对比卡片，卡片里的图片归原作者所有，不属于模板。</sub></p>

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
| 🆕 **What's new · 更新日志** | One quiet line under the header: the page's version and the full date of that version ("v0.5.0 · Dec 1, 2026"), and on a wide screen what it brought. When this device has not seen the newest version, a panel says what it added and "Got it" folds it away (remembered on this device). The history, version by version with its date, is one tap away. See [the release log](#whatsnew).<br>页头下面一行小字：页面的版本号和这一版的完整日期（"v0.5.0 · 2026年12月1日"），屏幕宽的时候还写这一版带来了什么。这台设备没看过最新版本时，会展开一个面板说这一版加了什么，点"知道了"就收起来（记在这台设备上）；按版本分组、写明日期的历史点一下就能展开。见[更新日志](#whatsnew)。 |
| 📱 **Made for a phone · 为手机设计** | Phone first: a one-line title, nothing scrolls sideways, tick boxes with a 44 px tap area, dark mode that follows the system (also while the page is open), text contrast of at least 4.5:1, and names for screen readers.<br>手机优先：标题一行、不会左右滚动、打勾框的点击区域约 44 像素、深色模式跟随系统（页面开着时也会切换）、文字对比度不低于 4.5:1，读屏软件也有名字可读。 |
| 🎨 **Themes · 主题** | A switch at the top of the page (two themes) or a row of swatches above the footer (three or more) switches the theme: the page's own look, Honey, Mint or Slate, each with a light and a dark version. The choice stays on this device. You can add themes of your own, name the original look, and let a before / after picture card take the wizard cat's place in the themes you choose. See [themes and the picture card](#themes).<br>页面最上面的开关（两个主题）或页脚上面的一排色块（三个以上），点一下就换主题：页面原来的样子、蜂蜜黄、薄荷绿、石板灰，浅色和深色各一套；选择只记在这台设备上。还可以加自己的主题、给原来的外观起个名字，并且在你选定的主题里让前后对比图卡片取代巫师猫。见[主题和对比图卡片](#themes)。 |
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
   These commands are for macOS and Linux; Windows is untested.<br>
   这些命令适用于 macOS 和 Linux；Windows 没有测试过。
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
| `CANVAS_TOKEN` | required / 必需 | Reads your Canvas (GET requests only; the token itself has your full permissions) | 读取你的 Canvas（代码只发 GET 请求；token 本身拥有你的全部权限） |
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
whatsnew = true     # the release log under the header (version, date, history) / 页面顶部的"更新日志"（版本号、日期、历史）
# picture_card = true   # the before / after card that takes the wizard cat's place (shown once [picture_card] is filled in) / 取代巫师猫的前后对比卡片（填了 [picture_card] 才显示）
```

---

<a id="themes"></a>

## 🎨 Themes and the picture card / 主题和对比图卡片

**A theme** is an id, a name in both languages and, for the light and the dark mode, four colours: `page`, `card`, `text` and `accent`.
Four themes come with the page: the look it always had (`default`), `honey` (warm yellow), `mint` and `slate`. The picker (see below: a switch at the top
of the page for two themes, a row of swatches above the footer for more) switches them with one tap; the choice is kept **on this device only** (like a tick), and `[theme] default` says which one
a device shows until its owner picks. Everything else a theme needs (the grey of secondary text, borders, the accent as a fill and as
text, the text on it, how much the small coloured labels are darkened) is worked out from those four. The status colours, the course colours, the
urgency colours, the lock screen and the favicon are never themed (the course called "blue" stays blue in every theme), and neither are the wizard cat's
picture, caption and dimming.<br>
**主题** = 一个 id、中英文名字，以及浅色、深色模式各四种颜色：`page`（页面底色）、`card`（卡片）、`text`（文字）、`accent`（强调色）。页面自带四套：
一直以来的样子（`default`）、`honey`（暖黄）、`mint`、`slate`。点一下选择器就换（见下面的“选择器”：两个主题时是页面最上方的开关，更多时是页脚上面的一排色块）；选择**只记在这台设备上**（和打勾一样），
`[theme] default` 决定还没选过的设备显示哪一套。其余需要的颜色（次要文字的灰、边框、强调色的填充和文字、填充上的字、小标签要压暗多少）都由这四个颜色算出来。
状态色、课程颜色、紧急程度的颜色、锁屏页和网站图标永远不换（叫"blue"的那门课在每个主题里都是蓝的），巫师猫的图片、文字和压暗也不换。

**The picker.** `[theme] picker_style` says what it looks like. `"auto"` (the default) draws a **switch** in a slim bar at the very top of the page when exactly two themes
are offered (the name of the first on its left, the name of the second on its right), and the **row of swatches** above the footer when three or more are offered. A tap on a name or on either half of the
switch chooses that side, and the arrow keys work too. `"switch"` asks for the switch (with any number of themes but two the page keeps the swatches and shows an alert), `"swatches"` keeps the row even for
two themes. The bar has its height from the first paint, so nothing moves when the switch appears, and without JavaScript it takes no room. Changing the theme eases from one look to the other: the colours fade over about a third of a second (at once when the device asks for reduced motion). Where the browser supports it the whole page cross-fades, except on a page with a picture card (its height differs from the cat's): there only the colours ease and the meme changes at once. `[theme] picker = false` still removes any picker.<br>
**选择器。** `[theme] picker_style` 决定它的样子。`"auto"`（默认）：恰好提供两个主题时，页面最上方的一条窄栏里是一个**开关**（左边写第一个主题的名字，右边写第二个的），提供三个或更多时，是页脚上面的那一排**色块**。
点名字，或者点开关的任意一半，就选中那一边；方向键也能用。`"switch"` 表示想要开关（主题不是两个时，页面仍显示色块，并写一条提示），`"swatches"` 表示两个主题时也保留那一排色块。
这条窄栏从第一帧起就占着高度，所以开关出现时页面不会动；没有 JavaScript 时它不占任何地方。换主题时页面会从一个主题慢慢过渡到另一个：颜色用大约三分之一秒渐变（设备开了“减少动态效果”时则立刻切换）。浏览器支持时整页淡入淡出；有对比图卡片的页面（卡片和猫猫的高度不同）只渐变颜色，表情包立刻替换。`[theme] picker = false` 仍然会去掉任何选择器。

**The contrast promise.** The build checks every pair a theme decides: text 4.5:1, the pieces of the interface 3:1 (the check mark of a ticked box included), on the page and on the card, in both
modes. It never changes your page, card or text colours. It silently darkens an accent (lightens it in the dark mode) until it works, and mixes the small
labels a little darker when a tinted card needs it. A theme whose text is hard to read on its card, whose light mode is dark (or the reverse), or whose card
leaves no room for readable labels (a mid-grey) is **left out**, and the page shows an alert that says which block of the config it is, why and what to change, never a value you wrote.
A broken theme setting never fails a build or a deploy: the page falls back to the default look.<br>
**对比度的承诺。** 生成页面时会检查主题决定的每一对颜色：文字 4.5:1，界面元素 3:1（打勾框里的对勾也算），在页面底色和卡片上、浅色和深色两种模式下都查。它不会改你写的页面色、卡片色和文字色；
强调色不够用时会悄悄调深（深色模式调浅），带色调的卡片需要时会把小标签压得更暗一点。文字在卡片上看不清、浅色模式其实是深色（或反过来）、或者卡片颜色让小标签没法看清
（中灰色）的主题**不会启用**，页面上会写一条提示，说明是配置里的哪一块、原因和该改什么，但不会写出你填的任何内容。主题设置写错了也不会让生成或部署失败：页面退回默认外观。

**Your own theme** goes in `purrfessor.toml` (the `PURRFESSOR_CONFIG` secret), so nothing inside the package is edited and updates never conflict. At most 8:

```toml
[theme]
default = "mine"                          # the theme a device shows until its owner picks one
default_name = { zh = "喵教授", en = "Purrfessor" }   # what the page's own look is called in the picker (a plain string works too); NOT which theme a new visitor sees
picker = true                             # false: no picker, everyone sees the theme named in `default`, stored choices are ignored
picker_style = "auto"                     # optional: "auto" = a switch for exactly two themes, swatches for three or more; "switch" or "swatches" forces one
offer = ["default", "mine"]               # optional: what the picker lists, in this order (default is always first). Only these cost anything in the page

[[theme.custom]]
id = "mine"                               # 1-24 lowercase letters, digits, dashes; not "default" or a built-in id
name = { zh = "暖黄", en = "Warm" }          # or one plain string; the English page never shows Chinese: it shows the id
extends = "honey"                         # optional: a built-in theme or a block above; set only what differs
accent = "#17703f"                        # shorthand for light and dark accent
logo = "logo.png"                         # optional: a file next to the config, or a data: text; shown instead of the cat's logo
[theme.custom.light]
page = "#fdf0d5"
card = "#fffbe8"
text = "#33260a"
```

`default_name` only renames the page's own look in the picker (the built-in theme, id `default`): it has nothing to do with which theme a new visitor sees (that is the key `default` of `[theme]`). A mode you do not write keeps the page's own colours;
a mode with some of the four gets the page's own for the rest. A theme with no colours at all is allowed: it looks like the built-in theme and is the plain way to switch only the picture card.
Keep theme names short: on a phone the two names of the switch, or the whole swatch row, have to fit in one line. `[features] meme = false` still removes the wizard cat, and `[theme] picker = false` removes the picker (everyone then sees the theme named in `[theme] default`).
A page that offers fewer themes is lighter: a built-in theme that is not in `offer` adds nothing to the page.<br>
**自己的主题** 写在 `purrfessor.toml`（`PURRFESSOR_CONFIG` secret）里，所以不用改包里的任何文件，更新也不会冲突，最多 8 个（写法见上）。`default_name` 只是给页面原本的外观（内置主题，id 是 `default`）在选择器里换个名字，
和新来的访客先看到哪个主题无关（那由 `[theme]` 里的 `default` 决定）。没写的模式沿用页面自己的颜色；写了其中几个颜色的模式，缺的几个用页面自己的。一个完全没写颜色的主题也可以：
它看起来和内置主题一样，是只切换对比图卡片的最简单办法。主题名字请写短一点：手机上开关两边的两个名字，或者那一整排色块，要排得进一行。`[features] meme = false` 仍然可以去掉巫师猫，`[theme] picker = false` 去掉选择器
（这时所有人都看到 `[theme] default` 写的那个主题）。提供的主题少，页面就更轻：不在 `offer` 里的内置主题不会给页面增加任何内容。

**Updating a copy that is already deployed.** A copy whose config has no `[theme]` gets the swatches (all four themes, about 9.9 KB more per page) the moment it takes this version; its default look stays byte for byte as it was.
To keep the page exactly as it was, add `picker = false` (or `offer = ["default"]`) to the config. To set up your own themes, **upload the new config first** (`purrfessor config-upload`; an older package ignores settings it does not know) and
push the update after: a push starts the deploy, which builds with the secret that is there at that moment, so the other order shows the four built-in swatches until the next deploy.
A copy that already offers exactly two themes gets the switch at the top of the page instead of the swatch row when it takes this version; add `picker_style = "swatches"` to keep the row.<br>
**更新已经部署的副本。** 配置里没有 `[theme]` 的副本，一拿到这个版本，页面上就会多出色块（四个主题，每页大约多 9.9 KB）；默认外观一个字节都没变。想让页面和以前完全一样，在配置里加 `picker = false`（或 `offer = ["default"]`）。
想用自己的主题，请**先上传新配置**（`purrfessor config-upload`；旧版本的包会忽略它不认识的设置），再推送更新：推送会立刻触发部署，部署用的是那一刻的 secret，顺序反了，页面会先显示四个内置主题的色块，直到下一次部署。已经只提供两个主题的副本，拿到这个版本后，页面上不再是那一排色块，而是最上方的开关；想保留色块，加一行 `picker_style = "swatches"`。

**The picture card.** Put a before and an after picture, an arrow and a few lines in `[picture_card]` and the card appears **in the wizard cat's place**, below the two "next" cards and above the brief:
one full row on every screen width, centred, never wider than the cat's picture. **The page shows one of the two, never both.** With `themes = ["mine"]` the card is shown in those themes
and the cat in every other theme, the built-in one included; the swap happens on the page, with no reload and no flash, because the theme is set before the page is first painted. **Without `themes`** (or
naming every theme the page offers) the card takes the cat's place in every theme and the cat is not on the page at all. A `themes` that names nothing this page offers leaves the card out, with
an alert, and the cat stays. One name written as text works (`themes = "mine"`); a list must hold only text (`["mine", 5]` leaves the whole card out, with the same alert). Everything else is optional (one picture works; no usable picture means no card, with a page alert), every text is a string or `{ zh = "…", en = "…" }`. `[features] meme = false`
removes the cat and `[features] picture_card = false` removes the card, each on its own (so with `meme = false` a limited card shows in its themes and nothing shows in the others). Without JavaScript the built-in
theme and its cat are shown. The keys are in the example config (`purrfessor/templates/purrfessor.example.toml`):
`title`, `themes`, `[before]` and `[after]` (`image`, `caption`, `badge` = a small round label drawn in a corner, `corner`, `size` = at most 1x, 1.5x or 2x the picture's own
pixels), `[arrow]` (`title`, `note`) and `[footer]` (`image` = a path, a data: text, or `"before"` / `"after"` for a small copy at no cost in the secret, and `text`).
Pictures sit in rounded frames and are never drawn above twice their own pixels or 360 px tall, so a small picture stays small instead of blurring (`size = "large"` suits a picture about 100 px wide); a picture too small for its
round label (a frame under 56 px on either side, the footer's copy under 40 px: a flat strip is too short) is shown without it; a wide picture stacks the card, and so does a very narrow screen (the arrow then points down).<br>
**图片卡片。** 在 `[picture_card]` 里写上前后两张图、一支箭头和几行字，卡片就出现在**巫师猫的位置上**，在两张“下一个”卡片下面、简报上面：
任何屏幕宽度下都是整整一行，居中，不会比猫猫的图更宽。**页面一次只显示一个，绝不同时显示两个。** 写 `themes = ["mine"]`，卡片只在这些主题里显示，其他主题（包括内置主题）里显示猫猫；
切换就在页面上完成，不用刷新、不闪，因为主题在页面第一次绘制之前就设好了。**不写 `themes`**（或者写满页面提供的所有主题），卡片在每个主题里都取代猫猫，页面里就没有猫猫了。
`themes` 里一个页面提供的主题都没有，卡片不显示并给一条提示，猫猫照旧。只写一个名字（`themes = "mine"`）也行；列表里只能放文字，`["mine", 5]` 这样混进别的东西，整张卡片都不显示，同样给一条提示。其余每一项都可以不写（只有一张图也行；没有能用的图就不显示卡片，并在页面上给一条提示），
每段文字可以是字符串或 `{ zh = "…", en = "…" }`。`[features] meme = false` 去掉猫猫，`[features] picture_card = false` 去掉卡片，互不依赖（所以 `meme = false` 时，限定了主题的卡片只在它的主题里显示，其他主题里什么都没有）。
没有 JavaScript 时显示内置主题和它的猫猫。所有设置写在示例配置里（`purrfessor/templates/purrfessor.example.toml`）：
`title`、`themes`、`[before]` 和 `[after]`（`image`、`caption`、`badge` = 画在图片角上的小圆标签、`corner`、`size` = 最多按原图像素的 1、1.5 或 2 倍显示）、`[arrow]`（`title`、`note`）、
`[footer]`（`image` = 路径、data: 文字，或写 `"before"` / `"after"` 用一张小的复制，不占 secret 的空间；`text`）。图片放在圆角框里，最多按原图像素的两倍、不高于 360 像素显示，
小图保持小而不是糊掉（宽约 100 像素的图适合 `size = "large"`）；图太小放不下圆标签时（框的任何一边不到 56 像素，底部小图不到 40 像素；扁长的图太矮）就不画标签；横图会让卡片改成竖排，屏幕很窄时也一样（箭头朝下）。

**Two ways to give a picture** (never a web address: nothing is fetched). A **file** next to your config (`image = "pictures/before.png"`; it must stay inside that folder) is
read when the page is built, so it has to be committed and pushed like any file (the build runs from a checkout of the repo), and it is in the repo: **public if the repo is public**. A **`data:` text** inside the config goes with the `PURRFESSOR_CONFIG` secret, so the picture appears
only in the encrypted page and not in the repo. The page itself never resizes a picture (it has no image library): use small pictures. A GitHub secret holds **48 KB in all** (GitHub does not say
whether that is 1,000 or 1,024 bytes a KB: plan with 48,000). Base64 makes bytes a third longer, so a 9 KB picture is about 12,300 characters; a normal config is 3 to 6 KB and the texts of a theme and
a card another 2 KB, which leaves **roughly 30,000 bytes of pictures in all: three of about 9 to 10 KB**. A 100 x 150 JPEG is typically 5 to 9 KB. Every one of the 31 published pages (the page and its 30
snapshots) carries the pictures, and Staticrypt makes a page about 2.1 times bigger, so each 100 KB of picture text costs about 6.5 MB per deploy: the build warns above 120,000 characters.<br>
**给图片的两种方式**（不能写网址，不会下载任何东西）。**文件**：放在配置旁边（`image = "pictures/before.png"`，必须在那个文件夹里面），生成页面时读取，所以要像别的文件一样提交并推送（生成页面是从仓库的检出里读的）；它在仓库里，**仓库公开它就公开**。
**`data:` 文字**：写在配置里，随 `PURRFESSOR_CONFIG` secret 走，图片只出现在加密后的页面里，仓库里看不到。页面本身不会缩放图片（没有图像库），所以请用小图。GitHub secret 一共只有 **48 KB**
（GitHub 没说一 KB 是 1,000 还是 1,024 字节，按 48,000 算）。base64 会让体积大三分之一，9 KB 的图约 12,300 个字符；一份普通配置 3 到 6 KB，主题和卡片的文字再占约 2 KB，
所以**图片一共大约 30,000 字节：三张 9 到 10 KB 的**。一张 100 x 150 的 JPEG 通常 5 到 9 KB。发布的 31 个页面（首页加 30 份快照）每一个都带着图片，Staticrypt 又会让页面大约变成 2.1 倍，
所以每 100 KB 图片文字每次部署约占 6.5 MB：超过 120,000 个字符时生成会给一条提示。

**Two commands.** `purrfessor image FILE` checks a picture (type from its bytes, size from its header), says what it costs and how much of the 48,000 bytes is left, and prints the text to paste, with
lines of 76 characters (`--out FILE` writes it to a UTF-8 file, `--wrap N` changes the width). It cannot make a picture smaller: on macOS use
`sips -s format jpeg -s formatOptions 70 -Z 300 in.png --out out.jpg`; on Windows 11 open it in Photos or Paint, Resize, save as JPEG. `purrfessor config-upload` now checks the file before it uploads:
valid TOML (with the line of a mistake), a size that fits a secret, and the alerts of your themes and card.<br>
**两个命令。** `purrfessor image 图片文件` 检查图片（类型看字节，尺寸看文件头），告诉你它要占多少、48,000 字节还剩多少，并打印可以贴进配置的文字，每行 76 个字符
（`--out 文件` 写进 UTF-8 文件，`--wrap N` 改行宽）。它不能把图片缩小：macOS 用 `sips -s format jpeg -s formatOptions 70 -Z 300 in.png --out out.jpg`；Windows 11 用照片或画图，
调整大小，另存为 JPEG。`purrfessor config-upload` 现在上传之前会先检查文件：是不是合法的 TOML（指出出错的行）、放不放得进 secret、主题和卡片有没有提示。

**Only use pictures you have the right to use:** this repository and your page may be public, and a picture you add is yours to license; the code's MIT licence does not cover it.<br>
**只使用你有权使用的图片：** 仓库和页面都可能是公开的，你加的图片由你自己负责授权，代码的 MIT 协议不包括它。

---

<a id="whatsnew"></a>

## 🆕 The release log / 更新日志

The line under the header is the page's **version** and the **full date** of that version: *What's new · v0.5.0 · Dec 1, 2026*, and on a
wide screen a short count of what it brought ("1 new · 5 fixes · 5 changes"). Tap it for the history: every version, newest first and open,
the older ones folded, each with its date once in its heading and, under it, every change in a sentence or two (what is new first, then fixes,
then changes; "behind the scenes" last). Only the newest 12 versions are listed, with the total. It is about the **page itself**, not your
Canvas data (that is "Since last update").<br>
页头下面这一行是页面的**版本号**和这一版的**完整日期**："更新日志 · v0.5.0 · 2026年12月1日"，屏幕宽的时候后面还有这一版带来了什么的计数
（"新增 1 · 修正 5 · 调整 5"）。点开是历史：每个版本一段，最新的展开、旧的收起，日期只在版本标题里写一次，下面是这一版的每个改动，一两句话
（新功能在前，然后是修正、调整，"幕后"的在最后）。只列最新的 12 个版本，并写明一共有几个。它说的是**页面本身**的变化，不是你的
Canvas 数据（那是"和上次比"）。

**What a device is told / 设备会被告知什么.** When this device has not seen the newest version, and that version went live within the last 14 days
(counted from the day the page was built), a *NEW* panel shows above the line with its version and date, what it added (new first, at most three,
"+N more") and, if the device missed several versions, how many earlier ones it has not seen (every version between the one it stored and the one
told about, whatever its age or its entries; with nothing valid stored, the versions inside the 14 days). **Got it** folds it away. "Got it" stores the
page's version in this browser (`purrfessor-whatsnew-seen`, compared by number, so 0.10.0 is newer than 0.9.0, and never a smaller one than the one
already stored). A stored value that is not a version (junk, empty, the id of the first format of this file) counts as nothing seen; with the
browser's storage blocked the 14-day window decides. A version of only "behind the scenes" entries never makes the page say *new*. A snapshot page keeps
the log of its own day and reads and stores nothing. Turn it off with `whatsnew = false`.<br>
这台设备没看过最新版本、而且这个版本是在页面生成日之前 14 天内上线的，就会在这一行上面展开一个标着"新"的面板：版本号和日期、这一版加了什么
（新功能在前，最多三条，"还有 N 项"）；如果设备错过了好几个版本，还会说更早的有几个没看过（存的版本和被告知的版本之间的每一个版本，不管多久以前、有什么条目；
没有存过有效的版本号时，数 14 天内的版本）。点**知道了**收起来，浏览器里会记下页面的版本号
（`purrfessor-whatsnew-seen`，按数字比较，所以 0.10.0 比 0.9.0 新，而且不会存比已存的更小的）。存的值不是版本号（乱码、空、或这个文件旧格式里的
id）就当没看过；浏览器不让存数据时，由 14 天的窗口决定。只有"幕后"条目的版本不会让页面写"新"。历史快照保留它那一天的日志，不读也不存任何东西。
想关掉就设 `whatsnew = false`。

**For template users / 用模板的人.** The log is [`purrfessor/changelog.toml`](purrfessor/changelog.toml), inside the package, so
`git pull --no-rebase upstream main` brings the versions together with the code they describe. Do not add your own releases in a copy
that keeps pulling (both sides write at the top of the file, which conflicts), and keep private names out of it: the template is public.<br>
日志写在 [`purrfessor/changelog.toml`](purrfessor/changelog.toml)，放在包里，所以 `git pull --no-rebase upstream main` 会把版本连同它们描述的代码一起拿到。
会一直拉取更新的副本里不要自己加版本（两边都写在文件最上面，会冲突），也不要写私人名字：模板是公开的。

**For whoever changes the template / 改模板的人.** The file is a list of releases, newest first. A release is a day on which something someone could
see went live on the page: a version, its date and its entries. The entries carry no date: they take the date of their release.<br>
文件是一串版本，最新的在最上面。一个版本 = 某一天上线了别人看得到的改动：版本号、日期和这一天的条目；条目自己没有日期，用版本的日期。

```toml
[[release]]
version = "0.6.0"         # MAJOR.MINOR.PATCH, in quotes; versions go down the file / 带引号的 主.次.修，越往下越小
date = "2026-12-15"       # the day it went live on the page, in quotes; never goes up down the file / 上线那一天，带引号，往下不会变大

[[release.entry]]
tag = "fix"               # new | fix | tweak | infra (optional; "infra" never makes the page say "new") / 可选
zh = { title = "……", body = "……" }
en = { title = "…", body = "…" }
```

- **Which release does a change go into? / 改动写进哪个版本？** If the newest release has not gone live yet, add the entry to it, in the same commit as the
  change. If the newest release is already live, start a new one on top and bump the version in **three places**: the release in `changelog.toml`,
  `version` in `pyproject.toml` and `__version__` in `purrfessor/__init__.py` (`tests/test_changelog.py` fails when they differ). A new feature
  takes the next minor number (0.5.0 → 0.6.0), a day of fixes only the next patch number (0.5.0 → 0.5.1). A release of the template needs no git tag.<br>
  最新的版本还没上线，就把条目加进它，和改动放在同一个提交里。最新的版本已经上线，就在最上面开一个新版本，并改**三个地方**的版本号：`changelog.toml` 里的版本、
  `pyproject.toml` 的 `version`、`purrfessor/__init__.py` 的 `__version__`（三处不一样，测试会失败）。新功能用下一个次版本号（0.5.0 → 0.6.0），
  只有修正的一天用下一个修订号（0.5.0 → 0.5.1）。模板发版不需要打 git tag。
- **The date / 日期.** It is the day the version goes live on the page (the deploy), not the day it was written. The newest release is the page's version, and a
  device is told about it for 14 days counted from this date: when shipping slips, change that one date (nothing else; no test has it written in) before you
  push. A date later than tomorrow stops the deploy gate (a typo). A shipped release is history: leave its date and its entries alone (a statement that turns out to be false is corrected against the code and the git log, not added to).<br>
  日期是这个版本在页面上线（部署）的那一天，不是写的那一天。最新的版本就是页面的版本，设备在这个日期之后的 14 天内会被告知；上线拖后了，推送之前改这一个日期
  （只改它，没有测试把日期写死）。日期比明天还晚会让部署前的测试失败（多半是写错了）。已经上线的版本是历史：别动它的日期和条目（写错了的说法对着代码和 git 记录改正，不要在后面补一条）。
- **What to write / 写什么.** One entry for each change someone would notice, in plain words, zh and en both: a title of up to 24 (zh) / 56 (en) characters and a
  body up to 140 / 260, no private names. Write what changed on the page and its data, never the log itself (nothing about the strip, its version
  numbers or its format). `tests/test_changelog.py` checks the format, the order of versions and dates, both languages, the three version numbers, that a name in quotes
  (a card, a badge) is text the page really has, and that English text has no Chinese (in any form: Chinese punctuation, the ideographic space and full-width letters too). A build that cannot read the file only loses the strip.<br>
  每个别人会注意到的改动写一条，用平白的话，中英文都要：标题最多 24（中文）/ 56（英文）个字符，正文最多 140 / 260，不写私人名字。只写页面和数据的变化，
  不写日志自己（不写这一行、版本号和格式）。`tests/test_changelog.py` 检查格式、版本和日期的顺序、两种语言、三处版本号一致、引号里的名字（卡片、标记）确实是页面上有的字，以及英文里没有汉字（中文标点、全角空格和全角字母也不行）。
  文件读不出来时，页面只是没有这一条，其他照常。

---

## 🔒 Privacy and cost / 隐私与费用

- **Free on a free GitHub account with a public repository.** Public repositories get unlimited GitHub Actions minutes; up to four runs a day take about 3 minutes each.
  The Gemini key is optional (Google's free tier, with Google's data terms: see below).<br>
  **免费 GitHub 账号 + 公开仓库，不用花钱。** 公开仓库的 GitHub Actions 分钟数不限；每天最多 4 次，每次约 3 分钟。
  Gemini 密钥是可选的（Google 的免费额度，受 Google 数据条款约束：见下面）。
- **Encrypted.** The page is encrypted with [Staticrypt](https://github.com/robinmoisson/staticrypt) (AES-256) and
  decrypted in your browser. The URL is public, but the content is unreadable without the password. Before each
  deploy, the workflow checks that the page decrypts back to exactly what was built. The encrypted file is public and can be guessed at offline, so the password is the whole defence: use a long one (16+ characters). The lock screen shows the display name you set: a nickname is enough.<br>
  **加密。** 页面用 [Staticrypt](https://github.com/robinmoisson/staticrypt)（AES-256）加密，在浏览器里解密。
  网址是公开的，但没有口令什么也看不到。每次发布前，工作流都会验证页面能用口令解密回原样。加密文件本身是公开的，可以离线猜口令，所以口令就是全部防线：请用足够长的口令（16 位以上）。锁屏页会显示你设置的显示名称，用昵称就行。
- **No CDN and no analytics.** The deployed page loads its styles, calendar and icons from its own site (see
  [front-end files](#front-end)) and has no analytics, so no CDN learns your address or when you look. GitHub, which serves the page, still sees the requests.<br>
  **没有 CDN，没有统计代码。** 部署后的页面从自己的网站加载样式、日历和图标（见[前端文件](#front-end)），也没有统计代码，所以没有任何 CDN 知道你的地址和打开时间。提供页面的 GitHub 仍然看得到请求。
- **Your token, password and config are not in the repo.** They live in GitHub Secrets; your data is only in the encrypted page. The workflow logs of a public repository show counts and the school name, never titles or text. Snapshots live inside the encrypted page itself: no database, no commits.<br>
  **token、口令和配置不在仓库里。** 它们存在 GitHub Secrets 里；你的数据只在加密页面里。公开仓库的运行日志会显示数量和学校名称，不记标题和内容。
  快照就存在加密页面本身里：没有数据库，也不产生提交。
  Pictures you write into the config as `data:` text travel only inside the encrypted page; a picture file in the repo is as public as the repo.<br>
  写进配置的 `data:` 图片只出现在加密后的页面里；放在仓库里的图片文件和仓库一样公开。

> [!IMPORTANT]
> With a Gemini key, your task titles, announcements, grades and schedule are sent to Google's Gemini API, together with your
> display name and school, assignment descriptions and what changed since the last update. For unpaid services Google may use what you
> send to improve its products and human reviewers may read it; Google asks you not to submit sensitive, confidential or personal
> information to them, and users must be 18 or older. Leave the key out and everything else still works, with rule-based deadline reading instead.<br>
> 配置了 Gemini key 后，你的作业标题、公告、成绩和课表会发送到 Google 的 Gemini API，同时发送的还有你的显示名称、学校名称、作业说明
> 和“和上次比”的变化。对免费服务，Google 可能用你发送的内容改进产品，也可能有人工审核员阅读；Google 要求不要向免费服务提交敏感、保密或个人信息，
> 用户必须年满 18 岁。不配置 key 时其他功能照常，截止日期改用规则识别。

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
  gemini[("✨ Gemini<br>optional · 可选")] -.-> build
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
keepalive action are pinned to exact versions. A run that hangs (an `npx` waiting on npm) is cancelled after 30 minutes
(`timeout-minutes`), so it cannot hold the `pages` group for GitHub's default 6 hours.<br>
取回上一份页面、以及三个用到 Staticrypt 的步骤（解密上一份、加密新的一份、检查它能打开）都最多试 3 次；GitHub 拒绝部署（"Deployment failed, try again later"）时再试一次；取回失败会让这次运行失败，所以不会发布一个没有历史归档的网站。
上一份页面解不开（改过网站口令）时日志里会明说，这次运行不做对比、照常继续。Staticrypt 和 keepalive 动作都钉在确切的版本上。卡住的运行（`npx` 等 npm 没有回应）30 分钟后会被取消（`timeout-minutes`），
不会占着 `pages` 组直到 GitHub 默认的 6 小时。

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

Built with [PydanticAI](https://ai.pydantic.dev) on Google's Gemini API (optional), following the usual practice for agents
that act on your data.

用 [PydanticAI](https://ai.pydantic.dev) 搭建，模型用 Google 的 Gemini API（可选），遵循处理个人数据时的业界通行做法。

- **Code computes the facts.** States, countdowns, overdue work and changes all come from code; the agent only
  ranks and explains.<br>
  **事实由代码计算。** 作业状态、倒计时、是否逾期、有什么变化都由代码算出；智能体只负责排序和解释。
- **Read-only tools.** 7 tools list tasks, the schedule, changes, task details, grades, announcements and feedback.
  None of them writes anything.<br>
  **只读工具。** 共 7 个工具：作业、课表、变化、作业详情、成绩、公告和执行反馈；没有任何能写入的工具。
- **Typed, validated output.** An unknown task id triggers a retry; text lengths are capped.<br>
  **输出有类型、有校验。** 引用不存在的作业 id 会被要求重试；文字长度有上限。
- **Hard limits.** At most 7 requests and 14 tool calls, with a second model to fall back on.<br>
  **硬性上限。** 最多 7 次请求、14 次工具调用；主模型不可用时换另一个模型。
- **Fail-safe.** If anything goes wrong, the brief is hidden and the rest of the page is unaffected.<br>
  **失败不影响页面。** 出任何问题都只是不显示简报，页面其他部分不受影响。
- **Announcements are trusted.** They are official information from instructors and override Canvas when newer.<br>
  **公告是可信信息。** 公告是老师发布的正式信息，比 Canvas 更新时以公告为准。
- **Checks its own suggestions.** On the next run, code checks each suggestion (*done*, *missed*, *not due yet*, *can't check*).
  The agent reads that record and keeps at most 5 one-line lessons; its memory travels in the encrypted
  snapshot.<br>
  **核对自己的建议。** 下次运行时，代码逐条核对上次的建议（已交、错过、还没到期、看不到）。智能体读取这些结果，
  最多保留 5 条一句话的经验；它的记忆存在加密快照里，一代代传下去。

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
follow-up check of its suggestions, the `init` wizard and a headless-Chrome smoke test. Dependabot proposes upgrades weekly, and
tests run on every PR. The deploy gate runs `pytest -m "not network and not template"`: tests that need the real CDN (jsDelivr) are left out of it, because a
hiccup there once cancelled four scheduled deploys; the Tests workflow runs them (all of them on a PR, and alone on a push to a deployed copy,
where a failure is a red mark and not a lost deploy). Tests marked `template` check the cron lines and the comment above them, which a copy
changes for its time zone: only the template runs those. `python scripts/gen_icons.py --check` says whether `purrfessor/icons.py` is what the code
needs.

测试使用假 Canvas、假选课系统和脚本化的模型（`FunctionModel`），通过"时间快进"覆盖：作业状态机、页面不变量、
时区和夏令时边界、中英两种语言、智能体的每一条护栏、对建议的核对闭环、`init` 向导，以及无头 Chrome 冒烟测试。
Dependabot 每周提出依赖升级，每个 PR 都会先跑测试。部署前的闸门运行 `pytest -m "not network and not template"`：需要真的 CDN（jsDelivr）的测试不在其中，
因为 CDN 抖一下就取消过 4 次定时部署；这些测试由 Tests 工作流运行（PR 上跑全部，推送到已部署的仓库时单独跑，失败只是一个红叉，不会丢掉一次部署）。
标了 `template` 的测试检查 cron 行和它们上面的注释，每个仓库都要按自己的时区改这两处：只有模板自己跑这些测试。
`python scripts/gen_icons.py --check` 会告诉你 `purrfessor/icons.py` 是不是代码需要的那一份。

---

## 🚧 Limits / 已知限制

- Canvas says student tokens expire after 30 days, so expect to renew yours about monthly. The page then says so: create a new token and run
  `gh secret set CANVAS_TOKEN`.<br>
  Canvas 规定学生 token 30 天后过期，大约每月要换一次。过期后页面会提示：生成新 token，然后运行 `gh secret set CANVAS_TOKEN`。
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
Pictures you add yourself (a theme's logo, the picture card) are yours to license, not covered by the MIT licence.<br>
你自己加的图片（主题的标志、图片卡片）由你自己负责授权，不在 MIT 协议范围内。

Maintainer: [@ShepherdLoveYou](https://github.com/ShepherdLoveYou). Issues and pull requests are welcome.

维护者：[@ShepherdLoveYou](https://github.com/ShepherdLoveYou)。欢迎提 issue 和 PR。

---

<p align="center">
  <img src="purrfessor/assets/logo.svg" width="48" alt=""><br>
  <i>"Tip: in 2026, you've wasted 38 weeks." — the wizard cat</i><br>
  <i>"小提示：你已经在 2026 浪费了 38 个星期了。" —— 巫师猫</i><br><br>
  <sub>MIT © 2026 ShepherdLoveYou · <a href="#top">Back to top / 回到顶部 ↑</a></sub>
</p>
