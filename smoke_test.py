"""Run against a running demo instance: python3 smoke_test.py"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"backend"/"tests"))
from auth_client import Client
client=Client()

def req(path,body=None,method=None):
    return client.request(path,method or ('POST' if body is not None else 'GET'),body)
assert req('/health')['demo']
client.register()
p=req('/chats',{'title':'Smoke test'})['id']
m=req(f'/chats/{p}/send',{'content':'Flask API 401'})['messages'][0]['id']
b=req(f'/chats/{p}/fork',{'title':'Auth','message_id':m})['id']
assert len(req(f'/chats/{b}')['messages'])==1
req(f'/chats/{b}/send',{'content':'Bearer token fixed Flask API 401'})
a=req(f'/chats/{b}/summarize',{},'POST')['id']
req(f'/artifacts/{a}',{'problem':'Flask API 401','cause':'Missing header','fix':'Bearer token','evidence':'Demo confirmation','verification':'verified'},'PUT')
assert not req(f'/chats/{p}/send',{'content':'Flask API 401'})['retrieved']
for _ in range(2):assert req(f'/artifacts/{a}/merge',{},'POST')['status']=='merged'
assert req(f'/chats/{p}/send',{'content':'Flask API 401'})['retrieved'][0]['id']==a
assert all(m['chat_id']==p for m in req(f'/chats/{p}')['messages'])
req(f'/artifacts/{a}/stale',{},'POST')
assert not req(f'/chats/{p}/send',{'content':'Flask API 401'})['retrieved']
print('Smoke test passed; fixture account:',client.email)
plan=req(f'/chats/{p}/delete-impact')
req(f'/chats/{p}/delete-tree',{'token':plan['token']},'POST')
req('/auth/logout',{},'POST')
