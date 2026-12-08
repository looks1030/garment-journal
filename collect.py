import json,re,datetime,urllib.request,urllib.parse,urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).parent
SOURCES=[('OLD JOE','https://oldjoe.jp/'),('PORTER CLASSIC','https://porterclassic.com/'),('BUZZ Rickson’s','https://www.buzzricksons.jp/'),('Drake’s','https://www.drakes.com/'),('Generique','https://generique.co.kr/'),('ANATOMICA','https://anatomica.jp/'),("BRYCELAND'S",'https://www.brycelandsco.com/')]
if (ROOT/'brands.json').exists(): SOURCES=json.loads((ROOT/'brands.json').read_text())
patterns=[('인스타그램',r'instagram\.com/'),('세일',r'\bsale\b|セール|세일'),('발매 일정',r'coming soon|発売|발매|予約'),('룩북',r'lookbook|catalogue|룩북|コレクション|/collections/'),('신상품·입고',r'new.arrival|new.in|restock|新着|新入荷|再入荷|신상품|재입고|/products?/')]
class Page(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.a=None;self.s=None;self.scripts=[];self.meta={}
 def handle_starttag(self,t,attrs):
  d=dict(attrs)
  if t=='a':self.a=[d.get('href',''),d.get('aria-label') or d.get('title') or '']
  if t=='img' and self.a is not None and not self.a[1]:self.a[1]=d.get('alt','')
  if t=='meta':self.meta[d.get('property',d.get('name',''))]=d.get('content','')
  if t=='script' and d.get('type')=='application/ld+json':self.s=''
 def handle_data(self,s):
  if self.a is not None:self.a[1]+=s
  if self.s is not None:self.s+=s
 def handle_endtag(self,t):
  if t=='a' and self.a is not None:self.links.append(self.a);self.a=None
  if t=='script' and self.s is not None:
   try:self.scripts.append(json.loads(self.s))
   except ValueError:pass
   self.s=None
robots={}
def fetch(url):
 u=urllib.parse.urlsplit(url);origin=u.scheme+'://'+u.netloc
 if origin not in robots:
  rp=urllib.robotparser.RobotFileParser(origin+'/robots.txt');rp.read();robots[origin]=rp
 if not robots[origin].can_fetch('GarmentJournal',url):raise ValueError('robots')
 p=Page()
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GarmentJournal/2.0'}),timeout=12) as r:p.feed(r.read(2500000).decode('utf-8','replace'))
 return p
def nodes(x):
 if isinstance(x,dict):
  yield x
  for v in x.values():yield from nodes(v)
 elif isinstance(x,list):
  for v in x:yield from nodes(v)
def detail(p,url):
 out={}
 if p.meta.get('og:image'):out['image']=urllib.parse.urljoin(url,p.meta['og:image'])
 for n in nodes(p.scripts):
  if 'Product' not in ([n.get('@type')] if isinstance(n.get('@type'),str) else n.get('@type') or []):continue
  out['product']=True
  if n.get('name'):out['title']=str(n['name'])
  im=n.get('image');im=im[0] if isinstance(im,list) and im else im
  if isinstance(im,dict):im=im.get('url')
  if isinstance(im,str):out['image']=urllib.parse.urljoin(url,im)
  offers=n.get('offers',{});offers=offers[0] if isinstance(offers,list) and offers else offers
  if isinstance(offers,dict):
   if offers.get('price') is not None and offers.get('priceCurrency'):out.update(price=str(offers['price']),currency=offers['priceCurrency'])
   if offers.get('availability'):out['availability']=str(offers['availability']).split('/')[-1]
  break
 return out
p=ROOT/'feed.json';old=json.loads(p.read_text()) if p.exists() else {'items':[]};prior={(x['brand'],x['url']):x for x in old['items']};items=[];status=[];now=datetime.datetime.now(datetime.timezone.utc).isoformat()
for brand,url in SOURCES:
 found={};errors=0; allowed={urllib.parse.urlsplit(url).netloc}; seeds=[url]
 if brand=='OLD JOE':seeds.append('https://korea.oldjoe.jp/')
 if brand=='ANATOMICA':seeds.append('https://anatomica.jp/');
 allowed.update(urllib.parse.urlsplit(z).netloc for z in seeds)
 try:
  queue=[]
  def scan(page,base):
   for href,title in page.links:
    dest=urllib.parse.urljoin(base,href).split('#')[0];u=urllib.parse.urlsplit(dest);title=' '.join(title.split())
    if u.scheme not in ('http','https') or dest in found:continue
    if u.netloc not in allowed and not (u.hostname or '').endswith('.instagram.com') and u.hostname!='instagram.com':continue
    if not title and re.search(r'/products?/[^/]+',u.path):title=urllib.parse.unquote(u.path.rstrip('/').split('/')[-1]).replace('-',' ')
    for typ,pat in patterns:
     if re.search(pat,title+' '+dest,re.I) and (title or typ=='인스타그램'):
      found[dest]=dict(brand=brand,type=typ,title=title or '공식 Instagram',url=dest,note='공식 사이트 링크 · 실제 발매일 미확인');break
  for seed in dict.fromkeys(seeds):
   try:scan(fetch(seed),seed)
   except Exception:errors+=1
  for dest,x in list(found.items()):
   if len(queue)>=6:break
   if x['type'] in ('신상품·입고','룩북','세일') and urllib.parse.urlsplit(dest).netloc in allowed and '/products/' not in dest:queue.append(dest)
  for dest in queue:
   try:scan(fetch(dest),dest)
   except Exception:errors+=1
  candidates=sorted(found.values(),key=lambda x:('/products/' not in x['url'],x['type']!='룩북'))[:45]
  for i,x in enumerate(candidates):
   prev=prior.get((brand,x['url']),{});x['first_seen']=prev.get('first_seen',old.get('updated',now) if prev else now)
   if i<30 and x['type']!='인스타그램' and urllib.parse.urlsplit(x['url']).netloc in allowed:
    try:
     x.update(detail(fetch(x['url']),x['url']))
     if x.get('product'):x['type']='신상품·입고';x['note']='상품 구조화 데이터 · 옵션별 가격/재고는 원문 확인'
     if x.get('currency')==prev.get('currency') and x.get('price') and prev.get('price'):
      if float(x['price'])<float(prev['price']):x['event']='가격 인하';x['previous_price']=prev['price']
     if x.get('availability')=='InStock' and prev.get('availability')=='OutOfStock':x['event']='재입고'
    except Exception:errors+=1
   items.append(x)
  if not candidates:
   items.extend(dict(x,note='이전 수집 정보 · 현재 미확인') for x in old['items'] if x['brand']==brand)
  status.append(f'{brand}: {len(candidates)}개 / 상품 확인 {sum(bool(x.get("product")) for x in candidates)}개 / 수집 오류 {errors}')
 except Exception as e:
  status.append(f'{brand}: 수집 실패 ({type(e).__name__})');items.extend(dict(x,note='이전 수집 정보 · 현재 미확인') for x in old['items'] if x['brand']==brand)
p.write_text(json.dumps(dict(updated=now,status=status,items=items),ensure_ascii=False,indent=2))
