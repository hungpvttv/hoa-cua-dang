import json,re,sys,os,hashlib,mimetypes
from pathlib import Path
from urllib.parse import urljoin,urlparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor,as_completed
import requests
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"data/site.json"
OUT=ROOT/"data/articles.json"
IMAGE_DIR=ROOT/"assets/articles"
S=requests.Session()
S.headers.update({"User-Agent":"Mozilla/5.0 (compatible; HoaCuaDangBot/1.0)","Accept-Language":"vi-VN,vi;q=0.9"})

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

    # Widget headings explicitly identified from the supplied screenshots.
    widget_heading=re.compile(
        r"(vận hành chính quyền địa phương hai cấp|đọc nhiều nhất|"
        r"vấn đề và sự kiện|sản phẩm thương hiệu xứ thanh|báo hằng tháng)",
        re.I
    )
    excluded_class=re.compile(
        r"(header|footer|navbar|navigation|sidebar|right[-_ ]?col|"
        r"related|recommend|popular|most[-_ ]?read|hot[-_ ]?news|"
        r"advert|ads[-_ ]|banner|widget|social|breadcrumb|"
        r"weather|stock|exchange|market[-_ ]?ticker)",
        re.I
    )

    def node_text(node):
        return clean(node.get_text(" ",strip=True)) if node else ""

    def class_text(node):
        if not getattr(node,"attrs",None):return ""
        return " ".join(node.get("class",[]))+" "+str(node.get("id",""))

    def is_widget(card):
        node=card
        # A widget title is usually a sibling of its cards inside the widget wrapper.
        # Walk upward and inspect each enclosing block, stopping before the page body.
        for _ in range(10):
            if not getattr(node,"parent",None):break
            node=node.parent
            if getattr(node,"name",None) in ("body","html"):break
            cls=class_text(node)
            if excluded_class.search(cls):return True
            headings=node.find_all(["h1","h2","h3","h4","h5","strong"],recursive=True)
            for h in headings[:12]:
                if widget_heading.search(node_text(h)):return True
            # Some CMS widgets render their title as a link or plain div.
            for h in node.select(".title,.heading,.widget-title,.box-title,.block-title"):
                if widget_heading.search(node_text(h)):return True
        return False

    found={}
    for link in soup.select("a[href]"):
        href=link.get("href","")
        article_url=absolute(href,url)
        title=clean(link.get_text(" ",strip=True) or link.get("title",""))
        if not article_url or not article_url.lower().endswith((".htm",".html")) or len(title)<12:
            continue

        # Find the individual editorial card, not an arbitrary page ancestor.
        card=link
        candidate=None
        for _ in range(8):
            if not getattr(card,"parent",None):break
            card=card.parent
            if getattr(card,"name",None) in ("article","li"):
                candidate=card
                break
            cls=class_text(card)
            if re.search(r"(article[-_ ]?item|news[-_ ]?item|story[-_ ]?item|post[-_ ]?item|list[-_ ]?item)",cls,re.I):
                candidate=card
                break
        if candidate is None:
            continue
        if is_widget(candidate):
            continue
        # Main stream cards carry an editorial thumbnail. Widget links without
        # thumbnails are intentionally not collected.
        img=candidate.select_one("img")
        if not img:
            continue
        found.setdefault(article_url,title)

    if len(found)<3:
        print("DEBUG: kiểm tra cấu trúc link bài viết trên trang nguồn")
        shown=0
        for link in soup.select("a[href]"):
            au=absolute(link.get("href"),url)
            tt=clean(link.get_text(" ",strip=True) or link.get("title",""))
            if not au or not au.lower().endswith((".htm",".html")) or len(tt)<12:continue
            node=link
            chain=[]
            for _ in range(7):
                if not getattr(node,"parent",None):break
                node=node.parent
                chain.append(str(getattr(node,"name",""))+"."+class_text(node)[:120])
            print("DEBUG LINK:",tt[:100]," | "," > ".join(chain))
            shown+=1
            if shown>=35:break
        raise RuntimeError(

            "Không nhận diện đủ bài trong danh sách chính của chuyên trang sau khi loại widget; "
            "giữ nguyên dữ liệu cũ để tránh đồng bộ sai."
        )
    print("Đã nhận diện",len(found),"bài thuộc danh sách chính sau khi loại các widget.")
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
