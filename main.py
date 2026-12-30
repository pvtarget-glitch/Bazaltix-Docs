import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

import connectors
import render

VERSION = "0.1.0"
ROOT = Path(__file__).parent
DB = ROOT / "data/docs.sqlite"
PASSWORD = os.getenv("ADMIN_PASSWORD", "")
sessions = {}
limits = defaultdict(deque)

STARTERS = [
    ("Заказ-наряд", "WO", "ЗАКАЗ-НАРЯД № {{doc.number}}\nот {{doc.date}}\n\nИсполнитель: {{company.name}}\nЗаказчик: {{client.name}}\nТелефон: {{client.phone}}\n\nПредмет заказа\n{{order.title}}\n\nСогласованная стоимость: {{order.total}} ₽\n\n\nИсполнитель __________________\n\nЗаказчик __________________"),
    ("Акт выполненных работ", "ACT", "АКТ № {{doc.number}}\nот {{doc.date}}\n\nИсполнитель: {{company.name}}\nЗаказчик: {{client.name}}\n\nПеречень выполненных работ\n{{order.title}}\n\nСтоимость работ: {{order.total}} ₽\n\nПримечание: {{notes}}\n\nИсполнитель __________________\nЗаказчик __________________"),
    ("Счёт", "INV", "СЧЁТ № {{doc.number}}\nот {{doc.date}}\n\nПолучатель: {{company.name}}\nРеквизиты: {{company.details}}\nПлательщик: {{client.name}}\n\nОснование: {{order.title}}\nК оплате: {{order.total}} ₽\n\nУсловия оплаты: {{terms}}"),
    ("Гарантийный талон", "WR", "ГАРАНТИЙНЫЙ ТАЛОН № {{doc.number}}\n{{doc.date}}\n\nМастерская: {{company.name}}\nКлиент: {{client.name}}\nУслуга: {{order.title}}\n\nСрок гарантии: {{warranty}}\nУсловия: {{terms}}\n\nПодпись __________________"),
]


@contextmanager
def database(write=False):
    conn = sqlite3.connect(DB, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
    finally:
        conn.close()


def initialize():
    if len(PASSWORD) < 16:
        raise RuntimeError("Set ADMIN_PASSWORD (16+ characters)")
    DB.parent.mkdir(exist_ok=True)
    with database() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS templates(
          id INTEGER PRIMARY KEY, title TEXT NOT NULL, prefix TEXT NOT NULL, body TEXT NOT NULL,
          original BLOB, rev INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS archive(
          id INTEGER PRIMARY KEY, request TEXT UNIQUE, payload TEXT NOT NULL, number TEXT UNIQUE, title TEXT,
          customer TEXT, created TEXT, pdf BLOB NOT NULL, docx BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS contacts(
          id INTEGER PRIMARY KEY, category TEXT, name TEXT, phone TEXT, details TEXT);
        """)
        if not db.execute("SELECT 1 FROM templates LIMIT 1").fetchone():
            db.executemany("INSERT INTO templates(title,prefix,body) VALUES(?,?,?)", STARTERS)


async def expire():
    while True:
        await asyncio.sleep(30)
        connectors.purge()
        for key in list(sessions):
            if sessions.get(key, 0) <= time.monotonic():
                sessions.pop(key, None)


@asynccontextmanager
async def lifespan(app):
    initialize()
    task = asyncio.create_task(expire())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT/"static"), name="static")


@app.middleware("http")
async def protect(req: Request, call_next):
    if req.method == "POST":
        size = req.headers.get("content-length", "")
        if not size.isdecimal() or len(size)>8 or int(size)>4500000 or "transfer-encoding" in req.headers:
            return Response(status_code=413)
        if req.url.path.rstrip("/") == "/api/login":
            now = time.monotonic()
            hits = limits[req.client.host]
            while hits and hits[0] < now - 60:
                hits.popleft()
            if len(hits) >= 10:
                return Response(status_code=429)
            hits.append(now)
    response = await call_next(req)
    response.headers.update({"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
        "X-Frame-Options":"DENY", "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
    return response


@app.exception_handler(RequestValidationError)
async def invalid(req, err):
    return JSONResponse({"detail":"Проверьте значения полей"}, 422)


@app.get("/")
def index():
    return FileResponse(ROOT/"static/index.html")


@app.get("/logo.svg")
def logo():
    return FileResponse(ROOT/"assets/logo.svg")


@app.get("/.well-known/bazaltix.json")
def manifest():
    return {"id":"docs","name":"Bazaltix Docs","spec":"1.0","version":VERSION,
            "api":["docs.templates.v1","docs.documents.v1"],"accepts":[],"publishes":[]}


@app.get("/api/health")
def health():
    with database() as db:
        db.execute("SELECT 1 FROM templates LIMIT 1")
    return {"status":"ok","version":VERSION}


class Login(BaseModel):
    password: SecretStr


@app.post("/api/login")
def login(body: Login):
    if not secrets.compare_digest(body.password.get_secret_value().encode(), PASSWORD.encode()):
        raise HTTPException(401)
    token = secrets.token_urlsafe(32)
    sessions[token] = time.monotonic()+43200
    return {"token":token}


def admin(authorization: str = Header("")):
    token = authorization.removeprefix("Bearer ")
    if not authorization.startswith("Bearer ") or sessions.get(token,0)<=time.monotonic():
        raise HTTPException(401)
    return token


@app.post("/api/logout")
def logout(session=Depends(admin)):
    sessions.pop(session,None)
    connectors.purge(session)
    return {"ok":True}


@app.get("/api/v1/templates")
def list_templates(session=Depends(admin)):
    with database() as db:
        templates = []
        for row in db.execute("SELECT id,title,prefix,body,rev,original IS NOT NULL AS word FROM templates ORDER BY id"):
            templates.append({**dict(row), "keys": render.variables(row["body"])})
        contacts = list(map(dict, db.execute("SELECT * FROM contacts ORDER BY name")))
    return {"templates":templates,"contacts":contacts,"sources":connectors.SOURCES,"version":VERSION}


class Template(BaseModel):
    id: int = 0
    rev: int = 0
    title: str = Field(min_length=1,max_length=100)
    prefix: str = Field(pattern=r"^[A-Z0-9]{1,10}$")
    body: str = Field(default="",max_length=30000)
    upload: str = Field(default="",max_length=4194304)


def clean(text):
    if not text.strip() or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]",text):
        raise HTTPException(422,"Уберите пустые поля и управляющие символы")
    return text.strip()


@app.post("/api/v1/templates")
def save_template(body: Template, session=Depends(admin)):
    title = clean(body.title)
    raw = None
    text = body.body
    if body.upload:
        try:
            raw = base64.b64decode(body.upload,validate=True)
            text = render.package(raw)
        except Exception:
            raise HTTPException(422,"Проверьте DOCX. Не поддерживаются внешние ссылки, поля Word, исправления и вложенные объекты.") from None
    try:
        render.variables(clean(text))
    except ValueError:
        raise HTTPException(422,"Используйте переменные вида {{client.name}}. До 40 разных полей.")
    with database(True) as db:
        if body.id:
            old = db.execute("SELECT * FROM templates WHERE id=? AND rev=?", (body.id,body.rev)).fetchone()
            if not old:
                raise HTTPException(409,"Шаблон изменился. Обновите страницу.")
            if old["original"] and not raw:
                if text != old["body"]:
                    raise HTTPException(422,"Для изменения загрузите новый DOCX")
                raw = old["original"]
            db.execute("UPDATE templates SET title=?,prefix=?,body=?,original=?,rev=rev+1 WHERE id=?",
                       (title,body.prefix,text,raw,body.id))
            return {"id":body.id}
        row = db.execute("INSERT INTO templates(title,prefix,body,original) VALUES(?,?,?,?)",
                         (title,body.prefix,text,raw))
        return {"id":row.lastrowid}


class Contact(BaseModel):
    id: int = 0
    category: Literal["company","client"]
    name: str = Field(min_length=1,max_length=150)
    phone: str = Field(default="",max_length=40)
    details: str = Field(default="",max_length=1500)


@app.post("/api/v1/contacts")
def contact(body: Contact, session=Depends(admin)):
    values = (body.category,clean(body.name),body.phone,body.details)
    with database(True) as db:
        if body.id:
            if not db.execute("UPDATE contacts SET category=?,name=?,phone=?,details=? WHERE id=?",
                              (*values,body.id)).rowcount:
                raise HTTPException(404)
            return {"id":body.id}
        return {"id":db.execute("INSERT INTO contacts(category,name,phone,details) VALUES(?,?,?,?)",values).lastrowid}


class Issue(BaseModel):
    template: int
    rev: int
    request: UUID
    values: dict[str,str]


def summary(row):
    return {k:row[k] for k in ("id","number","title","customer","created")}


@app.post("/api/v1/documents")
def issue(body: Issue, session=Depends(admin)):
    with database(True) as db:
        payload = json.dumps(body.model_dump(mode="json"), sort_keys=True)
        digest = hashlib.sha256(payload.encode()).hexdigest()
        previous = db.execute("SELECT id,payload,number,title,customer,created FROM archive WHERE request=?",
                              (str(body.request),)).fetchone()
        if previous:
            if previous["payload"] != digest:
                raise HTTPException(409,"Этот запрос уже использован для другого документа")
            return summary(previous)
        template = db.execute("SELECT * FROM templates WHERE id=? AND rev=?",(body.template,body.rev)).fetchone()
        if not template:
            raise HTTPException(409,"Шаблон изменился. Обновите страницу.")
        keys = set(render.variables(template["body"]))-set(render.AUTO)
        if set(body.values)!=keys or any(len(v)>4000 for v in body.values.values()):
            raise HTTPException(422,"Заполните все переменные. Максимум 4000 символов в поле.")
        now = datetime.now().astimezone()
        seq = db.execute("SELECT coalesce(max(id),0)+1 FROM archive").fetchone()[0]
        number = f"{template['prefix']}-{now.year}-{seq:05d}"
        date = now.strftime("%d.%m.%Y")
        values = {k:clean(v) for k,v in body.values.items()}
        values.update({"doc.number":number,"doc.date":date})
        filled = render.TOKEN.sub(lambda m:values[m[1]],template["body"])
        if len(filled)>60000 or filled.count("\n")>1000:
            raise HTTPException(422,"Слишком длинный документ")
        pdf = render.pdf(filled,number,date)
        docx = render.word(template["original"],filled,values)
        db.execute("INSERT INTO archive VALUES(?,?,?,?,?,?,?,?,?)",
                   (seq,str(body.request),digest,number,template["title"],values.get("client.name",""),
                    now.isoformat(),pdf,docx))
        return summary(db.execute("SELECT * FROM archive WHERE id=?",(seq,)).fetchone())


@app.get("/api/v1/documents")
def archive(q:str="",offset:int=0,session=Depends(admin)):
    with database() as db:
        rows = db.execute("SELECT id,number,title,customer,created FROM archive ORDER BY id DESC")
        matches = [dict(r) for r in rows if q.casefold() in " ".join(map(str,r)).casefold()]
        return {"count":len(matches),"items":matches[max(offset,0):max(offset,0)+30]}


@app.get("/api/v1/documents/{id}/{fmt}")
def download(id:int,fmt:Literal["docx","pdf"],session=Depends(admin)):
    with database() as db:
        row = db.execute(f"SELECT number,{fmt} FROM archive WHERE id=?", (id,)).fetchone()
        if not row:
            raise HTTPException(404)
        mime = "application/pdf" if fmt=="pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        return Response(row[fmt],media_type=mime,headers={
            "Content-Disposition":f'attachment; filename="{row["number"]}.{fmt}"'})


@app.post("/api/connect")
async def connect(body:connectors.Credentials, session=Depends(admin)):
    return await connectors.connect(session,body)


@app.get("/api/source/{source}")
async def source_data(source:Literal["crm","forms"],item:UUID|None=None,offset:int=0,session=Depends(admin)):
    return await connectors.read(session,source,str(item) if item else None,max(offset,0))
