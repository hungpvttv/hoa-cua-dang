import json,re,sys,os,hashlib,mimetypes
from pathlib import Path
from urllib.parse import urljoin,urlparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor,as_completed
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"data/site.json"
OUT=ROOT/"data/articles.json"
IMAGE_DIR=ROOT/"assets/articles"
S=requests.Session()
S.headers.update({
    "User-Agent":"Mozilla/5.0 (compatible; HoaCuaDangBot/1.0)",
    "Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language":"vi-VN,vi;q=0.9,en;q=0.8",
})
# The source occasionally resets TLS connections from GitHub-hosted runners.
# Retry transient connection errors and common rate/server responses.
RETRY_POLICY=Retry(
    total=6,
    connect=6,
    read=4,
    status=4,
    backoff_factor=2,
    status_forcelist=(429,500,502,503,504),
    allowed_methods=frozenset(["GET","HEAD"]),
    respect_retry_after_header=True,
)
ADAPTER=HTTPAdapter(max_retries=RETRY_POLICY,pool_connections=10,pool_maxsize=10)
S.mount("https://",ADAPTER)
S.mount("http://",ADAPTER)

def load(p,d):
    try:return json.loads(p.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError):return d

def clean(x):
    return re.sub(r"\s+"," ",x or "").strip()

def absolute(h,b):
    u=urljoin(b,h or "")
    p=urlparse(u)
    return u.split("#")[0].split("?")[0] if p.scheme in ("http","https") and p.netloc.lower() in ("baothanhhoa.vn","www.baothanhhoa.vn") else ""

def local_image(image_url,article_url=""):
    if not image_url:return ""
    if image_url.startswith("assets/articles/"):
        return image_url if (ROOT/image_url).is_file() else ""
    p=urlparse(image_url)
    if p.scheme not in ("http","https"):return ""
    key=hashlib.sha256(image_url.encode("utf-8")).hexdigest()[:20]
    IMAGE_DIR.mkdir(parents=True,exist_ok=True)
    # Reuse an already downloaded copy; avoid downloading the same image every five minutes.
    for ext in (".webp",".jpg",".jpeg",".png",".gif",".avif"):
        candidate=IMAGE_DIR/(key+ext)
        if candidate.is_file() and candidate.stat().st_size>500:return "assets/articles/"+candidate.name
    try:
        headers={"Referer":article_url or "https://baothanhhoa.vn/","Accept":"image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8"}
        r=S.get(image_url,headers=headers,timeout=25,stream=True)
        r.raise_for_status()
        mime=r.headers.get("Content-Type","").split(";")[0].lower()
        ext={"image/webp":".webp","image/jpeg":".jpg","image/png":".png","image/gif":".gif","image/avif":".avif"}.get(mime)
        if not ext:
            ext=Path(urlparse(image_url).path).suffix.lower()
            if ext not in (".webp",".jpg",".jpeg",".png",".gif",".avif"):return ""
        target=IMAGE_DIR/(key+ext)
        total=0
        with target.open("wb") as f:
            for chunk in r.iter_content(64*1024):
                if not chunk:continue
                total+=len(chunk)
                if total>8*1024*1024:
                    f.close()
                    target.unlink(missing_ok=True)
                    return ""
                f.write(chunk)
        if total<500 or not target.is_file():
            target.unlink(missing_ok=True)
            return ""
        return "assets/articles/"+target.name
    except Exception as e:
        print("Không tải được ảnh:",image_url,e,file=sys.stderr)
        return ""

def get_links(url):
    r=S.get(url,timeout=30)
    r.raise_for_status()
    soup=BeautifulSoup(r.text,"html.parser")

    # The live topic-page DOM has two editorial areas:
    # 1) div.abf-cate: featured stories at the top of the topic page.
    # 2) div.timeline.content-col: the central article stream.
    # Sidebar widgets, ticker, banners, header/footer and recommendation blocks
    # are deliberately outside these selectors.
    selectors=("div.abf-cate article.story", "div.timeline.content-col article.story")
    found={}
    for card in soup.select(",".join(selectors)):
        link=card.select_one("a[href$='.htm'],a[href$='.html']")
        if not link:continue
        article_url=absolute(link.get("href"),url)
        if not article_url:continue
        heading=card.select_one(".story__heading, h2, h3")
        title=clean((heading or link).get_text(" ",strip=True) or link.get("title",""))
        if len(title)<12:continue
        # A story card must carry an editorial thumbnail; omit text-only widget links.
        if not card.select_one("img"):continue
        found.setdefault(article_url,title)

    if len(found)<3:
        raise RuntimeError(
            "Không tìm thấy đủ bài trong hai vùng biên tập chính (abf-cate và timeline.content-col); "
            "giữ nguyên dữ liệu cũ để tránh đồng bộ sai."
        )
    print("Đã nhận diện",len(found),"bài trong vùng bài nổi bật và danh sách chính; đã bỏ qua widget.")
    return found

def metadata(item):
    url,fallback=item
    try:
        r=S.get(url,timeout=25)
        r.raise_for_status()
        s=BeautifulSoup(r.text,"html.parser")
        def val(*q):
            for sel in q:
                n=s.select_one(sel)
                if n:
                    v=n.get("content") or n.get("datetime") or n.get_text(" ",strip=True)
                    if v:return clean(v)
            return ""
        title=val('meta[property="og:title"]','meta[name="twitter:title"]',"h1") or fallback
        image=val('meta[property="og:image"]','meta[name="twitter:image"]')
        date=val('meta[property="article:published_time"]','meta[name="pubdate"]','time[datetime]','time')
        if date:
            try:date=datetime.fromisoformat(date.replace("Z","+00:00")).strftime("%Y-%m-%d")
            except ValueError:
                m=re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})",date)
                if m:date=f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        remote=urljoin(url,image) if image else ""
        local=local_image(remote,url)
        return {"title":title,"url":url,"source":"Báo Thanh Hóa","date":date,"image":local,"visible":True,"pinned":False,"order":100}
    except Exception as e:
        print("Lỗi:",url,e,file=sys.stderr)
        return None

def main():
    c=load(SITE,{}).get("articles",{})
    if c.get("autoUpdate",True) is False and os.getenv("GITHUB_EVENT_NAME")!="workflow_dispatch":
        print("Đồng bộ tự động đang tắt.")
        return
    topic=c.get("sourceUrl","")
    if not topic.startswith("https://baothanhhoa.vn/topic/"):
        raise RuntimeError("URL nguồn không hợp lệ.")
    old=load(OUT,[])
    oldmap={x.get("url"):x for x in old if isinstance(x,dict)}
    links=get_links(topic)
    print("Liên kết tìm thấy:",len(links))
    results=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(metadata,x) for x in links.items()]
        for f in as_completed(futures):
            x=f.result()
            if x:
                prev=oldmap.get(x["url"],{})
                for k in ("visible","pinned","order"):
                    if k in prev:x[k]=prev[k]
                if not x["image"] and prev.get("image"):
                    x["image"]=local_image(prev["image"],x["url"])
                results.append(x)
    if not results:
        raise RuntimeError("Không xác minh được bài viết nào; giữ nguyên dữ liệu cũ.")
    # Chỉ giữ bài đang thực sự nằm trong danh sách chuyên trang; không nối lại
    # các bài cũ đã bị loại khỏi nguồn hoặc từng bị thu thập nhầm.
    results.sort(key=lambda x:x.get("date") or "",reverse=True)
    OUT.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Đã ghi",len(results),"bài; ảnh tải về:",sum(1 for x in results if str(x.get("image","")).startswith("assets/articles/")))

if __name__=="__main__":
    main()
