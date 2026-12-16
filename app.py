import os,json,sqlite3,re,secrets
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DB=os.getenv('AMT_DB',str(ROOT/'amt.sqlite'))
KEY=os.getenv('AMT_ADMIN_KEY','demo')
SERVICES=['Покраска','Полировка','Сварка']
STATES=['Новая','В работе','Завершена','Отменена']
TZ=ZoneInfo('Europe/Moscow')
def db():
 c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,service TEXT,slot TEXT,name TEXT,car TEXT,source TEXT,status TEXT DEFAULT "Новая")')
 c.execute("CREATE UNIQUE INDEX IF NOT EXISTS active_slot ON bookings(slot) WHERE status!='Отменена'");return c
def slots():
 now=datetime.now(TZ)
 with db() as c: used={r[0] for r in c.execute("SELECT slot FROM bookings WHERE status!='Отменена'")}
 return [s for i in range(8) for h in (10,12,14,16,18) if (s:=f'{now.date()+timedelta(days=i)} {h}:00')>now.strftime('%Y-%m-%d %H:%M') and s not in used]
def book(d,source):
 service=d.get('service');slot=d.get('slot');name=str(d.get('name','')).strip();car=str(d.get('car','')).strip()
 if service not in SERVICES or not 2<=len(name)<=50 or not 2<=len(car)<=80: raise ValueError('Проверьте услугу, имя и автомобиль.')
 if slot not in slots(): raise ValueError('Время недоступно. Выберите другое.')
 try:
  with db() as c: return c.execute('INSERT INTO bookings(service,slot,name,car,source) VALUES(?,?,?,?,?)',(service,slot,name,car,source)).lastrowid
 except sqlite3.IntegrityError: raise ValueError('Это время уже заняли. Выберите другое.')
class Handler(BaseHTTPRequestHandler):
 def send(self,obj,status=200,mime='application/json; charset=utf-8'):
  out=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(out)));self.end_headers();self.wfile.write(out)
 def admin(self): return secrets.compare_digest(self.headers.get('X-Admin-Key','').encode(),KEY.encode())
 def do_GET(self):
  if self.path in ('/','/index.html','/garage.jpg'):
   img=self.path.endswith('.jpg');return self.send((ROOT/('garage.jpg' if img else 'index.html')).read_bytes(),mime='image/jpeg' if img else 'text/html; charset=utf-8')
  if self.path=='/api/slots':return self.send(slots())
  if self.path=='/api/crm':
   if not self.admin():return self.send({'error':'Неверный код доступа'},401)
   with db() as c:return self.send([dict(r) for r in c.execute('SELECT * FROM bookings ORDER BY id DESC')])
  self.send({'error':'Страница не найдена'},404)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=4096:raise ValueError('Некорректный размер запроса')
   d=json.loads(self.rfile.read(n))
   if not isinstance(d,dict):raise ValueError('Некорректный запрос')
   if self.path in ('/api/book','/api/bot-demo'):return self.send({'id':book(d,'Сайт' if self.path=='/api/book' else 'Telegram · демо')},201)
   if self.path=='/api/status':
    if not self.admin():return self.send({'error':'Неверный код доступа'},401)
    if d.get('status') not in STATES or type(d.get('id')) is not int:raise ValueError('Некорректный статус')
    try:
     with db() as c:
      if not c.execute('UPDATE bookings SET status=? WHERE id=?',(d['status'],d['id'])).rowcount:return self.send({'error':'Запись не найдена'},404)
    except sqlite3.IntegrityError:raise ValueError('Это время уже занято другой записью.')
    return self.send({'ok':True})
   self.send({'error':'Страница не найдена'},404)
  except (ValueError,UnicodeError) as e:self.send({'error':str(e)},400)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
