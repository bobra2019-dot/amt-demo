"""Run alongside app.py, with the same AMT_DB and a BotFather token."""
import os,json,time,urllib.request,urllib.error
from app import book,slots,SERVICES
TOKEN=os.environ['TELEGRAM_BOT_TOKEN']; offset=0; sessions={}
def call(method,**data):
 with urllib.request.urlopen(urllib.request.Request('https://api.telegram.org/bot'+TOKEN+'/'+method,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'}),timeout=35) as r:return json.load(r)['result']
def send(chat,text,choices=()):
 call('sendMessage',chat_id=chat,text=text,reply_markup={'keyboard':[[{'text':s}] for s in choices],'resize_keyboard':True} if choices else {'remove_keyboard':True})
def handle(chat,text):
 if text in ('/start','/book','Записаться'):sessions[chat]={};return send(chat,'АМТ • Демо записи. Не вводите реальные персональные данные. Выберите услугу:',SERVICES)
 if text=='/cancel':sessions.pop(chat,None);return send(chat,'Диалог отменён. /start — начать заново.')
 if chat not in sessions:return send(chat,'Нажмите /start, чтобы начать запись.')
 d=sessions[chat]
 if 'service' not in d:
  if text not in SERVICES:return send(chat,'Выберите услугу:',SERVICES)
  d['service']=text;return send(chat,'Выберите время (МСК):',slots()[:12])
 if 'slot' not in d:
  if text not in slots():return send(chat,'Это время недоступно. Выберите другое:',slots()[:12])
  d['slot']=text;return send(chat,'Введите тестовое имя:')
 if 'name' not in d:
  if not 2<=len(text)<=50:return send(chat,'Введите имя от 2 до 50 символов:')
  d['name']=text;return send(chat,'Введите марку и модель авто:')
 if not 2<=len(text)<=80:return send(chat,'Введите марку и модель от 2 до 80 символов:')
 d['car']=text
 try:i=book(d,'Telegram')
 except ValueError as e:d.pop('slot',None);d.pop('name',None);return send(chat,str(e),slots()[:12])
 sessions.pop(chat,None);send(chat,f'Демо-запись №{i} создана: {d["service"]}, {d["slot"]} (МСК). /start — новая запись.')
while True:
 try:
  for u in call('getUpdates',offset=offset,timeout=25,allowed_updates=['message']):
   offset=u['update_id']+1;m=u.get('message',{});text=m.get('text')
   if text and m.get('chat',{}).get('type')=='private':handle(m['chat']['id'],text.strip())
 except (OSError,ValueError,KeyError):time.sleep(3)
