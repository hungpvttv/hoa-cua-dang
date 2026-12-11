import json,re
from pathlib import Path
from html import escape
from urllib.parse import urljoin
ROOT=Path(__file__).resolve().parents[1]
cfg=json.loads((ROOT/"data/site.json").read_text(encoding="utf-8"))
seo=cfg.get("seo",{})
canonical=seo.get("canonicalUrl","").strip()
if not canonical:raise SystemExit("Thiếu canonicalUrl.")
title=escape(seo.get("title",""),quote=True)
desc=escape(seo.get("description",""),quote=True)
og=escape(urljoin(canonical,seo.get("ogImage","")),quote=True)
url=escape(canonical,quote=True)
if not all((title,desc,og)):raise SystemExit("Thiếu title, description hoặc ogImage.")
tags=f"""<!-- CMS-SEO:BEGIN -->
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:locale" content="vi_VN">
<meta property="og:site_name" content="Báo và Phát thanh, Truyền hình Thanh Hóa">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{og}">
<!-- CMS-SEO:END -->"""
p=ROOT/"index.html"
html=p.read_text(encoding="utf-8")
html=re.sub(r"<!-- CMS-SEO:BEGIN -->.*?<!-- CMS-SEO:END -->","",html,flags=re.S)
for pattern in (r'<meta name="description"[^>]*>\\s*',r'<meta name="robots"[^>]*>\\s*',r'<link rel="canonical"[^>]*>\\s*',r'<meta property="og:[^"]+"[^>]*>\\s*',r'<meta name="twitter:[^"]+"[^>]*>\\s*'):
 html=re.sub(pattern,"",html)
html=re.sub(r"<title>.*?</title>",lambda _:tags,html,count=1,flags=re.S)
p.write_text(html,encoding="utf-8")
print("Đã đồng bộ metadata SEO tĩnh từ Pages CMS.")
