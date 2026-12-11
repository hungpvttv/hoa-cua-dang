import json
import re
from pathlib import Path
from html import escape
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
cfg = json.loads((ROOT / "data/site.json").read_text(encoding="utf-8"))
seo = cfg.get("seo", {})
canonical = seo.get("canonicalUrl", "").strip()
title = escape(seo.get("title", "").strip(), quote=True)
description = escape(seo.get("description", "").strip(), quote=True)
og_image = escape(urljoin(canonical, seo.get("ogImage", "").strip()), quote=True)
canonical_url = escape(canonical, quote=True)

if not all((canonical, title, description, og_image)):
    raise SystemExit("Thiếu canonicalUrl, title, description hoặc ogImage trong data/site.json.")

tags = f"""<!-- CMS-SEO:BEGIN -->
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{canonical_url}">
<meta property="og:type" content="website">
<meta property="og:locale" content="vi_VN">
<meta property="og:site_name" content="Báo và Phát thanh, Truyền hình Thanh Hóa">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{canonical_url}">
<meta property="og:image" content="{og_image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{og_image}">
<!-- CMS-SEO:END -->"""

path = ROOT / "index.html"
html = path.read_text(encoding="utf-8")
html = re.sub(r"<!-- CMS-SEO:BEGIN -->.*?<!-- CMS-SEO:END -->\s*", "", html, flags=re.S)
patterns = [
    r"<title>.*?</title>\s*",
    r'<meta\s+name="description"[^>]*>\s*',
    r'<meta\s+name="robots"[^>]*>\s*',
    r'<link\s+rel="canonical"[^>]*>\s*',
    r'<meta\s+property="og:[^"]+"[^>]*>\s*',
    r'<meta\s+name="twitter:[^"]+"[^>]*>\s*',
]
for pattern in patterns:
    html = re.sub(pattern, "", html, flags=re.I | re.S)

if re.search(r"</head>", html, flags=re.I):
    html = re.sub(r"</head>", tags + "\\n</head>", html, count=1, flags=re.I)
else:
    raise SystemExit("Không tìm thấy thẻ </head> trong index.html.")

path.write_text(html, encoding="utf-8")
print("Đã đồng bộ metadata SEO tĩnh từ Pages CMS.")
