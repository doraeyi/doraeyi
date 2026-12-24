#!/usr/bin/env python3
"""產生 README 用的動畫 SVG 卡片。

  python scripts/build.py            用 scripts/data.json 的資料重畫
  python scripts/build.py --fetch    先從 GitHub 抓最新資料再重畫(需要 GITHUB_TOKEN)

每張 SVG 都把用到的字型子集嵌進檔案裡，所以在任何裝置上看起來都一樣。
沒有動畫時的樣子就是完整畫面，開啟「減少動態效果」的人也看得到全部內容。
"""
import base64, datetime, html, io, json, math, os, re, sys, urllib.request
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

USER = "doraeyi"
HERE = Path(__file__).parent
OUT = HERE.parent / "assets"
DATA = HERE / "data.json"
ICONS = json.loads((HERE / "icons.json").read_text())

# 配色：只用一個主色，換這裡就會整套換掉
BG, PANEL, LINE = "#0f1312", "#171d1b", "#27302d"
TEXT, MUTED, DIM = "#edf2ef", "#93a09a", "#66736d"
ACC, ACC2, ACC3 = "#7fe3bb", "#3f9c7c", "#1f5343"
WARM = "#f3c677"

LANG_COLOR = {"TypeScript": "#7fe3bb", "Rust": "#f3c677", "Svelte": "#ef8f6b", "Dart": "#6fb7e8",
              "Python": "#b7a5ee", "JavaScript": "#d9dc8a", "CSS": "#8d9b95", "HTML": "#66736d"}


# ---------- 字型與外框 ----------
FONTS = {"S": "sans", "B": "bold", "M": "mono", "Z": "zh"}


def font_css(svg):
    text = html.unescape("".join(re.findall(r">([^<>]+)<", re.sub(r"<style>.*?</style>", "", svg, flags=re.S))))
    latin = {c for c in text if ord(c) < 0x2000} | {" "}
    wide = {c for c in text if ord(c) >= 0x2000}
    css = ""
    for fam, name in FONTS.items():
        chars = wide if fam == "Z" else latin
        cls = {"S": "", "B": 'class="[^"]*\\bb\\b', "M": 'class="[^"]*\\bm\\b', "Z": ""}[fam]
        if not chars or (cls and not re.search(cls, svg)):
            continue
        font = TTFont(HERE / "fonts" / f"{name}.woff2")
        opt = subset.Options(flavor="woff2", layout_features=["kern", "liga", "tnum"], hinting=False)
        sub = subset.Subsetter(opt)
        sub.populate(text="".join(sorted(chars)))
        sub.subset(font)
        font.flavor = "woff2"
        font["head"].modified = 3800000000          # 內容沒變時輸出就不變
        font.recalcTimestamp = False
        buf = io.BytesIO()
        font.save(buf)
        css += (f"@font-face{{font-family:{fam};src:url(data:font/woff2;base64,"
                f"{base64.b64encode(buf.getvalue()).decode()})}}")
    return css


BASE = f"""
text{{font-family:S,Z,'Segoe UI','Noto Sans TC','PingFang TC',sans-serif;fill:{TEXT}}}
.b{{font-family:B,Z,'Segoe UI','Noto Sans TC',sans-serif}}
.m{{font-family:M,Z,Consolas,Menlo,monospace}}
.mu{{fill:{MUTED}}}.di{{fill:{DIM}}}.ac{{fill:{ACC}}}
.o{{transform-box:fill-box;transform-origin:center}}
.beam{{fill:none;stroke:{ACC};stroke-width:1.4;stroke-dasharray:9 91;stroke-linecap:round;animation:beam 9s linear infinite}}
@keyframes beam{{to{{stroke-dashoffset:-100}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""


def card(name, w, h, body, css="", defs="", label="", beam=False, frame=True):
    """w/h 含四周 6 單位的留白，卡片之間的間距就靠它。"""
    rect = f'x="6" y="6" width="{w-12}" height="{h-12}" rx="22"'
    fr = f'<rect {rect} fill="{BG}" stroke="{LINE}"/>' if frame else ""
    if beam:
        body += f'<rect class="beam" {rect} pathLength="100"/>'
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
           f'aria-label="{html.escape(label)}"><defs><clipPath id="card"><rect {rect}/></clipPath>{defs}</defs>'
           f'{fr}{body}</svg>')
    style = "<style>" + font_css(svg) + re.sub(r"\n\s*", "", BASE + css) + "</style>"
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.svg").write_text(svg.replace("<defs>", style + "<defs>", 1), encoding="utf-8")


def t(x, y, s, size=14, cls="", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" class="{cls}" {extra}>{html.escape(s)}</text>'


_bold = TTFont(HERE / "fonts" / "bold.woff2")


def title(x, y, s, size):
    """標題加箭頭，箭頭位置依實際字寬計算。"""
    cmap, hmtx = _bold.getBestCmap(), _bold["hmtx"]
    w = sum(hmtx[cmap[ord(c)]][0] for c in s) / _bold["head"].unitsPerEm * size
    return t(x, y, s, size, "b") + arrow(round(x + w + 12), round(y - size * .5))


def chips(x, y, names):
    out = ""
    for n in names:
        w = len(n) * 7.3 + 22
        out += (f'<rect x="{x}" y="{y}" width="{w:.1f}" height="26" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
                + t(round(x + w / 2, 1), y + 17.5, n, 12, "m mu", 'text-anchor="middle"'))
        x += w + 8
    return out


def arrow(x, y):
    return f'<path class="arr" d="M{x} {y+9}l9-9m-7.5 0h7.5v7.5" fill="none" stroke="{MUTED}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'


# ---------- 開場：膠囊撐開成整塊面板 ----------
def hero():
    W, H = 880, 290
    css = f"""
#shell{{animation:open 1.5s cubic-bezier(.2,.9,.15,1) .35s both}}
@keyframes open{{0%{{x:370px;y:20px;width:140px;height:36px;rx:18px}}
28%{{x:290px;y:20px;width:300px;height:36px;rx:18px}}100%{{x:6px;y:6px;width:868px;height:278px;rx:22px}}}}
.l{{animation:rise .9s cubic-bezier(.2,.9,.2,1) both}}
@keyframes rise{{from{{transform:translateY(105px)}}}}
.f{{animation:fade 1s ease-out both}}@keyframes fade{{from{{opacity:0;transform:translateY(10px)}}}}
.wv{{animation:fadein 1.6s ease-out 1s both}}@keyframes fadein{{from{{opacity:0}}}}
.d{{fill:{ACC};opacity:.35;animation:wave 4.2s ease-in-out infinite}}
@keyframes wave{{0%,100%{{transform:translateY(16px);opacity:.1}}50%{{transform:translateY(-16px);opacity:.95}}}}
.r{{animation:roll 12s cubic-bezier(.7,0,.2,1) infinite}}
@keyframes roll{{0%,27%{{transform:translateY(0)}}33%,60%{{transform:translateY(-34px)}}66%,94%{{transform:translateY(-68px)}}100%{{transform:translateY(-102px)}}}}
.sheen{{animation:sheen 7s ease-in-out 2.5s infinite both}}
@keyframes sheen{{0%{{transform:translateX(-260px)}}45%,100%{{transform:translateX(360px)}}}}
"""
    dots = ""
    rows, cols = 12, 34
    for r in range(rows):
        p = (r / (rows - 1)) ** 1.5
        y = 112 + p * 142
        spread = 13 + p * 17
        for c in range(cols):
            x = 610 + (c - (cols - 1) / 2) * spread
            if not 318 < x < 868:
                continue
            fade = min(1, (x - 318) / 190)
            delay = -((c * .17 + math.sin(r * .55) * .9 + r * .13) % 4.2)
            dots += (f'<g opacity="{fade:.2f}"><circle class="d" cx="{x:.0f}" cy="{y:.0f}" r="{.8 + p*1.9:.1f}" '
                     f'style="animation-delay:{delay:.2f}s"/></g>')
    letters, x = "", 44
    for i, (ch, adv) in enumerate(zip("Liam", (51, 24, 53, 78))):
        letters += f'<text class="b l" x="{x}" y="150" font-size="92" style="animation-delay:{1.05+i*.08:.2f}s">{ch}</text>'
        x += adv
    lines = ["Full-stack Developer", "把每天會用的東西做出來", "持續學習中", "Full-stack Developer"]
    roll = "".join(t(0, 24 + i * 34, s, 21) for i, s in enumerate(lines))
    defs = ('<clipPath id="nm"><rect x="40" y="66" width="270" height="100"/></clipPath>'
            '<clipPath id="rl"><rect x="0" y="0" width="330" height="33"/></clipPath>'
            f'<clipPath id="nmt"><text class="b" x="44" y="150" font-size="92">L</text><text class="b" x="95" y="150" font-size="92">i</text>'
            '<text class="b" x="119" y="150" font-size="92">a</text><text class="b" x="172" y="150" font-size="92">m</text></clipPath>'
            f'<linearGradient id="sh"><stop stop-color="{ACC}" stop-opacity="0"/><stop offset=".5" stop-color="{ACC}"/><stop offset="1" stop-color="{ACC}" stop-opacity="0"/></linearGradient>')
    body = (f'<rect id="shell" x="6" y="6" width="868" height="278" rx="22" fill="{BG}" stroke="{LINE}"/>'
            f'<g class="wv" clip-path="url(#card)">{dots}</g>'
            f'<g clip-path="url(#nm)">{letters}</g>'
            f'<g clip-path="url(#nmt)"><rect class="sheen" x="0" y="60" width="170" height="110" fill="url(#sh)"/></g>'
            f'<g class="f" style="animation-delay:1.5s"><g transform="translate(47 176)" clip-path="url(#rl)"><g class="r">{roll}</g></g></g>'
            f'<g class="f" style="animation-delay:1.7s">{t(47, 244, "github.com/doraeyi", 13, "m di")}</g>')
    card("hero", W, H, body, css, defs, "Liam，Full-stack Developer，持續學習中", frame=False)


# ---------- Ovelo：膠囊在四種狀態間變形 ----------
def ovelo():
    W, H = 528, 310
    cx = 264
    def geo(w, h): return f"x:{cx-w/2}px;width:{w}px;height:{h}px"
    css = f"""
#cap{{animation:morph 15s cubic-bezier(.3,1.2,.35,1) infinite}}
@keyframes morph{{0%,18%{{{geo(150,40)}}}21%,41%{{{geo(262,40)}}}44%,62%{{{geo(300,40)}}}66%,94%{{{geo(440,118)}}}98%,100%{{{geo(150,40)}}}}}
.s{{animation:15s ease-out infinite both}}
.s2,.s3,.s4{{opacity:0}}
.s1{{animation-name:s1}}.s2{{animation-name:s2}}.s3{{animation-name:s3}}.s4{{animation-name:s4}}
@keyframes s1{{0%,17%{{opacity:1}}19%,97%{{opacity:0}}99%,100%{{opacity:1}}}}
@keyframes s2{{0%,20%{{opacity:0}}23%,40%{{opacity:1}}42%,100%{{opacity:0}}}}
@keyframes s3{{0%,43%{{opacity:0}}46%,61%{{opacity:1}}63%,100%{{opacity:0}}}}
@keyframes s4{{0%,66%{{opacity:0;transform:translateY(-8px)}}70%,93%{{opacity:1;transform:none}}95%,100%{{opacity:0;transform:none}}}}
.eq{{transform-box:fill-box;transform-origin:50% 100%;animation:eq .9s ease-in-out infinite alternate}}
@keyframes eq{{from{{transform:scaleY(.25)}}to{{transform:scaleY(1)}}}}
.ck{{stroke-dasharray:20;animation:ck 15s linear infinite}}
@keyframes ck{{0%,46%{{stroke-dashoffset:20}}50%,100%{{stroke-dashoffset:0}}}}
.ring{{animation:ring 15s linear infinite}}@keyframes ring{{0%,66%{{stroke-dashoffset:0}}95%,100%{{stroke-dashoffset:-55}}}}
.pg{{animation:pg 15s linear infinite;transform-box:fill-box;transform-origin:0 0}}@keyframes pg{{0%,66%{{transform:scaleX(.25)}}96%,100%{{transform:scaleX(1)}}}}
"""
    def eq(x, y, h, n=5):
        return "".join(f'<rect class="eq" x="{x+i*6}" y="{y-h}" width="3" height="{h}" rx="1.5" fill="{ACC}" '
                       f'style="animation-delay:{-(i*.37)%.9:.2f}s;animation-duration:{.6+(i*7%5)*.12:.2f}s"/>' for i in range(n))
    y0 = 40
    s1 = t(213, y0 + 25.5, "10:24", 15, "b") + "".join(
        f'<circle cx="{289+i*11}" cy="{y0+20}" r="2.8" fill="{ACC if i==0 else DIM}"/>' for i in range(3))
    s2 = (f'<rect x="143" y="{y0+9}" width="22" height="22" rx="6" fill="{ACC2}"/><circle cx="154" cy="{y0+20}" r="4" fill="{BG}"/>'
          + t(176, y0 + 25, "正在播放", 14) + eq(350, y0 + 28, 16))
    s3 = (f'<circle cx="138" cy="{y0+20}" r="10" fill="{ACC}"/><path class="ck" d="M133.5 {y0+20.5}l3.2 3.2 6-6.4" fill="none" stroke="{BG}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
          + t(158, y0 + 25, "Claude 跑完了", 14) + t(400, y0 + 25, "剛剛", 12.5, "mu", 'text-anchor="end"'))
    s4 = (t(72, y0 + 62, "10:24", 34, "b") + t(73, y0 + 86, "12 月 24 日", 12.5, "mu")
          + f'<path d="M184 {y0+22}v74M352 {y0+22}v74" stroke="#26302c"/>'
          + f'<rect x="202" y="{y0+26}" width="38" height="38" rx="9" fill="{ACC2}"/><circle cx="221" cy="{y0+45}" r="7" fill="{BG}"/>'
          + t(252, y0 + 42, "音樂", 14) + eq(252, y0 + 64, 13, 8)
          + f'<rect x="202" y="{y0+84}" width="132" height="4" rx="2" fill="#26302c"/><rect class="pg" x="202" y="{y0+84}" width="132" height="4" rx="2" fill="{ACC}"/>'
          + f'<g transform="rotate(-90 418 {y0+59})"><circle cx="418" cy="{y0+59}" r="33" fill="none" stroke="#26302c" stroke-width="5"/>'
          + f'<circle class="ring" cx="418" cy="{y0+59}" r="33" fill="none" stroke="{WARM}" stroke-width="5" stroke-linecap="round" pathLength="100" stroke-dasharray="100"/></g>'
          + t(418, y0 + 64, "25:00", 14, "b", 'text-anchor="middle"'))
    defs = (f'<radialGradient id="gl" cx=".5" cy="0" r=".8"><stop stop-color="{ACC3}" stop-opacity=".75"/><stop offset="1" stop-color="{ACC3}" stop-opacity="0"/></radialGradient>')
    body = (f'<g clip-path="url(#card)"><rect x="6" y="6" width="516" height="190" fill="url(#gl)"/></g>'
            f'<rect id="cap" x="{cx-75}" y="{y0}" width="150" height="40" rx="20" fill="#050706" stroke="#2f3a36"/>'
            f'<g class="s s1">{s1}</g><g class="s s2">{s2}</g><g class="s s3">{s3}</g><g class="s s4">{s4}</g>'
            + title(32, 222, "Ovelo", 38)
            + t(33, 248, "Windows 頂端的動態膠囊，閒置只吃約 10 MB 記憶體", 14.5, "mu")
            + chips(32, 262, ["Rust", "Direct2D", "DirectComposition"]))
    card("ovelo", W, H, body, css, defs, "Ovelo:Windows 頂端的動態膠囊", beam=True)


# ---------- Navetta：推一個 tag，三艘接駁船送到三個平台 ----------
def navetta():
    W, H = 352, 310
    ends = [(240, 52), (240, 105), (240, 158)]
    paths = [f"M118 105C176 105 176 {y} {x-6} {y}" for x, y in ends]
    css = f"""
.tag{{animation:tag 6s ease-in-out infinite}}@keyframes tag{{0%,100%{{transform:scale(1)}}4%{{transform:scale(.93)}}9%{{transform:scale(1.05)}}14%{{transform:scale(1)}}}}
.boat{{offset-rotate:auto;opacity:0;animation:sail 6s cubic-bezier(.5,0,.3,1) infinite}}
@keyframes sail{{0%,8%{{offset-distance:0%;opacity:0}}13%{{opacity:1}}42%{{offset-distance:96%;opacity:1}}46%,100%{{offset-distance:100%;opacity:0}}}}
.wake{{stroke-dasharray:100;animation:wake 6s cubic-bezier(.5,0,.3,1) infinite}}
@keyframes wake{{0%,8%{{stroke-dashoffset:100;opacity:1}}44%{{stroke-dashoffset:0;opacity:1}}85%{{stroke-dashoffset:0;opacity:1}}95%,100%{{stroke-dashoffset:0;opacity:0}}}}
.lit{{animation:lit 6s ease-out infinite}}@keyframes lit{{0%,42%{{opacity:0;transform:scale(.4)}}48%{{opacity:1;transform:scale(1.15)}}52%,88%{{opacity:1;transform:scale(1)}}95%,100%{{opacity:0;transform:scale(1)}}}}
"""
    ic = [lambda x, y: f'<rect x="{x}" y="{y-14}" width="17" height="28" rx="4.5"/><path d="M{x+6} {y-10}h5"/>',
          lambda x, y: f'<rect x="{x}" y="{y-14}" width="17" height="28" rx="3"/><path d="M{x+5.5} {y+10}h6"/>',
          lambda x, y: f'<rect x="{x-4}" y="{y-11}" width="26" height="21" rx="4"/><path d="M{x-4} {y-4.5}h26"/>']
    g = ""
    for i, ((x, y), p, n) in enumerate(zip(ends, paths, ("iOS", "Android", "Web"))):
        dl = f'style="animation-delay:{i*.28:.2f}s"'
        g += (f'<path d="{p}" fill="none" stroke="{LINE}" stroke-width="1.6"/>'
              f'<path class="wake" d="{p}" fill="none" stroke="{ACC2}" stroke-width="1.6" pathLength="100" {dl}/>'
              f'<path class="boat" d="M-9-5H4L11 0 4 5H-9L-6 0Z" fill="{ACC}" style="offset-path:path(\'{p}\');animation-delay:{i*.28:.2f}s"/>'
              f'<g fill="{BG}" stroke="{MUTED}" stroke-width="1.6" stroke-linecap="round">{ic[i](x,y)}</g>'
              f'<g class="lit o" {dl}><circle cx="{x+17}" cy="{y+11}" r="7" fill="{ACC}" stroke="{BG}" stroke-width="2"/><path d="M{x+14} {y+11.2}l2.1 2.1 3.9-4.2" fill="none" stroke="{BG}" stroke-width="1.7" stroke-linecap="round"/></g>'
              + t(x + 32, y + 4.5, n, 12, "m mu"))
    body = (g + f'<g class="tag o"><rect x="30" y="88" width="88" height="34" rx="17" fill="{PANEL}" stroke="{ACC2}"/>'
            f'<circle cx="47" cy="105" r="3.5" fill="{ACC}"/>{t(58, 109.5, "v1.0.0", 13, "m")}</g>'
            + title(30, 222, "Navetta", 32)
            + t(31, 248, "推一個 tag，App 就送到手機上", 14.5, "mu") + chips(30, 262, ["Rust", "Dart", "Actions"]))
    card("navetta", W, H, body, css, label="Navetta：推一個 tag，三平台一次發布")


# ---------- SchemaLens:AI 游標在畫布上加欄位、接關聯 ----------
def schemalens():
    W, H = 352, 310
    css = f"""
.fl{{stroke-dasharray:4 5;animation:fl 1.1s linear infinite}}@keyframes fl{{to{{stroke-dashoffset:-9}}}}
.cur{{animation:cur 9s cubic-bezier(.6,0,.2,1) infinite}}
@keyframes cur{{0%,8%{{transform:translate(-20px,-138px)}}24%,36%{{transform:none}}48%,66%{{transform:translate(-112px,-29px)}}85%,100%{{transform:translate(-20px,-138px)}}}}
.box{{animation:box 9s cubic-bezier(.3,1.3,.4,1) infinite}}@keyframes box{{0%,26%{{height:65px}}31%,92%{{height:86px}}97%,100%{{height:65px}}}}
.row{{animation:row 9s ease-out infinite}}@keyframes row{{0%,29%{{opacity:0}}34%,91%{{opacity:1}}94%,100%{{opacity:0}}}}
.rel{{stroke-dasharray:100;animation:rel 9s cubic-bezier(.6,0,.2,1) infinite}}@keyframes rel{{0%,36%{{stroke-dashoffset:100;opacity:1}}49%,90%{{stroke-dashoffset:0;opacity:1}}94%,100%{{stroke-dashoffset:0;opacity:0}}}}
.pop{{animation:pop 9s ease-out infinite}}@keyframes pop{{0%,48%{{opacity:0;transform:scale(.6)}}52%{{opacity:.8}}62%,100%{{opacity:0;transform:scale(1.12)}}}}
"""
    def table(x, y, name, cols, h, cls=""):
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="112" height="{h}" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
             + t(x + 11, y + 16.5, name, 12, "m ac") + f'<path d="M{x} {y+24}h112" stroke="{LINE}"/>')
        for i, c in enumerate(cols):
            row = t(x + 20, y + 40 + i * 20, c, 11.5, "m mu") + f'<circle cx="{x+12}" cy="{y+36+i*20}" r="2.2" fill="{WARM if i==0 else DIM}"/>'
            s += f'<g class="row">{row}</g>' if cls and i == 2 else row
        return s
    body = (f'<path class="fl" d="M142 64C178 64 166 105 202 105" fill="none" stroke="{ACC2}" stroke-width="1.6"/>'
            f'<path class="rel" d="M202 145C166 145 178 154 142 154" fill="none" stroke="{ACC}" stroke-width="1.8" pathLength="100"/>'
            + table(30, 28, "users", ["id", "name"], 65) + table(30, 118, "shops", ["id", "title"], 65)
            + table(202, 69, "orders", ["id", "user_id", "shop_id"], 86, "box")
            + f'<rect class="pop o" x="30" y="118" width="112" height="65" rx="8" fill="none" stroke="{ACC}" stroke-width="2"/>'
            + f'<g class="cur"><path d="M262 166l4 16 4-6 7-1.500z" fill="{ACC}" stroke="{BG}"/><rect x="274" y="180" width="54" height="20" rx="6" fill="{ACC}"/>'
            + f'<text x="301" y="194" font-size="11.5" text-anchor="middle" style="fill:{BG}">Claude</text></g>'
            + title(30, 232, "SchemaLens", 28)
            + t(31, 254, "在瀏覽器畫 Schema，AI 直接改畫布", 14, "mu") + chips(30, 265, ["SvelteKit", "Yjs", "MCP"]))
    card("schemalens", W, H, body, css, label="SchemaLens：在瀏覽器畫資料庫 Schema，AI 直接改你的畫布")


# ---------- doraeyi.com：會睡著的管理員 ----------
def chibi(x, y, s=1, cls="", arm="", eyes=True):
    """Q 版管理員，原點在腳底中央。"""
    e = (f'<g class="eye"><circle cx="-4.500" cy="-26" r="1.700" fill="#26211d"/><circle cx="4.500" cy="-26" r="1.700" fill="#26211d"/></g>'
         f'<path class="lid" d="M-7-25.500q2.500 2 5 0M2-25.500q2.500 2 5 0" fill="none" stroke="#26211d" stroke-width="1.300" stroke-linecap="round" opacity="0"/>') if eyes else ""
    return (f'<g transform="translate({x} {y}) scale({s})"><g class="{cls}">'
            f'<path class="lg1" d="M-3.500-7v6" stroke="#2f3a36" stroke-width="4.500" stroke-linecap="round"/><path class="lg2" d="M3.500-7v6" stroke="#2f3a36" stroke-width="4.500" stroke-linecap="round"/>'
            f'<rect x="-8" y="-19" width="16" height="14" rx="6" fill="{ACC2}"/>{arm}'
            f'<g class="hd"><circle cx="0" cy="-27" r="11.500" fill="#f1d3b8"/>'
            f'<path d="M-12-26C-13-42 13-42 12-26C9-33 2-34-2-33C-7-32-10-30-12-26Z" fill="#3a2f2a"/>{e}</g></g></g>')


def site():
    W, H = 528, 310
    ox, oy, S = 372, 128, 31
    def P(x, y, z): return f"{ox+(x-y)*.866*S:.1f} {oy+(x+y)*.5*S-z*S:.1f}"
    def poly(pts, fill, extra=""): return f'<path d="M{"L".join(P(*p) for p in pts)}Z" fill="{fill}" {extra}/>'
    def box(x, y, z, a, b, c, top, left, right):
        return (poly([(x, y+b, z), (x+a, y+b, z), (x+a, y+b, z+c), (x, y+b, z+c)], left)
                + poly([(x+a, y, z), (x+a, y+b, z), (x+a, y+b, z+c), (x+a, y, z+c)], right)
                + poly([(x, y, z+c), (x+a, y, z+c), (x+a, y+b, z+c), (x, y+b, z+c)], top))
    css = f"""
.eye{{animation:eye 13s step-end infinite}}@keyframes eye{{0%{{opacity:1}}52%{{opacity:0}}86%{{opacity:1}}}}
.lid{{animation:lid 13s step-end infinite}}@keyframes lid{{0%{{opacity:0}}52%{{opacity:1}}86%{{opacity:0}}}}
.hd{{animation:hd 13s ease-in-out infinite;transform-origin:0 -18px}}@keyframes hd{{0%,46%{{transform:none}}53%,83%{{transform:rotate(13deg) translateY(2px)}}87%{{transform:translateY(-4px)}}91%,100%{{transform:none}}}}
.night{{opacity:0;animation:night 13s ease-in-out infinite}}@keyframes night{{0%,46%{{opacity:0}}54%,82%{{opacity:.62}}88%,100%{{opacity:0}}}}
.z{{opacity:0;animation:z 13s ease-out infinite}}@keyframes z{{0%,55%{{opacity:0;transform:none}}60%{{opacity:1}}72%,100%{{opacity:0;transform:translate(16px,-30px)}}}}
.ok{{opacity:0;animation:ok 13s cubic-bezier(.3,1.500,.4,1) infinite}}@keyframes ok{{0%,86%{{opacity:0;transform:scale(.3)}}90%,97%{{opacity:1;transform:scale(1)}}100%{{opacity:0;transform:scale(1)}}}}
.ty{{animation:ty .32s ease-in-out infinite alternate}}@keyframes ty{{from{{transform:translateY(-1.500px)}}to{{transform:translateY(1.500px)}}}}
.code{{animation:code 2.400s steps(4) infinite}}@keyframes code{{to{{transform:translateY(-16px)}}}}
.star{{animation:star 2.600s ease-in-out infinite alternate}}@keyframes star{{from{{opacity:.15}}}}
"""
    f = 5
    room = (poly([(0, 0, 0), (f, 0, 0), (f, f, 0), (0, f, 0)], "#26322e")
            + "".join(f'<path d="M{P(0,i,0)}L{P(f,i,0)}" stroke="#31403b"/>' for i in range(1, f))
            + poly([(0, 0, 0), (f, 0, 0), (f, 0, 3.1), (0, 0, 3.1)], "#202b27")
            + poly([(0, 0, 0), (0, f, 0), (0, f, 3.1), (0, 0, 3.1)], "#1a2320")
            + poly([(0, f, 0), (f, f, 0), (f, f, -.3), (0, f, -.3)], "#121816")
            + poly([(f, 0, 0), (f, f, 0), (f, f, -.3), (f, 0, -.3)], "#0c100f")
            # 左牆的窗
            + poly([(0, 1.1, 1.2), (0, 3.3, 1.2), (0, 3.3, 2.5), (0, 1.1, 2.5)], "#0a1512", f'stroke="{ACC3}" stroke-width="2"')
            + "".join(f'<circle class="star" cx="{P(0,a,b).split()[0]}" cy="{P(0,a,b).split()[1]}" r="1.4" fill="{WARM}" style="animation-delay:{-i*.7}s"/>'
                      for i, (a, b) in enumerate([(1.500, 2.1), (2.1, 1.600), (2.700, 2.200), (3, 1.500)]))
            # 右牆的層架
            + box(3.1, 0, 1.900, 1.500, .35, .1, "#33403b", "#2a3531", "#232c29")
            + box(3.25, .05, 2, .22, .25, .5, ACC2, ACC2, ACC3) + box(3.55, .05, 2, .2, .25, .42, WARM, "#c99f58", "#a37f43")
            + box(3.85, .05, 2, .22, .25, .55, "#5b6b65", "#4a5853", "#3b4743"))
    desk = (box(1.0, .5, 0, .12, 1.0, .95, "#33403b", "#2a3531", "#232c29") + box(3.1, .5, 0, .12, 1.0, .95, "#33403b", "#2a3531", "#232c29")
            + box(.9, .4, .95, 2.45, 1.2, .1, "#45544e", "#36433e", "#2d3834"))
    mon = [(1.45, .7, 1.25), (2.8, .7, 1.25), (2.8, .7, 2.15), (1.45, .7, 2.15)]
    mdef = f'<clipPath id="scr"><path d="M{"L".join(P(*p) for p in mon)}Z"/></clipPath>'
    code = "".join(f'<path d="M{P(1.58+(i%4%3)*.12,.7,2.02-i*.143)}L{P(1.58+(i%4%3)*.12+[.7,.45,.85,.35][i%4],.7,2.02-i*.143)}" stroke="{[ACC,MUTED,WARM,ACC2][i%4]}" stroke-width="1.800" stroke-linecap="round"/>' for i in range(11))
    screen = (box(2.05, .6, 1.05, .2, .15, .25, "#5b6b65", "#4a5853", "#3b4743")
              + poly([(1.38, .7, 1.18), (2.87, .7, 1.18), (2.87, .7, 2.22), (1.38, .7, 2.22)], "#33403b")
              + poly(mon, "#08100d") + f'<g clip-path="url(#scr)"><g class="code">{code}</g></g>')
    cx, cy = map(float, P(2.9, 2.35, 0).split())
    arm = '<path class="ty" d="M-7-14l-6-3" stroke="#f1d3b8" stroke-width="3.600" stroke-linecap="round"/>'
    guard = chibi(cx, cy + 4, 1.25, arm=arm)
    zz = "".join(f'<text class="b z" x="{cx+16}" y="{cy-44}" font-size="{12+i*3}" style="animation-delay:{i*.7}s">z</text>' for i in range(3))
    ok = f'<g class="ok o"><circle cx="{cx}" cy="{cy-62}" r="10" fill="{ACC}"/><path d="M{cx-4.5} {cy-61.5}l3.200 3.200 5.800-6.200" fill="none" stroke="{BG}" stroke-width="2.200" stroke-linecap="round"/></g>'
    shade = poly([(0, 0, 3.1), (f, 0, 3.1), (f, 0, -.3), (f, f, -.3), (0, f, -.3), (0, f, 3.1)], "#050807", 'class="night"')
    body = (f'<g>{room}{desk}{screen}<ellipse cx="{cx}" cy="{cy+4}" rx="15" ry="5" fill="#000" opacity=".3"/>{guard}{shade}{zz}{ok}</g>'
            + title(30, 66, "doraeyi.com", 30)
            + t(31, 94, "住在 3D 房間裡的作品集", 14.5, "mu")
            + t(31, 117, "網站掛了，管理員就會睡著", 14.5, "mu")
            + chips(30, 262, ["SvelteKit", "Three.js"]))
    card("site", W, H, body, css, mdef, "doraeyi.com:3D 房間作品集，網站掛了管理員就會睡著")


# ---------- 四張小卡 ----------
def tiles():
    W, H = 220, 176
    def tile(name, title, desc, art, css, label):
        card(name, W, H, art + t(24, 126, title, 18, "b") + arrow(184, 113) + t(24, 149, desc, 13, "mu"), css, label=label)

    bars = "".join(f'<rect class="bar" x="{92+i*17}" y="{84-h}" width="9" height="{h}" rx="3" fill="{ACC if i==5 else ACC3}" style="animation-delay:{i*.12:.2f}s"/>'
                   for i, h in enumerate((18, 30, 22, 38, 28, 50)))
    tile("yiwallet", "YiWallet", "會自己記帳的 PWA",
         f'<g class="coin o"><circle cx="50" cy="60" r="22" fill="{WARM}"/><circle cx="50" cy="60" r="16.500" fill="none" stroke="#a97f36" stroke-width="1.800"/>'
         f'<rect x="44.500" y="54.500" width="11" height="11" rx="1.500" fill="{BG}" stroke="#a97f36" stroke-width="1.800"/></g>{bars}',
         """.coin{animation:coin 4s cubic-bezier(.5,0,.3,1) infinite}@keyframes coin{0%,45%{transform:none}60%{transform:translateY(-14px) scaleX(.05)}72%{transform:translateY(-14px) scaleX(-1)}84%{transform:translateY(-6px) scaleX(-.05)}100%{transform:none}}
.bar{transform-box:fill-box;transform-origin:50% 100%;animation:bar 4s cubic-bezier(.3,1.300,.4,1) infinite}@keyframes bar{0%,40%{transform:none}52%{transform:scaleY(.25)}76%,100%{transform:none}}""",
         "YiWallet：會自己記帳的 PWA")

    cells = ""
    for r in range(4):
        for c in range(7):
            on = (r * 7 + c) in (1, 3, 4, 8, 11, 12, 15, 17, 20, 23, 26)
            x, y = 24 + c * 25, 28 + r * 16
            cells += f'<rect x="{x}" y="{y}" width="20" height="11" rx="3.500" fill="{PANEL}" stroke="{LINE}"/>'
            if on:
                cells += f'<rect class="cel o" x="{x}" y="{y}" width="20" height="11" rx="3.500" fill="{ACC if (r+c)%3 else WARM}" style="animation-delay:{c*.2:.1f}s"/>'
    tile("campuslife", "CampusLife", "拍張照就匯入班表",
         cells + f'<g class="scan"><path d="M24 22v74" stroke="{ACC}" stroke-width="2" stroke-linecap="round"/><path d="M24 22v74h-20v-74z" fill="{ACC}" opacity=".12"/></g>',
         """.scan{opacity:0;animation:scan 5s linear infinite}@keyframes scan{0%{transform:none;opacity:0}4%{opacity:1}28%{transform:translateX(170px);opacity:1}32%,100%{transform:translateX(172px);opacity:0}}
.cel{animation:cel 5s cubic-bezier(.3,1.500,.4,1) infinite}@keyframes cel{0%,3%{opacity:0;transform:scale(.3)}10%,78%{opacity:1;transform:none}84%,100%{opacity:0;transform:none}}""",
         "CampusLife：拍照匯入班表的 App")

    doc = "".join(f'<path d="M62 {40+i*13}h{w}" stroke="{c}" stroke-width="4" stroke-linecap="round"/>' for i, (w, c) in enumerate([(70, MUTED), (94, LINE), (82, LINE), (52, LINE)]))
    hot = "".join(f'<path d="M62 {40+i*13}h{w}" stroke="{c}" stroke-width="5" stroke-linecap="round"/>' for i, (w, c) in enumerate([(70, TEXT), (94, ACC), (82, WARM), (52, ACC)]))
    tile("blog", "偵探手記", "文章是案件，作品是證物",
         f'<rect x="46" y="24" width="128" height="72" rx="8" fill="{PANEL}" stroke="{LINE}"/>{doc}'
         f'<clipPath id="len"><circle class="mv" cx="76" cy="46" r="17"/></clipPath><g clip-path="url(#len)"><rect x="46" y="24" width="128" height="72" fill="#22302b"/>{hot}</g>'
         f'<g class="mv"><circle cx="76" cy="46" r="17" fill="none" stroke="{TEXT}" stroke-width="3"/><path d="M88.500 58.500l11 11" stroke="{TEXT}" stroke-width="5" stroke-linecap="round"/></g>',
         ".mv{animation:mv 7s ease-in-out infinite}@keyframes mv{0%,100%{transform:none}25%{transform:translate(62px,4px)}50%{transform:translate(48px,28px)}75%{transform:translate(4px,26px)}}",
         "偵探手記：我的部落格")

    rings = "".join(f'<circle class="rp o" cx="110" cy="66" r="36" fill="none" stroke="{ACC}" stroke-width="1.600" style="animation-delay:{i*1.2:.1f}s"/>' for i in range(3))
    tile("punch", "曾記打卡", "走進店裡，一鍵打卡",
         f'<circle cx="110" cy="66" r="36" fill="{ACC3}" opacity=".35"/><circle cx="110" cy="66" r="36" fill="none" stroke="{ACC2}" stroke-dasharray="4 5"/>{rings}'
         f'<g class="pin"><path d="M110 78c-8-9-12-14-12-20a12 12 0 0 1 24 0c0 6-4 11-12 20z" fill="{ACC}"/><path d="M105 58l3.700 3.700 6.600-7" fill="none" stroke="{BG}" stroke-width="2.600" stroke-linecap="round" stroke-linejoin="round"/></g>',
         """.rp{animation:rp 3.600s ease-out infinite}@keyframes rp{0%{transform:scale(.2);opacity:.9}100%{transform:scale(1.150);opacity:0}}
.pin{animation:pin 3.600s cubic-bezier(.3,1.600,.4,1) infinite}@keyframes pin{0%,100%{transform:none}8%{transform:translateY(-9px)}18%{transform:none}}""",
         "曾記打卡：員工打卡系統")


# ---------- 提交果園：一天一棵樹，管理員走過去澆水 ----------
def orchard(days):
    W, H, T = 880, 336, 30
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = first.isoweekday() % 7
    grid = {}
    for d in days:
        n = (datetime.date.fromisoformat(d["date"]) - first).days + lead
        grid[(n // 7, n % 7)] = d["level"]
    weeks = max(w for w, _ in grid) + 1
    step = 744 / 52
    def pos(w, d): return 36 + w * step + d * 7, 146 + d * 17.5
    css = f"""
.k{{transform:translateX(330px);animation:walk {T}s linear infinite}}@keyframes walk{{0%{{transform:translateX(-60px)}}92%,100%{{transform:translateX(900px)}}}}
.t{{transform-origin:0 0;animation:grow {T}s linear infinite}}
@keyframes grow{{0%{{transform:none}}.6%{{transform:scale(1.35,.6)}}1.700%{{transform:scale(.78,1.5)}}2.900%{{transform:scale(1.14,.88)}}4%{{transform:scale(.96,1.05)}}5.200%,100%{{transform:none}}}}
.g{{opacity:0;animation:glow {T}s linear infinite}}@keyframes glow{{0%{{opacity:0}}1%{{opacity:1}}7%,100%{{opacity:0}}}}
.bob{{animation:bob .32s ease-in-out infinite alternate}}@keyframes bob{{to{{transform:translateY(-2.200px)}}}}
.lg1{{animation:lg .32s ease-in-out infinite alternate}}.lg2{{animation:lg .32s ease-in-out -.32s infinite alternate-reverse}}@keyframes lg{{from{{transform:translateX(-2px)}}to{{transform:translate(2px,-2px)}}}}
.dr{{animation:dr .7s ease-in infinite}}@keyframes dr{{0%{{transform:none;opacity:1}}100%{{transform:translate(9px,20px);opacity:0}}}}
"""
    canopy = {1: (6, 11, "#2f7d62"), 2: (7.4, 16, "#46a582"), 3: (8.8, 21, "#63cba3"), 4: (10.5, 28, ACC)}
    defs = '<g id="t0"><path d="M-2 0l-1-3M0 0v-3.500M2 0l1-3" stroke="#2c3b35" stroke-width="1" stroke-linecap="round"/></g>'
    for lv, (r, h, col) in canopy.items():
        fruit = "" if lv < 3 else f'<circle cx="-{r*.35:.1f}" cy="-{h-1}" r="1.500" fill="{WARM}"/><circle cx="{r*.45:.1f}" cy="-{h+3}" r="1.500" fill="{WARM}"/>'
        defs += (f'<g id="t{lv}"><path d="M0 0v-{h-2}" stroke="#7a6248" stroke-width="{1.4+lv*.3:.1f}" stroke-linecap="round"/>'
                 f'<circle cy="-{h}" r="{r}" fill="{col}"/><circle cx="-{r*.3:.1f}" cy="-{h+r*.35:.1f}" r="{r*.5:.1f}" fill="#fff" opacity=".13"/>{fruit}</g>')
    trees = ""
    for d in range(7):
        for w in range(weeks):
            if (w, d) not in grid:
                continue
            lv = grid[(w, d)]
            x, y = pos(w, d)
            trees += f'<path d="M{x-6:.0f} {y+3:.0f}l-2.500-5.500h11l2.500 5.500z" fill="#161e1b"/>'
            if not lv:
                trees += f'<use href="#t0" x="{x:.0f}" y="{y:.0f}"/>'
                continue
            delay = (x + 60 + 14) / 960 * .92 * T + d * .05   # 水滴碰到那一欄的時間
            st = f'style="animation-delay:{delay - T:.2f}s"'
            trees += (f'<g transform="translate({x:.0f} {y:.0f})"><ellipse class="g" rx="11" ry="4" fill="{ACC2}" {st}/>'
                      f'<g class="t" {st}><use href="#t{lv}"/></g></g>')
    lv = [d["level"] > 0 for d in days]
    best = run = 0
    for a in lv:
        run = run + 1 if a else 0
        best = max(best, run)
    cur = 0
    for a in reversed(lv if lv[-1] else lv[:-1]):   # 今天還沒提交不算中斷
        if not a:
            break
        cur += 1
    by = [0] * 7
    for d, a in zip(days, lv):
        by[datetime.date.fromisoformat(d["date"]).isoweekday() % 7] += a
    stats = [(str(sum(lv)), "天有提交"), (str(cur), "天連續中"), (str(best), "天最長連續"), ("週" + "日一二三四五六"[by.index(max(by))], "最常寫程式")]
    head = t(32, 48, "提交果園", 21, "b") + t(32, 72, "過去一年，一天一棵樹", 13, "mu")
    x = 410
    for v, l in stats:
        head += t(x, 56, v, 30, "b") + t(x, 77, l, 12.5, "mu")
        x += 120
    can = (f'<g><path d="M7-15l6-2" stroke="#f1d3b8" stroke-width="3.600" stroke-linecap="round"/><path d="M12-20h9v8h-9zM21-14l7-5" fill="{WARM}" stroke="{WARM}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
           + "".join(f'<circle class="dr" cx="29" cy="-18" r="1.500" fill="#9fd8f5" style="animation-delay:{-i*.23:.2f}s"/>' for i in range(3)) + '</g>')
    ground = f'<path d="M20 306H860" stroke="{LINE}" stroke-dasharray="2 6" stroke-linecap="round"/>'
    walker = f'<g clip-path="url(#card)"><g class="k">{chibi(0, 306, 1.1, "bob", can)}</g></g>'
    card("orchard", W, H, head + trees + ground + walker, css, defs, f"提交果園：過去一年有 {sum(lv)} 天提交，最長連續 {best} 天")


# ---------- 語言比例、近 16 週 ----------
def languages(langs):
    W, H = 440, 196
    items = sorted(langs.items(), key=lambda kv: -kv[1])
    total = sum(langs.values())
    top = items[:5]
    rest = total - sum(v for _, v in top)
    if rest:
        top.append(("其他", rest))
    css = """.seg{transform-box:fill-box;transform-origin:0 50%;animation:seg 1.200s cubic-bezier(.2,.9,.2,1) both}@keyframes seg{from{transform:scaleX(0)}}
.gl{animation:gl 5s ease-in-out infinite}@keyframes gl{0%{transform:translateX(-90px)}55%,100%{transform:translateX(480px)}}"""
    x, segs, leg = 30, "", ""
    for i, (n, v) in enumerate(top):
        w = v / total * 380
        col = LANG_COLOR.get(n, "#4d5953")
        segs += f'<rect class="seg" x="{x:.1f}" y="66" width="{max(w-2,1):.1f}" height="14" fill="{col}" style="animation-delay:{i*.12:.2f}s"/>'
        x += w
        cx, cy = 30 + (i % 3) * 130, 118 + (i // 3) * 36
        leg += f'<circle cx="{cx+4}" cy="{cy-4.500}" r="4" fill="{col}"/>' + t(cx + 15, cy, n, 13.5) + t(cx + 15, cy + 16, f"{v/total*100:.0f}%", 12, "m di")
    defs = ('<clipPath id="br"><rect x="30" y="66" width="379" height="14" rx="7"/></clipPath>'
            '<linearGradient id="g"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    body = t(30, 45, "常用語言", 17, "b") + f'<g clip-path="url(#br)">{segs}<rect class="gl" x="0" y="66" width="80" height="14" fill="url(#g)"/></g>' + leg
    card("languages", W, H, body, css, defs, "常用語言:" + "、".join(n for n, _ in top))


def weekly(days):
    W, H = 440, 196
    chunks = [days[max(0, len(days) - 7 * (i + 1)):len(days) - 7 * i] for i in range(16)][::-1]
    vals = [sum(d["level"] > 0 for d in c) for c in chunks]
    css = """.w{animation:w 5s ease-in-out infinite}@keyframes w{0%,30%,100%{transform:none;opacity:1}12%{transform:translateY(-7px);opacity:.75}}"""
    body = t(30, 45, "最近 16 週", 17, "b") + t(410, 45, "每週提交天數", 13, "mu", 'text-anchor="end"')
    for i, v in enumerate(vals):
        x = 30 + i * 24.2
        for k in range(7):
            y = 160 - k * 14.5
            col = (ACC if i == 15 else ACC2) if k < v else PANEL
            cls = f'class="w" style="animation-delay:{i*.12+k*.05-5:.2f}s"' if k < v else ""
            body += f'<rect {cls} x="{x:.1f}" y="{y}" width="17" height="10" rx="3.500" fill="{col}"/>'
    card("weekly", W, H, body, css, label="最近 16 週每週提交天數:" + "、".join(map(str, vals)))


# ---------- 技術跑馬燈 ----------
def stack():
    W, H = 880, 92
    x, row = 0, ""
    for name, path in ICONS.items():
        row += f'<path transform="translate({x} 34)" d="{path}" fill="{MUTED}"/>' + t(x + 34, 52, name, 16)
        x += 34 + sum(5 if c in "il.t " else 9.3 for c in name) + 40
    x = round(x)
    css = f".mq{{animation:mq 42s linear infinite}}@keyframes mq{{to{{transform:translateX(-{x}px)}}}}"
    defs = (f'<linearGradient id="fd"><stop stop-color="{BG}"/><stop offset=".12" stop-color="{BG}" stop-opacity="0"/><stop offset=".88" stop-color="{BG}" stop-opacity="0"/><stop offset="1" stop-color="{BG}"/></linearGradient>')
    body = (f'<g clip-path="url(#card)"><g class="mq"><g id="rw" transform="translate(24 0)">{row}</g><use href="#rw" x="{x}"/></g>'
            f'<rect x="7" y="7" width="866" height="78" rx="21" fill="url(#fd)"/></g>')
    card("stack", W, H, body, css, defs, "技術:" + "、".join(ICONS))


# ---------- 資料 ----------
def fetch():
    q = """query($u:String!){user(login:$u){
      contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionLevel}}}}
      repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{languages(first:20){edges{size node{name}}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q, "variables": {"u": USER}}).encode(),
                                 {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if res.get("errors") or not res.get("data", {}).get("user"):
        sys.exit(f"GitHub API 錯誤:{res.get('errors') or res}")
    u = res["data"]["user"]
    lv = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    days = [{"date": d["date"], "level": lv[d["contributionLevel"]]}
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    DATA.write_text(json.dumps({"days": days, "languages": langs}))


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch()
    data = json.loads(DATA.read_text())
    hero(); ovelo(); navetta(); schemalens(); site(); tiles()
    orchard(data["days"]); languages(data["languages"]); weekly(data["days"]); stack()
    for p in sorted(OUT.glob("*.svg")):
        print(f"{p.name:18}{p.stat().st_size/1024:7.1f} KB")
