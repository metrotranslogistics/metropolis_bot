METROTRANSLOGISTICS AUTO OFFER BOT

როგორ მუშაობს:

1. სხვა Telegram account შედის:
   https://t.me/metrotranslogistics_bot

2. აჭერს Start-ს.

3. ბოტი ინახავს მის chat_id-ს clients.json ფაილში.

4. Start-ისთანავე უგზავნის პირველ ტვირთს.

5. ამის შემდეგ ყოველ 60 წამში ავტომატურად უგზავნის ტვირთს.

6. მომხმარებელი პასუხობს ფასს, მაგალითად:
   850

7. ბოტი ფასს ინახავს offers_local.jsonl ფაილში და აგზავნის service.py სერვისზე.

გაშვება:

Terminal 1 - service:
source .venv/bin/activate
uvicorn service:app --reload --port 8000

Terminal 2 - bot:
source .venv/bin/activate
pip install -r requirements.txt
python bot.py

ხელით გაგზავნა ყველასთვის:
Telegram-ში ბოტს მიწერე:
/sendnow

დარეგისტრირებული კლიენტების რაოდენობა:
Telegram-ში ბოტს მიწერე:
/clients
