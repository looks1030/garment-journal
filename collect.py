import json,re,datetime,urllib.request,urllib.parse,urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path
SOURCES=[('OLD JOE','https://oldjoe.jp/'),('PORTER CLASSIC','https://porterclassic.com/'),('BUZZ Rickson’s','https://www.buzzricksons.jp/'),('Drake’s','https://www.drakes.com/'),('Generique','https://generique.co.kr/'),('ANATOMICA','https://anatomica.jp/'),("BRYCELAND'S",'https://www.brycelandsco.com/')]
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.href=None;self.parts=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.href=dict(attrs).get('href');self.parts=[]
 def handle_data(self,s):
  if self.href:self.parts.append(s)
 def handle_endtag(self,tag):
  if tag=='a' and self.href:self.links.append((self.href,' '.join(' '.join(self.parts).split())));self.href=None
patterns=[('인스타그램',r'instagram\.com/'),('세일',r'\bsale\b|セール|세일'),('발매 일정',r'coming soon|collection preview|発売|발매|予約'),('룩북',r'lookbook|collection|catalogue|룩북|コレクション'),('신상품·입고',r'new.arrival|new.in|restock|新着|新入荷|再入荷|신상품|재입고')]
p=Path(__file__).with_name('feed.json');old=json.loads(p.read_text());items=[];status=[]
for brand,url in SOURCES:
 try:
  rp=urllib.robotparser.RobotFileParser(urllib.parse.urljoin(url,'/robots.txt'));rp.read()
  if not rp.can_fetch('GarmentJournal',url):raise ValueError('robots 제한')
  req=urllib.request.Request(url,headers={'User-Agent':'GarmentJournal/1.0'});parser=Links()
  with urllib.request.urlopen(req,timeout=20) as r:parser.feed(r.read(3000000).decode('utf-8','replace'))
  found=[];seen=set()
  for href,title in parser.links:
   dest=urllib.parse.urljoin(url,href);u=urllib.parse.urlparse(dest)
   if u.scheme not in ('http','https'):continue
   for typ,pat in patterns:
    if re.search(pat,title+' '+dest,re.I):
     if dest not in seen and (title or typ=='인스타그램'):
      found.append(dict(brand=brand,type=typ,title=title or '공식 Instagram',url=dest,note='공식 사이트에서 발견한 메뉴 또는 소식 링크 · 게시일/재고 미확인'));seen.add(dest)
     break
  items.extend(found[:40]);status.append(f'{brand}: 링크 {len(found[:40])}개')
 except Exception as e:status.append(f'{brand}: 수집 실패 ({type(e).__name__})')
 items.extend(x for x in old['items'] if x['brand']==brand and not any(y['url']==x['url'] and y['title']==x['title'] for y in items))
p.write_text(json.dumps(dict(updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),status=status,items=items),ensure_ascii=False,indent=2))
