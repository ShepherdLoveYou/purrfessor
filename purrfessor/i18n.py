"""All user-facing text, in English and Chinese. 页面上所有文字（中文 / 英文）。

Add a language by adding a dict with the same keys. 加一种语言 = 加一份同样键名的字典。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "html_lang": "en", "fc_locale": "en", "page_title": "{name}'s Today",
        "title": "{name}'s Today", "week": "Week {n} / {total}",
        "nav_today": "Today", "nav_todo": "To-do", "nav_grades": "Grades", "nav_timetable": "Timetable",
        "nav_news": "News", "nav_home": "Home",
        "stat_classes": "classes today", "stat_due_today": "due today", "stat_due_3d": "due in 3 days",
        "stat_overdue": "overdue",
        "next_class": "Next class", "next_due": "Next deadline", "loading": "Loading…",
        "today_classes": "Today's classes", "classes_count": "{weekday} · {n}", "no_classes_today": "No classes today 🎉",
        "tomorrow": "Tomorrow: {items}", "no_classes": "no classes",
        "instructor": "Instructor", "ta": "TA", "maybe_cancelled": "Announcement says it may be cancelled",
        "zoom": "Zoom", "link": "Link",
        "todo_title": "Due in the next two weeks", "todo_aside": "Tick off anything you have finished (saved on this device)",
        "overdue_group": "Overdue · {n}", "nothing_due": "Nothing due in two weeks 🎉",
        "later_n": "{n} more later", "done_n": "Recently submitted · {n}", "submitted": "Submitted",
        "undated_n": "No due date yet · {n}", "no_due": "No due date", "undated_more": "+{n} more not shown",
        "undated_help": "Published work worth {pts}+ points that Canvas lists without a due date. A date in the description "
                        "is read automatically and may not be a deadline: open the item to check.",
        "undated_hint": "The description mentions {when}: “{quote}” — please check",
        "mark_done": "Mark as done", "has_feedback": "Feedback",
        "late_until": "Can still be submitted until {when} (late work may lose points)", "late_open": "Still open · {t}",
        "pts": "{p} pts", "untitled": "(untitled)", "from_announcement": "From announcement: {title}",
        "ann_note": "“{quote}”", "ann_check_ai": "Read by AI, please check", "ann_check_rule": "Auto-read, please check",
        "timetable": "Timetable", "timetable_aside": "From the class schedule · top row = deadlines that day",
        "timetable_manual": "From your config · top row = deadlines that day",
        "online_note": "Online, no fixed meeting time: {names}", "fc_due": "Due",
        "grades": "Grades & completion", "grades_aside": "Rate = points on graded work, not weighted",
        "grade_total": "Total", "grade_hidden": "Hidden", "grade_rate": "Rate",
        "grade_rate_val": "Graded work: {rate}% ({earned}/{possible} points, {n} graded)",
        "grade_rate_detail": "{earned}/{possible} · {n} graded", "grade_none": "Not yet",
        "missing_n": "Missing {n}", "late_n": "Late {n}", "no_missing": "Nothing missing",
        "changes": "Since last update", "changes_since": "Last update: {when}",
        "ch_new": "New", "ch_done": "Submitted", "ch_graded": "Graded", "ch_graded_was": "(was {old})",
        "ch_graded_more": "+{n} more",
        "ch_due": "Due date moved", "ch_removed": "Withdrawn",
        "ch_news": "New announcement", "ch_class_add": "Class added", "ch_class_del": "Class removed",
        "due_on": "due {when}",
        "brief": "Today's brief", "brief_badge": "Self-improving AI agent · just a suggestion",
        "brief_first": "Do these first", "brief_lessons": "What it has learned",
        "brief_follow": "Of the {n} it suggested on {day}: {done} done · {missed} missed · {open} not due yet",
        "brief_follow_unv": " · {n} can't be checked",
        "news": "Recent announcements", "news_aside": "Sentences with dates are highlighted",
        "unread": "Unread", "orig_title": "Original title: {title}",
        "fresh_at": "Data updated {when}",
        "history": "Snapshots:", "footer_updated": "Page made {when}", "footer_auto": "refreshes 4× a day",
        "footer_live": "countdowns are live", "footer_ai": "AI by {model}",
        "footer_built": "Built with {tabler} and {fc}", "footer_project": "Purrfessor",
        "meme_line1": "Tip: in {year},", "meme_line2": "you've wasted {n} weeks",
        "meme_elapsed": "{w} weeks {d} days into {year}", "meme_progress": "Year progress",
        "meme_alt": "Tip: in {year}, you've wasted {n} weeks",
        "warn_no_config": "No personal config found (PURRFESSOR_CONFIG) — using defaults",
        "warn_unknown_preset": "Unknown school preset — using the generic one",
        "warn_no_token": "Couldn't read Canvas: CANVAS_TOKEN is not set. Showing only your timetable and recurring tasks",
        "warn_no_token_reused": "Couldn't read Canvas: CANVAS_TOKEN is not set",
        "warn_token": "Couldn't read Canvas: the token has expired or is invalid (401) — create a new one",
        "warn_http": "Couldn't read Canvas: HTTP {code}", "warn_net": "Couldn't read Canvas: connection error ({err})",
        "warn_banner": "Couldn't read the class schedule ({err}); showing only classes from your config",
        "warn_banner_reused": "Couldn't read the class schedule ({err}); showing the timetable and term dates from the "
                              "last successful read ({when})",
        "warn_canvas_reused": "The to-do list is from the last successful read of Canvas ({when}). Anything that "
                              "changed since is not here yet; announcements and grades are missing for now",
        "warn_news_reused": "Couldn't read the announcements: the deadlines taken from announcements are from the last "
                            "successful read, and newer announcements are not here yet",
        "snapshot_note": "This is the snapshot from {date}; it no longer updates.", "snapshot_latest": "See the latest →",
        "tick_title": "Mark as done: {title} ({course}), due {when}", "term_progress": "Term progress: week {n} of {total}",
        "lock_title": "{name}'s Today · Purrfessor", "lock_instructions": "Enter the password to see today's plan",
        "lock_button": "Open", "lock_placeholder": "Password", "lock_remember": "Remember me for 30 days",
        "lock_error": "Wrong password",
        "wn_title": "What's new", "wn_aria": "What changed on this page, by version", "wn_new": "NEW", "wn_ack": "Got it",
        "wn_see_all": "See all", "wn_all_one": "1 version in total", "wn_all": "{n} versions in total",
        "wn_all_cut": "The newest {shown} of {n} versions", "wn_tag_new": "New", "wn_tag_fix": "Fix", "wn_tag_tweak": "Change",
        "wn_tag_infra": "Reliability",
        "theme_label": "Theme", "theme_default": "Default", "theme_honey": "Honey", "theme_mint": "Mint", "theme_slate": "Slate",
        "mode_light": "light mode", "mode_dark": "dark mode",
        "warn_theme_broken": "The theme settings could not be used, so the default look is shown. Check the [theme] part of your config",
        "warn_theme_shape": "A theme setting has the wrong kind of value (for example text where a [section] belongs), so it was ignored",
        "warn_theme_dropped": "Theme block {n} of [[theme.custom]] was left out: {why}",
        "warn_theme_part": "Theme block {n} of [[theme.custom]]: one part was ignored: {why}",
        "warn_theme_pick": "The default theme or the list of themes was not used as written: {why}",
        "warn_theme_name": "The name given to the page's own look (the built-in theme) was not used, so its standard name is shown: {why}",
        "why_dname": "write a text such as \"Purrfessor\", or { zh = \"text\", en = \"text\" }; the English page cannot show Chinese letters",
        "warn_theme_key": "{where}: one setting is not used by the page, so it was ignored{hint}",
        "warn_theme_style": "[theme] picker_style has to be \"auto\", \"switch\" or \"swatches\", so \"auto\" is used",
        "warn_theme_switch": "[theme] picker_style = \"switch\" needs exactly two themes in the picker, so the row of swatches is shown",
        "hint_word": " (did you mean \"{word}\"?)",
        "why_id": "the id has to be 1 to 24 lowercase letters, digits or dashes, used once, and not \"default\" or the id of a theme that comes with the page",
        "why_extends": "\"extends\" has to name a theme that comes with the page or one written above this one",
        "why_colour": "write a colour like #fff or #ffee99",
        "why_polarity": "in the {mode} the page and card colours (a light mode needs light ones, a dark mode dark ones) do not suit that mode",
        "why_text": "in the {mode} the text is hard to read on the page or the card (contrast {ratio}:1, at least 4.5:1 is needed): use a darker text on a light card, or a lighter one on a dark card",
        "why_labels": "in the {mode} the page and card colours leave no room for readable coloured labels: avoid a card of mid-grey",
        "why_wash": "in the {mode} the text is hard to read on the tint that the accent colour gives a card (for example the today highlight of the calendar): use a darker text on a light card, a lighter one on a dark card, or an accent closer to the card colour",
        "why_accent": "in the {mode} the accent colour cannot be made readable on the page and the card",
        "why_many": "only the first 8 themes of your own are used",
        "why_name": "the theme has no name for this language, so its id is shown",
        "why_default": "the default theme is not one of the offered themes, so the standard look is the default",
        "why_offer": "a theme in \"offer\" does not exist or was left out",
        "where_before": "the before picture", "where_after": "the after picture", "where_footer": "the footer picture", "where_logo": "the logo",
        "where_size": "size", "where_corner": "corner",
        "why_pic_missing": "the file was not found or could not be read, or the value is empty",
        "why_pic_outside": "the path leaves the folder of the config file: use a path inside it",
        "why_pic_url": "web addresses and paths such as C:/... are not used: write a path inside the folder, or the data: text",
        "why_pic_type": "it is not a PNG, JPEG, WebP, GIF or SVG picture",
        "why_pic_mime": "the type written in the data: text is not the type of the picture",
        "why_pic_base64": "the data: text is not valid base64",
        "why_pic_big": "the picture is bigger than {kb} KB",
        "why_pic_pixels": "the picture is more than 4096 pixels wide or high, or has more than 4 million pixels",
        "why_pic_broken": "the size of the picture could not be read: the file may be damaged",
        "warn_card_broken": "The picture card could not be used, so it is left out. Check the [picture_card] part of your config",
        "warn_card_shape": "A setting of the picture card has the wrong kind of value, so it was ignored",
        "warn_card_none": "The picture card has no usable picture, so it is left out",
        "warn_card_picture": "Picture card, {where}: the picture was left out ({why})",
        "warn_card_text": "Picture card: {n} text(s) were left out because the English page cannot show Chinese",
        "warn_card_value": "Picture card, {where}: this value is not one the page knows, so the standard one is used",
        "warn_card_themes": "Picture card: \"themes\" must be one theme id or a list of theme ids, all written as text, and at least one must be a theme this page offers (check the ids and \"offer\"), so the card is left out and the wizard cat stays",
        "warn_card_theme_some": "Picture card: {n} name(s) in \"themes\" are not themes this page offers, so they were ignored",
        "warn_card_key": "Picture card: one setting is not used by the page, so it was ignored{hint}",
        "warn_pictures_heavy": "The pictures add about {kb} KB to every page, and the page and its 30 snapshots all carry them: smaller pictures keep the deploy quick",
    },
    "zh": {
        "html_lang": "zh-CN", "fc_locale": "zh-cn", "page_title": "{name} 的今日",
        "title": "{name} 的今日", "week": "Week {n} / {total}",
        "nav_today": "今天", "nav_todo": "待办", "nav_grades": "成绩", "nav_timetable": "课程表",
        "nav_news": "公告", "nav_home": "首页",
        "stat_classes": "今天的课", "stat_due_today": "今天截止", "stat_due_3d": "3 天内截止", "stat_overdue": "逾期未交",
        "next_class": "下一节课", "next_due": "最近的截止", "loading": "加载中…",
        "today_classes": "今天的课", "classes_count": "{weekday} · {n} 节", "no_classes_today": "今天没有课 🎉",
        "tomorrow": "明天：{items}", "no_classes": "没有课",
        "instructor": "老师", "ta": "TA", "maybe_cancelled": "公告说可能取消", "zoom": "Zoom", "link": "链接",
        "todo_title": "接下来两周要交的", "todo_aside": "做完的任务可以自己打勾（只保存在这台设备）",
        "overdue_group": "逾期未交 · {n}", "nothing_due": "两周内没有要交的 🎉",
        "later_n": "更远的 {n} 项", "done_n": "最近已交 {n} 项", "submitted": "已交",
        "undated_n": "还没设截止日期 · {n} 项", "no_due": "没有截止日期", "undated_more": "还有 {n} 项没列出",
        "undated_help": "Canvas 里没有写截止日期、分值 {pts} 分以上的作业。作业说明里的日期是自动读出来的，不一定是截止时间，请点开作业核对。",
        "undated_hint": "作业说明里提到 {when}：“{quote}” —— 请点开核对",
        "mark_done": "我做完了", "has_feedback": "有评语",
        "late_until": "过了截止时间还能交，到 {when} 关闭（晚交可能扣分）", "late_open": "还能交 · {t}",
        "pts": "{p} 分", "untitled": "（无标题）", "from_announcement": "公告提到：{title}",
        "ann_note": "“{quote}”", "ann_check_ai": "AI 读的，请核对", "ann_check_rule": "自动读的，请核对",
        "timetable": "课程表", "timetable_aside": "自动读取选课系统 · 最上面一行是当天的截止",
        "timetable_manual": "来自你的配置 · 最上面一行是当天的截止",
        "online_note": "线上课，没有固定上课时间：{names}", "fc_due": "截止",
        "grades": "成绩与完成情况", "grades_aside": "得分率按已批改作业直接相加，未按各科权重计算",
        "grade_total": "总成绩", "grade_hidden": "老师未公开", "grade_rate": "得分率",
        "grade_rate_val": "已批改作业得分率 {rate}%（{earned}/{possible} 分，{n} 项）",
        "grade_rate_detail": "{earned}/{possible} · {n} 项", "grade_none": "暂无批改",
        "missing_n": "缺交 {n}", "late_n": "晚交 {n}", "no_missing": "没有缺交",
        "changes": "和上次比", "changes_since": "上次更新：{when}",
        "ch_new": "新作业", "ch_done": "已交", "ch_graded": "出分了", "ch_graded_was": "（原来 {old}）",
        "ch_graded_more": "还有 {n} 项",
        "ch_due": "截止改了", "ch_removed": "被撤下",
        "ch_news": "新公告", "ch_class_add": "课表新增", "ch_class_del": "课表去掉",
        "due_on": "{when} 截止",
        "brief": "今日简报", "brief_badge": "AI Agent 自改进智能体生成 · 仅供参考",
        "brief_first": "今天先做", "brief_lessons": "它学到的经验",
        "brief_follow": "{day} 建议先做的 {n} 件：已交 {done} · 错过 {missed} · 还没到期 {open}",
        "brief_follow_unv": " · 看不到完成情况 {n}",
        "news": "最近的公告", "news_aside": "带日期的句子会自动标出来",
        "unread": "未读", "orig_title": "原标题：{title}",
        "fresh_at": "数据更新于 {when}",
        "history": "历史快照：", "footer_updated": "页面生成于 {when}", "footer_auto": "每天自动更新 4 次",
        "footer_live": "倒计时实时计算", "footer_ai": "中文由 {model} 翻译",
        "footer_built": "用 {tabler} 和 {fc} 构建", "footer_project": "Purrfessor · 喵教授",
        "meme_line1": "小提示：你已经在{year}", "meme_line2": "浪费了{n}个星期了",
        "meme_elapsed": "今年已过 {w} 周 {d} 天", "meme_progress": "全年进度",
        "meme_alt": "小提示：你已经在{year}浪费了{n}个星期了",
        "warn_no_config": "没有找到个人配置（PURRFESSOR_CONFIG），先用默认设置",
        "warn_unknown_preset": "没有这个学校预设，先用通用预设",
        "warn_no_token": "没读到 Canvas：没有设置 CANVAS_TOKEN。下面只有课表和固定作业",
        "warn_no_token_reused": "没读到 Canvas：没有设置 CANVAS_TOKEN",
        "warn_token": "没读到 Canvas：token 失效或过期（401），需要重新生成",
        "warn_http": "没读到 Canvas：返回 HTTP {code}", "warn_net": "没读到 Canvas：连接出错（{err}）",
        "warn_banner": "没读到选课系统的课表（{err}），课表只显示配置里手填的部分",
        "warn_banner_reused": "没读到选课系统的课表（{err}），先用 {when} 最后一次读到的课表和学期日期",
        "warn_canvas_reused": "待办用的是 {when} 最后一次读到的 Canvas 数据，之后的变化这里还看不到；公告和成绩暂时没有",
        "warn_news_reused": "公告没读到：待办里从公告读出的截止日期用的是上一次读到的，之后新发的公告这里还看不到",
        "snapshot_note": "这是 {date} 的历史快照，内容不会再更新。", "snapshot_latest": "查看最新的 →",
        "tick_title": "标记为已完成：{title}（{course}），{when} 截止", "term_progress": "学期进度：第 {n} 周，共 {total} 周",
        "lock_title": "{name} 的今日 · 喵教授", "lock_instructions": "输入口令查看今天要做的事",
        "lock_button": "打开", "lock_placeholder": "口令", "lock_remember": "30 天内记住我", "lock_error": "口令不对",
        "wn_title": "更新日志", "wn_aria": "这个页面每个版本有什么变化", "wn_new": "新", "wn_ack": "知道了",
        "wn_see_all": "看全部", "wn_all_one": "共 1 个版本", "wn_all": "共 {n} 个版本",
        "wn_all_cut": "最新的 {shown} 个，共 {n} 个版本", "wn_tag_new": "新功能", "wn_tag_fix": "修正", "wn_tag_tweak": "调整",
        "wn_tag_infra": "稳定性",
        "theme_label": "主题", "theme_default": "默认", "theme_honey": "蜂蜜黄", "theme_mint": "薄荷绿", "theme_slate": "石板灰",
        "mode_light": "浅色模式", "mode_dark": "深色模式",
        "warn_theme_broken": "主题设置没能用上，先用默认外观。请检查配置里的 [theme] 部分",
        "warn_theme_shape": "主题的某个设置写法不对（比如该写 [小节] 的地方写了文字），已忽略",
        "warn_theme_dropped": "[[theme.custom]] 里的第 {n} 块主题没有启用：{why}",
        "warn_theme_part": "[[theme.custom]] 里的第 {n} 块主题：有一部分被忽略：{why}",
        "warn_theme_pick": "默认主题或主题列表没有按你写的使用：{why}",
        "warn_theme_name": "给页面原本的外观（内置主题）起的名字没有用上，仍显示标准名字：{why}",
        "why_dname": "请写一段文字，比如 \"Purrfessor\"，或者 { zh = \"text\", en = \"text\" }；英文页面不能出现汉字",
        "warn_theme_key": "{where}：有一个设置页面用不到，已忽略{hint}",
        "warn_theme_style": "[theme] 里的 picker_style 只能写 \"auto\"、\"switch\" 或 \"swatches\"，已按 \"auto\" 处理",
        "warn_theme_switch": "[theme] 里的 picker_style = \"switch\" 需要恰好两个主题，所以仍显示色块",
        "hint_word": "（是不是想写“{word}”？）",
        "why_id": "id 要用 1 到 24 个小写字母、数字或短横线，不能重复，也不能是“default”或页面自带主题的 id",
        "why_extends": "“extends”要写页面自带的主题，或者写在这一块上面的主题",
        "why_colour": "颜色请写成 #fff 或 #ffee99 这样",
        "why_polarity": "{mode}的页面色和卡片色（浅色模式要用浅色，深色模式要用深色）不适合这个模式",
        "why_text": "{mode}下文字在页面或卡片上不容易看清（对比度 {ratio}:1，至少要 4.5:1）：浅色卡片用更深的文字，深色卡片用更浅的文字",
        "why_labels": "{mode}下页面和卡片的颜色让彩色小标签没法看清：避开中灰色的卡片",
        "why_wash": "{mode}下文字在被强调色染浅的卡片上（比如日历里的“今天”）不容易看清：浅色卡片用更深的文字，深色卡片用更浅的文字，或者让强调色更接近卡片的颜色",
        "why_accent": "{mode}下的强调色在页面和卡片上没法调到看得清",
        "why_many": "自己写的主题只用前 8 个",
        "why_name": "这个主题没有这种语言的名字，所以显示它的 id",
        "why_default": "默认主题不在列出的主题里，所以默认用标准外观",
        "why_offer": "“offer”里有一个主题不存在或没有启用",
        "where_before": "“之前”的图片", "where_after": "“之后”的图片", "where_footer": "底部的图片", "where_logo": "标志",
        "where_size": "大小", "where_corner": "角标位置",
        "why_pic_missing": "没找到文件、读不了，或者写的是空的",
        "why_pic_outside": "路径走出了配置文件所在的文件夹：请用文件夹里面的路径",
        "why_pic_url": "不能用网址，也不能用 C:/... 这样的路径：请写文件夹里的路径，或者 data: 开头的文字",
        "why_pic_type": "它不是 PNG、JPEG、WebP、GIF 或 SVG 图片",
        "why_pic_mime": "data: 文字里写的类型和图片的真实类型不一致",
        "why_pic_base64": "data: 文字不是有效的 base64",
        "why_pic_big": "图片超过了 {kb} KB",
        "why_pic_pixels": "图片的宽或高超过 4096 像素，或者总共超过 400 万像素",
        "why_pic_broken": "读不出图片的尺寸：文件可能已损坏",
        "warn_card_broken": "对比图卡片没能用上，已不显示。请检查配置里的 [picture_card] 部分",
        "warn_card_shape": "对比图卡片的某个设置写法不对，已忽略",
        "warn_card_none": "对比图卡片里没有能用的图片，已不显示",
        "warn_card_picture": "对比图卡片，{where}：这张图没有用上（{why}）",
        "warn_card_text": "对比图卡片：有 {n} 处文字没有显示，因为英文页面不能出现中文",
        "warn_card_value": "对比图卡片，{where}：这个值页面不认识，改用标准的",
        "warn_card_themes": "对比图卡片：“themes”要写一个主题 id，或者一串主题 id，都用文字写，而且至少有一个是这个页面提供的主题（请检查 id 和“offer”），所以不显示卡片，仍然是巫师猫",
        "warn_card_theme_some": "对比图卡片：“themes”里有 {n} 个名字不是这个页面提供的主题，已忽略",
        "warn_card_key": "对比图卡片：有一个设置页面用不到，已忽略{hint}",
        "warn_pictures_heavy": "图片让每个页面多了约 {kb} KB，页面和它的 30 份快照都带着：图片小一点，部署更快",
    },
}

# Canvas planner item types. Canvas 待办类型。
KINDS = {
    "en": {"assignment": "Assignment", "quiz": "Quiz", "discussion_topic": "Discussion", "wiki_page": "Reading",
           "planner_note": "Note", "calendar_event": "Event", "assessment_request": "Peer review", "_": "Task",
           "announcement": "Announcement"},
    "zh": {"assignment": "作业", "quiz": "测验", "discussion_topic": "讨论", "wiki_page": "阅读",
           "planner_note": "备忘", "calendar_event": "日程", "assessment_request": "互评", "_": "任务",
           "announcement": "公告"},
}

# Class meeting types (Banner scheduleTypeDescription → key). 上课类型。
MEETINGS = {
    "en": {"lecture": "Lecture", "discussion": "Discussion", "lab": "Lab", "workshop": "Workshop",
           "seminar": "Seminar", "studio": "Studio", "activity": "Activity", "exam": "Exam"},
    "zh": {"lecture": "大课", "discussion": "讨论课", "lab": "Lab", "workshop": "工作坊",
           "seminar": "研讨课", "studio": "Studio", "activity": "活动", "exam": "考试"},
}

WEEKDAYS = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "zh": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]}
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
RELATIVE = {"en": {-1: "Yesterday", 0: "Today", 1: "Tomorrow"},
            "zh": {-1: "昨天", 0: "今天", 1: "明天", 2: "后天"}}
# What a version brought, in the quiet line of the changelog ("3 new · 2 fixes"): (one, many) for each kind of entry.
# 一个版本带来了什么（更新日志那一行里的“新增 3 · 修正 2”）：每种条目（单数，复数）。
TALLY = {"en": {"new": ("{n} new", "{n} new"), "fix": ("{n} fix", "{n} fixes"), "tweak": ("{n} change", "{n} changes")},
         "zh": {"new": ("新增 {n}", "新增 {n}"), "fix": ("修正 {n}", "修正 {n}"), "tweak": ("调整 {n}", "调整 {n}")}}

# Text the browser script needs. 前端脚本用的文字。
JS = {
    "en": {"d": "d ", "h": "h ", "m": "m ", "s": "s", "startsIn": "starts in {t}", "inClass": "In class · {t} left",
           "noMore": "No more classes this week", "left": "{t} left", "nothingDue": "Nothing due soon 🎉",
           "due": "due", "overdueBy": "overdue {t}", "unitD": ["day", "days"], "unitH": ["hour", "hours"],
           "unitM": ["min", "min"], "in": "in {t}", "live": "In class", "ended": "Ended",
           "rel": ["Today", "Tomorrow"], "greet": ["Up late — get some rest", "Good morning", "Good afternoon",
                                                    "Good afternoon", "Good evening"],
           "elapsed": "{w} weeks {d} days into {year}", "freshNow": "just now", "freshAgo": "{t} ago",
           "freshOld": "{t} ago · over {n} hours old, it may be out of date",
           "fcFailed": "The calendar could not be loaded, so this is the week as a list (a refresh usually fixes it).",
           "fcSlow": "The calendar is still loading, so this is the week as a list for now.",
           "fcNothing": "No classes or deadlines this week.",
           "wnMore": "+{n} more",
           "wnEarlier": ["1 earlier version you have not seen", "{n} earlier versions you have not seen"]},
    "zh": {"d": "天", "h": "小时", "m": "分", "s": "秒", "startsIn": "{t} 后开始", "inClass": "上课中 · 还剩 {t}",
           "noMore": "这周没有更多课了", "left": "还剩 {t}", "nothingDue": "近期没有要交的 🎉",
           "due": "截止", "overdueBy": "已逾期 {t}", "unitD": ["天", "天"], "unitH": ["小时", "小时"],
           "unitM": ["分钟", "分钟"], "in": "{t}后", "live": "上课中", "ended": "已结束",
           "rel": ["今天", "明天", "后天"], "greet": ["夜深了，早点休息", "早上好", "中午好", "下午好", "晚上好"],
           "elapsed": "今年已过 {w} 周 {d} 天", "freshNow": "刚刚", "freshAgo": "{t}前",
           "freshOld": "{t}前 · 已超过 {n} 小时，可能不是最新的",
           "fcFailed": "日历没有加载出来，先用列表显示这一周的安排（刷新一下通常就好了）。",
           "fcSlow": "日历还在加载，先用列表显示这一周的安排。",
           "fcNothing": "这一周没有课，也没有要交的。",
           "wnMore": "还有 {n} 项",
           "wnEarlier": ["更早的 {n} 个版本你还没看过", "更早的 {n} 个版本你还没看过"]},
}


class T:
    """t = T("zh"); t("title", name="Alex"); t.weekday(d); t.md(d) …"""

    def __init__(self, lang: str):
        self.lang = lang if lang in STRINGS else "en"
        self.s = STRINGS[self.lang]

    def __call__(self, key: str, **kw) -> str:
        return self.s[key].format(**kw) if kw else self.s[key]

    def kind(self, planner_type: str) -> str:
        return KINDS[self.lang].get(planner_type, KINDS[self.lang]["_"])

    def meeting(self, key: str) -> str:
        return MEETINGS[self.lang].get(key, key)

    def weekday(self, d: date) -> str:
        return WEEKDAYS[self.lang][d.weekday()]

    def md(self, d: date | datetime) -> str:
        """9/29 周二 · Tue 9/29"""
        return f"{d.month}/{d.day} {self.weekday(d)}" if self.lang == "zh" else f"{self.weekday(d)} {d.month}/{d.day}"

    def long(self, d: date) -> str:
        """9月29日 周二 · Tuesday, Sep 29"""
        if self.lang == "zh":
            return f"{d.month}月{d.day}日 {self.weekday(d)}"
        return f"{d:%A}, {MONTHS_EN[d.month - 1]} {d.day}"

    def full(self, d: date) -> str:
        """2026年12月1日 · Dec 1, 2026: a day with its year, made from the tables here (no strftime, no locale)."""
        if self.lang == "zh":
            return f"{d.year}年{d.month}月{d.day}日"
        return f"{MONTHS_EN[d.month - 1]} {d.day}, {d.year}"

    def tally(self, counts: dict[str, int]) -> str:
        """'3 new · 2 fixes' · '新增 3 · 修正 2': the kinds with something in them, in the order of TALLY."""
        kinds = TALLY[self.lang]
        return " · ".join(kinds[k][counts[k] != 1].format(n=counts[k]) for k in kinds if counts.get(k))

    def rel_day(self, day: date, today: date) -> str:
        return RELATIVE[self.lang].get((day - today).days, self.weekday(day))

    def day_heading(self, day: date, today: date) -> str:
        rel = RELATIVE[self.lang].get((day - today).days) if (day - today).days >= 0 else None
        return f"{rel} · {self.md(day)}" if rel else self.md(day)

    def when(self, dt: datetime, today: date | None = None) -> str:
        head = self.rel_day(dt.date(), today) if today else self.md(dt)
        return f"{head} {dt:%H:%M}"

    def stamp(self, dt: datetime) -> str:
        """11/27 15:11 PST: a moment with its time zone, the same in both languages."""
        return f"{dt.month}/{dt.day} {dt:%H:%M} {dt.tzname()}"

    def overdue_by(self, delta: timedelta) -> str:
        """'overdue 53 days' · '已逾期 53 天': how long ago, in one unit. The page script writes the same text live."""
        s, j = int(abs(delta.total_seconds())), JS[self.lang]
        n, unit = (s // 86400, "unitD") if s >= 86400 else (s // 3600, "unitH") if s >= 3600 else (max(s // 60, 1), "unitM")
        return j["overdueBy"].format(t=f"{n} {j[unit][0 if n == 1 else 1]}")

    def countdown(self, delta: timedelta) -> str:
        s = int(delta.total_seconds())
        if s < 0:
            return self.overdue_by(delta)
        j = JS[self.lang]
        d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
        text = f"{d}{j['d']}{h}{j['h']}" if d else f"{h}{j['h']}{m}{j['m']}" if h else f"{m}{j['m']}"
        return text.strip()
