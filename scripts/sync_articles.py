import json,re,sys,os
from pathlib import Path
from urllib.parse import urljoin,urlparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor,as_completed
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1];SITE=ROOT/"data/site.json";OUT=ROOT/"data/articles.json"
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (compatible; HoaCuaDangBot/1.0)","Accept-Language":"vi-VN,vi;q=0.9"})
def load(p,d):
 try:return json.loads(p.read_text(encoding="utf-8"))
 except (OSError,json.JSONDecodeError):return d
def clean(x):return re.sub(r"\s+"," ",x or "").strip()
def absolute(h,b):
 u=urljoin(b,h or "");p=urlparse(u)
 return u.split("#")[0].split("?")[0] if p.scheme in ("http","https") and p.netloc.lower() in ("baothanhhoa.vn","www.baothanhhoa.vn") else ""
def get_links(url):
 found={};seen=set();queue=[url]
 while queue and len(seen)<40:
  page=queue.pop(0)
  if page in seen:continue
  seen.add(page);r=S.get(page,timeout=30);r.raise_for_status();s=BeautifulSoup(r.text,"html.parser")
  for a in s.select("a[href]"):
   u=absolute(a.get("href"),page);t=clean(a.get_text(" ",strip=True) or a.get("title",""))
   if u.endswith(".htm") and len(t)>=12:found.setdefault(u,t)
  for a in s.select('a[rel="next"],.pagination a[href],a[href*="page="]'):
   u=urljoin(page,a.get("href",""))
   if urlparse(u).netloc.endswith("baothanhhoa.vn") and u not in seen and u not in queue:queue.append(u)
  if len(seen)==1 and not found:raise RuntimeError("Không tìm thấy bài viết trên trang chuyên mục.")
 return found
def metadata(item):
 url,fallback=item
 try:
  r=S.get(url,timeout=25);r.raise_for_status();s=BeautifulSoup(r.text,"html.parser")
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
  return {"title":title,"url":url,"source":"Báo Thanh Hóa","date":date,"image":urljoin(url,image) if image else "","visible":True,"pinned":False,"order":100}
 except Exception as e:print("Lỗi:",url,e,file=sys.stderr);return None
def main():
 c=load(SITE,{}).get("articles",{})
 if c.get("autoUpdate",True) is False and os.getenv("GITHUB_EVENT_NAME")!="workflow_dispatch":print("Đồng bộ tự động đang tắt.");return
 topic=c.get("sourceUrl","")
 if not topic.startswith("https://baothanhhoa.vn/topic/"):raise RuntimeError("URL nguồn không hợp lệ.")
 old=load(OUT,[]);oldmap={x.get("url"):x for x in old if isinstance(x,dict)}
 links=get_links(topic);print("Liên kết tìm thấy:",len(links));results=[]
 with ThreadPoolExecutor(max_workers=6) as pool:
  for f in as_completed([pool.submit(metadata,x) for x in links.items()]):
   x=f.result()
   if x:
    prev=oldmap.get(x["url"],{})
    for k in ("visible","pinned","order"):
     if k in prev:x[k]=prev[k]
    results.append(x)
 if not results:raise RuntimeError("Không xác minh được bài viết nào; giữ nguyên dữ liệu cũ.")
 known={x["url"] for x in results};results.extend(x for x in old if isinstance(x,dict) and x.get("url") not in known)
 results.sort(key=lambda x:x.get("date") or "",reverse=True)
 OUT.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");print("Đã ghi",len(results),"bài.")
if __name__=="__main__":main()
