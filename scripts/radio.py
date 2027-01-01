"""Small, self-contained GitHub-safe SVGs. No scripts, fonts or other remote assets."""
from html import escape
from math import hypot, sqrt

FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif"
COLORS = ("#78d2ff", "#ffad88", "#ffe080", "#8ae4cd", "#bcafff")
LEVELS = ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")


def text(x, y, string, size=13, color="#eaf3ff", weight=500, anchor="start"):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
            f'font-size="{size}" font-weight="{weight}">{escape(str(string))}</text>')


def panel(width, height, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" font-family="{FONT}">
<title>{escape(title)}</title>
<defs>
  <linearGradient id="night" x2="100%" y2="100%">
    <stop stop-color="#122644"/><stop offset=".65" stop-color="#172f57"/><stop offset="1" stop-color="#243564"/>
  </linearGradient>
</defs>
<rect x="1" y="1" width="{width - 2}" height="{height - 6}" rx="17" fill="url(#night)" stroke="#334e79"/>
{body}
</svg>
"""


def activity(s):
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in s["weeks"]]
    bars = []
    for i, value in enumerate(totals):
        # Use a square-root scale so quieter weeks stay visible between peaks.
        h = 2 + 36 * sqrt(value / max(1, max(totals)))
        x = 180 + 192 * i / (len(totals) - 1)
        color = "#ffbc8d" if value and value == max(totals) else "#72cdff" if value else "#435e85"
        bars.append(f'<rect x="{x:.1f}" y="{84-h:.1f}" height="{h:.1f}" width="2.6" rx="1.3" fill="{color}"/>')

    body = text(21, 33, "近一年贡献", 15, "#b8d9f8", 600)
    body += text(19, 83, f"{s['contributions']:,}", 44, "#fff", 720)
    body += text(374, 33, "每周贡献量", 12, "#adcaec", 500, "end")
    body += "\n" + "".join(bars)
    body += '\n<path d="M20 104H376" stroke="#39577d"/>\n'
    for i, (caption, key) in enumerate([("活跃天数", "active"), ("当前连续", "streak"), ("最长连续", "longest")]):
        x = 68 + 130 * i
        body += text(x, 137, f"{s[key]} 天", 20, COLORS[i], 700, "middle")
        body += text(x, 160, caption, 13, "#c3d9f4", 500, "middle")
    return panel(396, 186, f"近一年 {s['contributions']} 次贡献 · 最长连续 {s['longest']} 天", body)


def languages(s):
    body = text(21, 33, "代码语言", 15, "#b8d9f8", 600)
    body += text(375, 33, f"{s['repos']} 个自有公开仓库", 12, "#adcaec", 500, "end")
    body += '\n<defs><clipPath id="pill"><rect x="21" y="51" width="354" height="15" rx="7.5"/></clipPath></defs>'
    x = 21
    for i, (language, share) in enumerate(s["languages"]):
        color = COLORS[i]
        w = share * 3.54
        body += f'\n<rect x="{x:.2f}" y="51" width="{w:.2f}" height="15" fill="{color}" clip-path="url(#pill)"/>'
        x += w
        col, y = i % 2 * 187, 99 + i // 2 * 30
        name = language[:12] + "…" if len(language) > 13 else language
        body += f'<circle cx="{27+col}" cy="{y-5}" r="5" fill="{color}"/>'
        body += text(40+col, y, name, 14, "#f4f7ff", 600)
        body += text(187+col, y, f"{share:.1f}%", 14, color, 600, "end")
    body += text(374, 159, "按代码字节数统计", 12, "#adcaec", 500, "end")
    return panel(396, 186, "语言占比 · 不含 Fork", body)


def comet(s, animated=True):
    weeks = s["weeks"]
    pitch = 742 / len(weeks)
    palette = ("#284467", "#5690cc", "#72cbf3", "#96ecdc", "#ffd192")
    cells = []
    route = [(19, 104)]
    for col, week in enumerate(weeks):
        x = 27 + pitch * (col + 0.5)
        active = []
        for row, day in enumerate(week["contributionDays"]):
            y = 58 + row * 14
            level = LEVELS.index(day["contributionLevel"])
            cells.append((x, y, level))
            if level:
                active.append(y)
        # Visit every lit square, reversing direction in alternate columns.
        route.extend((x, y) for y in (active[::-1] if col % 2 else active))
    route.extend([(777,104), (778,146), (775,156), (762,164), (34,164), (21,156), (18,146), route[0]])
    distance = 0
    arrival = {}
    for (x, y), dest in zip(route, route[1:]):
        distance += hypot(dest[0] - x, dest[1] - y)
        arrival[dest] = distance
    body = text(27, 33, "贪吃猫　/　贡献日历", 17, "#d8e8ff", 600)
    body += text(769, 32, f"{s['start']:%Y.%m.%d}   —   {s['end']:%Y.%m.%d}", 15, "#b3cfed", 500, "end")
    for x, y, level in cells:
        delay = (32 * arrival[x, y] / distance) - 1.5 if level else None
        pulse = f' class="star" style="animation-delay:{delay:.3f}s"' if animated and level else ""
        body += f'\n<rect x="{x-5.5:g}" y="{y-5.5}" fill="{palette[level]}" width="11" height="11" rx="2.7"{pulse}/>'
    if not animated:
        return panel(796, 187, "近一年贡献日历", body)
    path = "M" + " L".join(f"{x:g},{y}" for x,y in route) + " Z"
    body += f"""
<defs><path id="route" d="{path}"/></defs>
<style>
@media (prefers-reduced-motion:reduce) {{ .moving {{display:none}} }}
@media (prefers-reduced-motion:no-preference) {{
  .star {{animation:collect 32s linear infinite}}
  @keyframes collect {{0% {{opacity:1}} .9%,4% {{opacity:.12}} 6%,100% {{opacity:1}} }}
}}
</style>
<g class="moving">
"""
    # A short warm trail follows the cat along the same path.
    for i in range(6, -1, -1):
        shape = f'<circle r="{6 - .65*i:.1f}" fill="#ffbf85" opacity="{1 - i*.12:.2f}"/>'
        if not i:
            shape = """<path d="M-10 0l1-10 6 4q3-1 6 0l6-4 1 10q1 9-10 9T-10 0" fill="#fff0ce" stroke="#975231" stroke-width="1.2"/>
<path stroke="#282244" stroke-width="2.3" stroke-linecap="round" d="M-4 0v1M4 0v1"/>
<path d="M-1 3h2L0 4z" fill="#a65945"/>"""
        body += (f'<g>{shape}<animateMotion begin="{-1.5+i*.105:.3f}s" dur="32s" repeatCount="indefinite">'
                 '<mpath xlink:href="#route"/></animateMotion></g>\n')
    return panel(796, 187, "贪吃猫循着过去一年的贡献轨迹前行", body + "</g>")


def awards(s):
    items = (("代码提交", "commits"), ("Pull Requests", "prs"), ("仓库获星", "stars"), ("关注者", "followers"))
    body = ""
    for i, (label, field) in enumerate(items):
        x = 88 + i * 175
        tone = COLORS[i]
        body += f"""
<g transform="translate({x} 36)">
  <path d="M-21 -2L-29 26L-17 21L-9 31L0 5L9 31L17 21L29 26L21 -2Z" fill="{tone}" opacity=".85"/>
  <circle r="24" fill="#14294c" stroke="{tone}" stroke-width="4"/>
  <path d="M0-17L5-6 17-5 8 4 10 16 0 10-10 16-8 4-17-5-5-6Z" fill="{tone}"/>
</g>"""
        body += text(x, 97, f"{s[field]:,}", 25, "#fff", 700, "middle")
        body += text(x, 120, label, 15, "#d5e9ff", 500, "middle")
    return panel(700, 146, "公开数据纪念章", body)


def render(stats):
    return {"activity.svg": activity(stats), "languages.svg": languages(stats),
            "cat.svg": comet(stats), "cat-still.svg": comet(stats, animated=False),
            "awards.svg": awards(stats)}
