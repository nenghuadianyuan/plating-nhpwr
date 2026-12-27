# -*- coding: utf-8 -*-
"""站群通用每日发文器（放进每个站点仓库的 tools/ 下，配 site.json + topics.json 使用）

用法：
  python3 tools/daily_publish.py --count 10 [--date 2026-12-28] [--dry-run]
行为：
  1. 从 tools/topics.json 取未使用选题（用完即停，不硬凑）
  2. 生成 news/<slug>.html（复用站点 CSS 与版式类名）
  3. 把条目插入 news.html 的 <!-- NEWS_ITEMS_END --> 之前
  4. 追加 sitemap.xml；记录 tools/state.json
  5. 有 INDEXNOW_KEY 环境变量时向 IndexNow 推送新 URL
"""
import os, sys, json, re, html, datetime, hashlib, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape

def load(p, d=None):
    ap = os.path.join(ROOT, p)
    return json.load(open(ap, encoding="utf-8")) if os.path.exists(ap) else d

def save(p, o):
    json.dump(o, open(os.path.join(ROOT, p), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

NAV_HTML = '{nav}'
CHECK_VARIANTS = [
    ["输出电流实测值与设定值对照", "端子与母排温升", "冷却水温差或柜内温度", "控制参数与历史故障记录"],
    ["负载最大时的实际电流", "线路压降与母排接触电阻", "环境温度是否超出设计工况", "保护定值是否被改动"],
    ["额定点与最低负荷点的运行状态", "谐波与功率因数实测值", "绝缘与接地状态", "备件与检修窗口安排"],
]
ANGLE_ORDER = ["选型", "故障", "参数", "方案", "维护"]

TPL = """<!DOCTYPE html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}_能华机电</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{domain}/news/{slug}.html">
<meta property="og:title" content="{title}"><meta property="og:type" content="article">
<meta property="og:image" content="{domain}/assets/img/og.jpg">
<link rel="icon" href="../assets/img/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../assets/css/site.css">
<link rel="stylesheet" href="../assets/css/theme.css">
<link rel="stylesheet" href="https://miaoda.feishu.cn/fonts/css2?family=Noto+Sans+SC:wght@400;500;700;800&display=swap">
<script type="application/ld+json">{ld}</script>
</head><body>
{top}
<main class="main">
<section class="page-hero"><div class="wrap">
  <div><div class="crumb"><a href="../index.html">首页</a><span>/</span><a href="../news.html">新闻资讯</a><span>/</span><em style="font-style:normal;color:#fff">技术文章</em></div>
  <h1>{title}</h1><p>{desc}</p><div class="chips"><span>{date}</span><span>技术文章</span></div></div>
  <div class="ph-img"><img src="../assets/img/products/{img}" alt="{title}"></div>
</div></section>
<section class="article"><div class="wrap"><div class="article-grid">
  <div class="prose">
{body}
    <div class="note">本文为技术说明，参数以项目技术协议与现场实测为准。</div>
  </div>
  <aside class="aside">
    <div class="box contact-box"><h4>选型与报价</h4><p>告诉我们电流、电压与工况，工程师直接对接。</p>
      <div class="tel">{tel}</div><p style="margin-top:6px">手机/微信 {mobile}</p>
      <a class="btn" href="../contact.html">提交需求</a></div>
    <div class="box"><h4>技术资料</h4><ul>{techlinks}</ul></div>
  </aside>
</div></div></section>
</main>
{foot}
</body></html>"""

def grams(s):
    s = re.sub(r"[\s，。、；：（）()“”\"'·,.;:]", "", s).lower()
    return {s[i:i+4] for i in range(len(s) - 3)}

def jac(a, b):
    A, B = grams(a), grams(b)
    return len(A & B) / len(A | B) if A and B else 0.0

def prose(t):
    m = re.search(r'class="prose"[^>]*>(.*?)</div>', t, re.S)
    return re.sub(r"<[^>]+>", "", m.group(1) if m else t)

def existing():
    nd = os.path.join(ROOT, "news")
    if not os.path.isdir(nd):
        return []
    return [prose(open(os.path.join(nd, f), encoding="utf-8").read()) for f in os.listdir(nd) if f.endswith(".html")]

def make_article(cfg, t, date, idx):
    scene = next((i for i in cfg["industries"] if i["name"] == t["scene"]), cfg["industries"][0])
    kw, angle = t["kw"], t["angle"]
    h = int(hashlib.md5((kw + angle + date).encode()).hexdigest()[:6], 16)
    base = sum(ord(c) for c in kw) * 7 + idx * 137
    cur = 300 + base % 9000
    volt = None
    for a, b in scene.get("table", []):
        m = re.search(r"(\d+)(?:\s*[–-]\s*(\d+))?\s*V", b)
        if m:
            volt = int(m.group(2) or m.group(1))
            break
    if volt is None:
        volt = [12, 24, 48, 100, 220, 400, 600][h % 7]
    cap = int(cur * 1.15)
    title = f"{kw}：{angle}（{t['scene']}）"
    slug = f"n-{date.replace('-','')}-{idx:02d}"
    lead = f"{kw}是{t['scene']}供电环节的核心设备。本文围绕{angle}，给出判断顺序、参考参数与现场核对清单，供选型与运维参考。"
    body = [f"<p>{E(lead)}</p>", f"<h2>{E(t['scene'])}的供电特点</h2>"]
    body += [f"<p>{E(x)}</p>" for x in scene.get("intro", [scene["brief"]])]
    body.append(f"<h2>{E(angle)}的判断顺序</h2><ul>")
    body += [f"<li>{E(x)}</li>" for x in scene.get("solutions", [])[:4]]
    body.append("</ul>")
    rows = [("核算电流", f"{cur}A"), ("输出电压", f"{volt}V"), ("选型容量", f"约 {cap}A（含 15% 余量）"),
            ("典型配置", scene.get("table", [["", ""]])[0][1]), ("冷却", "水冷" if cur > 5000 else "风冷")]
    body.append(f"<h3>参考参数（{kw}工况折算）</h3><table class='tb'>")
    body += [f"<tr><th>{E(a)}</th><td>{E(b)}</td></tr>" for a, b in rows]
    body.append("</table>")
    ck = CHECK_VARIANTS[h % len(CHECK_VARIANTS)]
    body.append("<h2>现场核对清单</h2><ul>")
    body += [f"<li>{E(x)}</li>" for x in ck]
    body.append("</ul>")
    body.append(f"<div class='note'>以 {date} 的核算为例：{t['scene']}按 {cur}A / {volt}V 取值，含余量对应 {cap}A。该组数字仅用于说明计算过程，实际以技术协议为准。</div>")
    body.append(f"<p>{E(kw)}在{t['scene']}落地，取决于工况算得准不准、接口写得清不清楚、运行数据留没留下来。</p>")
    desc = f"{kw}在{t['scene']}工况下的{angle}：判断顺序、参考参数与现场核对清单。"
    return slug, title, desc, "\n".join(body), scene.get("img", cfg["hero_img"])

def main():
    a = sys.argv[1:]
    n = int(a[a.index("--count") + 1]) if "--count" in a else 10
    date = a[a.index("--date") + 1] if "--date" in a else datetime.date.today().isoformat()
    dry = "--dry-run" in a
    cfg = load("tools/site.json")
    topics = load("tools/topics.json", [])
    state = load("tools/state.json", {"used": []})
    used = set(state.get("used", []))
    pool = [t for t in topics if t["id"] not in used]
    if not pool:
        print("选题池已用完，请补充 tools/topics.json")
        return
    # 按关键词轮流取，避免同一天全是同一关键词
    groups = {}
    for t in pool:
        groups.setdefault(t["kw"], []).append(t)
    order, qs = [], list(groups.values())
    while any(qs):
        for q in qs:
            if q:
                order.append(q.pop(0))
    picked = order[:n]
    olds = existing()
    doc = open(os.path.join(ROOT, "news.html"), encoding="utf-8").read()
    lis, made = [], []
    for i, t in enumerate(picked, 1):
        slug, title, desc, body, img = make_article(cfg, t, date, i)
        text = re.sub(r"<[^>]+>", "", body)
        sim = max([jac(text, o) for o in olds] or [0])
        top = cfg["top"]  # 头部 HTML（含当前站点导航）
        foot = cfg["foot"]
        techlinks = "".join(f'<li><a href="../tech/{x["slug"]}.html">{x["title"]}</a></li>' for x in cfg["tech"])
        ld = json.dumps({"@context": "https://schema.org", "@type": "NewsArticle", "headline": title,
                         "description": desc, "datePublished": date,
                         "author": {"@type": "Organization", "name": cfg["name"]},
                         "publisher": {"@type": "Organization", "name": cfg["name"]},
                         "mainEntityOfPage": f'{cfg["domain"]}/news/{slug}.html'}, ensure_ascii=False)
        page = TPL.format(title=E(title), desc=E(desc), domain=cfg["domain"], slug=slug, date=date,
                          ld=ld, top=top, foot=foot, body=body, img=img,
                          tel=cfg["tel"], mobile=cfg["mobile"], techlinks=techlinks)
        if not dry:
            os.makedirs(os.path.join(ROOT, "news"), exist_ok=True)
            open(os.path.join(ROOT, "news", slug + ".html"), "w", encoding="utf-8").write(page)
        lis.append(f'<li><a href="news/{slug}.html"><time>{date}</time><div><h3>{E(title)}</h3><p>{E(desc)}</p></div><span class="arw">→</span></a></li>')
        made.append((slug, title))
        olds.append(text)
        used.add(t["id"])
        if sim > 0.15:
            print(f"  提示 {slug} 与既有稿相似度 {sim:.2f}")
    if not dry:
        doc = doc.replace("<!-- NEWS_ITEMS_END -->", "".join(lis) + "<!-- NEWS_ITEMS_END -->")
        open(os.path.join(ROOT, "news.html"), "w", encoding="utf-8").write(doc)
        sm = os.path.join(ROOT, "sitemap.xml")
        s = open(sm, encoding="utf-8").read()
        add = "".join(f'  <url><loc>{cfg["domain"]}/news/{x}.html</loc><lastmod>{date}</lastmod>'
                      f'<changefreq>monthly</changefreq><priority>0.6</priority></url>\n' for x, _ in made)
        open(sm, "w", encoding="utf-8").write(s.replace("</urlset>", add + "</urlset>"))
        save("tools/state.json", {"used": sorted(used), "last": date})
    print(f'[{date}] {cfg["brand"]} 生成 {len(made)} 篇' + ("（dry-run）" if dry else ""))
    for s_, t_ in made:
        print("  -", s_, t_)
    key = os.environ.get("INDEXNOW_KEY", "").strip()
    if key and not dry:
        urls = [f'{cfg["domain"]}/news/{x}.html' for x, _ in made]
        body = json.dumps({"host": cfg["domain"].replace("https://", ""), "key": key,
                           "keyLocation": f'{cfg["domain"]}/{key}.txt', "urlList": urls}).encode()
        try:
            req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                         headers={"Content-Type": "application/json"})
            print("IndexNow:", urllib.request.urlopen(req, timeout=20).status)
        except Exception as e:
            print("IndexNow 推送失败（不阻断发布）:", e)

if __name__ == "__main__":
    main()
