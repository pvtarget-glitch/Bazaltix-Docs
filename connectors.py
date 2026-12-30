"""Read selected source data with short-lived in-memory sessions."""
import os
import time
from uuid import UUID
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, SecretStr

SOURCES = {k: os.getenv(k.upper()+"_URL", "").rstrip("/") for k in ("forms", "crm")}
connections = {}


class Credentials(BaseModel):
    source: Literal["forms", "crm"]
    password: SecretStr
    email: str = ""


async def request(source, route, token=None, login=None):
    base = SOURCES[source]
    if not base:
        raise HTTPException(400, "Адрес не настроен")
    try:
        url = httpx.URL(base)
        if url.userinfo or url.query or url.fragment or not url.host or not (
            url.scheme == "https" or (url.scheme == "http" and
            url.host in ("api", "forms", "localhost", "127.0.0.1"))):
            raise HTTPException(400, "Требуется HTTPS или адрес локального сервиса")
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            response = await client.request("POST" if login else "GET", base+"/api/"+route,
                json=login, headers={"Authorization":"Bearer "+token} if token else {})
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            raise HTTPException(403, "Войдите в источник ещё раз или проверьте права") from None
        raise HTTPException(502, "Источник отклонил запрос") from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        raise HTTPException(502, "Источник недоступен") from None


async def connect(session, body):
    login = {"password": body.password.get_secret_value()}
    crm = body.source == "crm"
    if crm:
        login["email"] = body.email
    result = await request(body.source, "auth/login" if crm else "login", login=login)
    token = result.get("accessToken" if crm else "token")
    if not token:
        raise HTTPException(502, "Несовместимый источник")
    connections[session,body.source] = (time.monotonic()+900, token, result.get("master",{}).get("role"))
    return {"ok": True}


def purge(session=None):
    for k, (expiry, *_) in list(connections.items()):
        if k[0] == session or expiry <= time.monotonic():
            connections.pop(k, None)


async def read(session, source, item=None, offset=0):
    purge()
    auth = connections.get((session, source))
    if not auth:
        raise HTTPException(403, "Подключите источник")
    _, token, role = auth
    if source == "forms":
        if not item:
            data = await request(source, "forms", token)
            return [{"id": f["id"], "name": f["draft"]["title"]} for f in data["forms"]]
        data = await request(source, f"forms/{UUID(item).hex}/replies?offset={offset}", token)
        return {"more": data["more"], "items": [
            {"name": r["received"], "order":r["order"],
             "fields":[{"key":"form."+key, "label":label, "value":value} for key,label,value in r["answers"]
                       if not r["file"] or value != r["file"]]} for r in data["items"]]}
    if not item:
        data = await request(source, "team", token)
        return [{"id":o["id"],"name":o["title"]+" · "+o["id"][:8]} for o in data["orders"]]
    oid = str(UUID(item))
    order = await request(source, "team/orders/"+oid, token)
    client = order["client"]
    values = {"client.name":" ".join(filter(None,[client["firstName"],client.get("lastName")])),
              "client.phone":client.get("phone") or "", "order.title":order["title"],
              "order.number":oid,"order.description":order["description"],"order.stage":order["stage"]}
    if role == "owner":
        finance = await request(source, "finance/orders/"+oid, token)
        if any(e["kind"] == "price" for e in finance["entries"]):
            values["order.total"] = f'{finance["price"]/100:.2f}'
    return values
