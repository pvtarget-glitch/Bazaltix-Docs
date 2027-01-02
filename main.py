import hub_login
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

from io import BytesIO
from zipfile import ZipFile
from uuid import uuid5
import httpx
import sheets
import connectors
import render

VERSION = "0.7.0"
CONVERTER = os.getenv("CONVERTER_URL", "")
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
        CREATE TABLE IF NOT EXISTS template_activity(
          id INTEGER PRIMARY KEY AUTOINCREMENT, template INTEGER, at INTEGER);
        CREATE TABLE IF NOT EXISTS archive(
          id INTEGER PRIMARY KEY, request TEXT UNIQUE, payload TEXT NOT NULL, number TEXT UNIQUE, title TEXT,
          customer TEXT, created TEXT, pdf BLOB NOT NULL, docx BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS crm_documents(
          document INTEGER PRIMARY KEY REFERENCES archive(id), org TEXT NOT NULL, work_order TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS crm_lookup ON crm_documents(org,work_order,document);
        CREATE TABLE IF NOT EXISTS batches(request TEXT PRIMARY KEY, digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mappings(
          template INTEGER, form TEXT, fields TEXT, PRIMARY KEY(template,form));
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
        if not size.isdecimal() or len(size)>8 or int(size)>6200000 or "transfer-encoding" in req.headers:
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
            "api":["docs.templates.v1","docs.documents.v1","docs.orders.v1"],"accepts":[],"publishes":[]}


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
    return {"templates":templates,"contacts":contacts,"converter":bool(CONVERTER),"sources":connectors.SOURCES,"version":VERSION}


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


def template_activity(db,tid):
    db.execute("INSERT INTO template_activity(template,at) VALUES(?,unixepoch())",(tid,))
    db.execute("DELETE FROM template_activity WHERE id<=last_insert_rowid()-30")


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
            template_activity(db,body.id)
            return {"id":body.id}
        row = db.execute("INSERT INTO templates(title,prefix,body,original) VALUES(?,?,?,?)",
                         (title,body.prefix,text,raw))
        template_activity(db,row.lastrowid)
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


class Artwork(BaseModel):
    images: dict[Literal["logo","signature","stamp"],str] = Field(default_factory=dict)


def pictures(body):
    try:
        return render.artwork(body.images)
    except Exception:
        raise HTTPException(422,"Нужны PNG или JPEG до 768 КиБ и 8 Мп") from None


class Issue(Artwork):
    template: int
    rev: int
    request: UUID
    values: dict[str,str]


def summary(row):
    return {k:row[k] for k in ("id","number","title","customer","created")}


@app.post("/api/v1/documents")
def issue(body: Issue, session=Depends(admin)):
    with database(True) as db:
        return publish(db,body,pictures(body))


def publish(db,body,images):
    payload = json.dumps(body.model_dump(mode="json",exclude_defaults=True), sort_keys=True)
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
    pdf = render.pdf(filled,number,date,images)
    docx = render.word(template["original"],filled,values)
    if images:
        try:
            docx = render.decorate(docx,images)
        except Exception:
            raise HTTPException(422,"Этот DOCX несовместим с оформлением") from None
    db.execute("INSERT INTO archive VALUES(?,?,?,?,?,?,?,?,?)",
               (seq,str(body.request),digest,number,template["title"],values.get("client.name",""),
                now.isoformat(),pdf,docx))
    return summary(db.execute("SELECT * FROM archive WHERE id=?",(seq,)).fetchone())

@app.get("/api/v1/documents")
def archive(q:str="",offset:int=0,session=Depends(admin),focus:int|None=None):
    with database() as db:
        rows = db.execute("SELECT id,number,title,customer,created FROM archive ORDER BY id DESC")
        matches = [dict(r) for r in rows if q.casefold() in " ".join(map(str,r)).casefold()]
        if focus and not q:
            offset=next((i//30*30 for i,row in enumerate(matches) if row["id"]==focus),0)
        return {"offset":offset,"count":len(matches),"items":matches[max(offset,0):max(offset,0)+30]}


@app.get("/api/v1/documents/{id}/{fmt}")
def download(id:int,fmt:Literal["docx","pdf"],session=Depends(admin)):
    with database() as db:
        row = db.execute(f"SELECT number,{fmt} FROM archive WHERE id=?", (id,)).fetchone()
        if not row:
            raise HTTPException(404)
        return attachment(row,fmt)


def attachment(row,fmt):
    mime = "application/pdf" if fmt=="pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(row[fmt],media_type=mime,headers={
        "Content-Disposition":f'attachment; filename="{row["number"]}.{fmt}"'})


@app.post("/api/connect")
async def connect(body:connectors.Credentials, session=Depends(admin)):
    return await connectors.connect(session,body)


@app.get("/api/source/{source}")
async def source_data(source:Literal["crm","forms"],item:UUID|None=None,offset:int=0,session=Depends(admin)):
    return await connectors.read(session,source,str(item) if item else None,max(offset,0))


def keys_for(db, template, rev):
    row = db.execute("SELECT body FROM templates WHERE id=? AND rev=?", (template,rev)).fetchone()
    if not row:
        raise HTTPException(409,"Обновите шаблон")
    return [k for k in render.variables(row["body"]) if k not in render.AUTO]


@app.get("/api/v1/sample")
def sample(template:int, rev:int, session=Depends(admin)):
    with database() as db:
        keys = keys_for(db,template,rev)
    if not keys:
        raise HTTPException(422,"Добавьте переменные в шаблон")
    return Response(sheets.sample(keys),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


class Batch(Artwork):
    template: int
    rev: int
    upload: str = Field(max_length=2800000)
    request: UUID
    confirm: bool = False


@app.post("/api/v1/batch")
def batch(body:Batch, session=Depends(admin)):
    with database() as db:
        keys = keys_for(db,body.template,body.rev)
    try:
        rows = sheets.read(base64.b64decode(body.upload,validate=True),keys)
    except sheets.InvalidSheet as exc:
        raise HTTPException(422,str(exc))
    except Exception:
        raise HTTPException(422,"Не удалось прочитать XLSX") from None
    images = pictures(body)
    if not body.confirm:
        return {"count":len(rows),"first":rows[0],"last":rows[-1]}
    buf = BytesIO()
    with database(True) as db, ZipFile(buf,"w") as archive:
        digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        previous = db.execute("SELECT digest FROM batches WHERE request=?", (str(body.request),)).fetchone()
        if previous and previous["digest"] != digest:
            raise HTTPException(409,"Эта пачка уже выпущена с другими параметрами")
        if not previous:
            db.execute("INSERT INTO batches VALUES(?,?)",(str(body.request),digest))
        for index, values in enumerate(rows):
            item = Issue(template=body.template,rev=body.rev,values=values,
                         images=body.images,request=uuid5(body.request,str(index)))
            doc = publish(db,item,images)
            result = db.execute("SELECT pdf,docx FROM archive WHERE id=?", (doc["id"],)).fetchone()
            for fmt in ("pdf","docx"):
                archive.writestr(doc["number"]+"."+fmt,result[fmt])
            if buf.tell()>64*1024**2:
                raise HTTPException(422,"Архив превышает 64 МиБ. Разделите таблицу.")
    return Response(buf.getvalue(),media_type="application/zip")


class Mapping(BaseModel):
    template: int
    rev: int
    form: UUID
    fields: dict[str,str] = Field(max_length=40)


@app.get("/api/v1/mapping")
def mapping(template:int,form:UUID,session=Depends(admin)):
    with database() as db:
        row = db.execute("SELECT fields FROM mappings WHERE template=? AND form=?",
                         (template,form.hex)).fetchone()
        return json.loads(row["fields"]) if row else {}


@app.post("/api/v1/mapping")
def save_mapping(body:Mapping,session=Depends(admin)):
    with database(True) as db:
        keys = keys_for(db,body.template,body.rev)
        targets = [v for v in body.fields.values() if v]
        if len(set(targets))!=len(targets) or not set(targets)<=set(keys) or any(
                not k.startswith("form.") or len(k)>150 for k in body.fields):
            raise HTTPException(422,"Выберите разные поля шаблона")
        db.execute("INSERT OR REPLACE INTO mappings VALUES(?,?,?)",
                   (body.template,body.form.hex,json.dumps(body.fields)))
    return {"ok":True}


@app.get("/api/v1/convert/{id}")
async def convert(id:int,session=Depends(admin)):
    if not CONVERTER:
        raise HTTPException(404)
    with database() as db:
        row = db.execute("SELECT docx FROM archive WHERE id=?",(id,)).fetchone()
    if not row:
        raise HTTPException(404)
    try:
        async with httpx.AsyncClient(timeout=65,trust_env=False) as client:
            response = await client.post(CONVERTER+"/convert",content=row["docx"])
            response.raise_for_status()
            if response.content.startswith(b"%PDF"):
                return Response(response.content,media_type="application/pdf")
    except httpx.HTTPError:
        pass
    raise HTTPException(502,"Конвертер недоступен. Скачайте DOCX или стандартный PDF.")


def hub_session(account,ttl):
    if account!="admin":
        return None
    token=secrets.token_urlsafe(32)
    sessions[token]=time.monotonic()+ttl
    return token


def inbox_events(account):
    with database() as db:
        rows=db.execute("""SELECT id,at,'template' AS kind,template FROM template_activity
            UNION ALL SELECT id,cast(strftime('%s',created) AS INTEGER),'document',id
            FROM (SELECT id,created FROM archive ORDER BY id DESC LIMIT 30)
            ORDER BY at DESC,id DESC LIMIT 30""")
        return [dict(id=i,at=at,kind=k,obj=str(obj)) for i,at,k,obj in rows if at]


hub_login.install_feed(app,"docs",lambda:DB,inbox_events)
def search_hub(account,query):
    with database() as db:
        db.create_function("fold",1,str.casefold)
        rows=db.execute("""SELECT id,number,title FROM archive
            WHERE instr(fold(number||' '||title||' '||coalesce(customer,'')||' #'||id),?)
            ORDER BY id DESC LIMIT 10""",(query.casefold(),))
        return [dict(kind="document",obj=str(i),title=(number+' · '+title)[:120]) for i,number,title in rows]


def client_links(account,orders,org):
    marks=",".join("?" for _ in orders)
    with database() as db:
        rows=db.execute(f"""SELECT c.work_order,a.id,a.number,a.title
            FROM crm_documents c JOIN archive a ON a.id=c.document
            WHERE c.work_order IN ({marks}) AND c.org=? ORDER BY a.id DESC LIMIT 21""",(*orders,org))
        return [dict(order=oid,kind="document",obj=str(i),title=(number+' · '+title)[:120])
                for oid,i,number,title in rows]


hub_login.install_search(app,"docs",lambda:DB,search_hub,client_links)
hub_login.install(app,"docs","docs.session",lambda:DB,hub_session)


def crm_access(authorization: str = Header("")):
    key = os.getenv("CRM_DOCS_KEY", "")
    if not re.fullmatch("[a-f0-9]{64}", key) or not secrets.compare_digest(
            authorization.encode(), ("Bearer " + key).encode()):
        raise HTTPException(403)
    return set(os.getenv("CRM_DOCS_TEMPLATES", "1,2,3,4").split(","))


CRM_PATH = "/api/v1/crm/{org}/{order}"


@app.get(CRM_PATH)
def order_documents(org: UUID, order: UUID, allowed=Depends(crm_access)):
    with database() as db:
        templates = [dict(id=r["id"], rev=r["rev"], title=r["title"],
                          keys=[k for k in render.variables(r["body"]) if k not in render.AUTO])
                     for r in db.execute("SELECT id,rev,title,body FROM templates ORDER BY id")
                     if str(r["id"]) in allowed]
        items = db.execute("""SELECT a.id,a.number,a.title,a.created FROM archive a
            JOIN crm_documents c ON c.document=a.id WHERE c.org=? AND c.work_order=?
            ORDER BY a.id DESC LIMIT 50""", (str(org),str(order)))
        return {"templates":templates,"items":list(map(dict,items))}


class OrderIssue(BaseModel):
    template: int = Field(gt=0)
    rev: int = Field(gt=0)
    request: UUID
    values: dict[str,str] = Field(max_length=40)


@app.post(CRM_PATH)
def order_issue(org: UUID, order: UUID, body: OrderIssue, allowed=Depends(crm_access)):
    if str(body.template) not in allowed:
        raise HTTPException(403)
    request = uuid5(org, f"crm/{order}/{body.request}")
    data = Issue(**{**body.model_dump(),"request":request})
    with database(True) as db:
        doc = publish(db,data,{})
        db.execute("INSERT OR IGNORE INTO crm_documents VALUES(?,?,?)",
                   (doc["id"],str(org),str(order)))
        return {k:doc[k] for k in ("id","number","title","created")}


@app.get(CRM_PATH+"/{document}/{fmt}")
def order_download(org: UUID, order: UUID, document: int, fmt: Literal["pdf","docx"],
                   allowed=Depends(crm_access)):
    with database() as db:
        row = db.execute(f"""SELECT a.number,a.{fmt} FROM archive a JOIN crm_documents c
            ON c.document=a.id WHERE c.org=? AND c.work_order=? AND c.document=?""",
            (str(org),str(order),document)).fetchone()
        if not row:
            raise HTTPException(404)
        return attachment(row,fmt)
