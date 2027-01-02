import base64
import io
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from docx import Document
from fastapi.testclient import TestClient

import main


class Docs(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        password = secrets.token_hex(16)
        self.enterContext(patch.multiple(main, DB=Path(tmp)/"docs.sqlite", PASSWORD=password))
        self.client = self.enterContext(TestClient(main.app))
        self.assertEqual(self.client.get("/api/v1/templates").status_code, 401)
        token = self.client.post("/api/login", json={"password":password}).json()["token"]
        self.client.headers["Authorization"] = "Bearer " + token

    def post(self, path, **params):
        return self.client.post("/api/v1/"+path, json=params)

    def test_starters(self):
        items = self.client.get("/api/v1/templates").json()["templates"]
        self.assertEqual(len(items), 4)
        for i, t in enumerate(items, 1):
            values = {key:"Анна & Ко" for key in t["keys"] if key not in main.render.AUTO}
            payload = dict(template=t["id"], rev=1, request=str(uuid4()))
            self.assertEqual(self.post("documents", **payload, values={}).status_code, 422)
            row = self.post("documents", **payload, values=values).raise_for_status().json()
            self.assertTrue(row["number"].endswith(f"-{i:05d}"))
            event=main.inbox_events("admin")[0]
            self.assertEqual((event["kind"],event["obj"]),("document",str(i)))
            self.assertEqual(self.post("documents", **payload, values=values).json(), row)
            values["client.name"] = "Борис"
            self.assertEqual(self.post("documents", **payload, values=values).status_code, 409)
            pdf = self.client.get(f"/api/v1/documents/{i}/pdf").content
            self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(self.client.get("/api/v1/documents?q=анна").json()["count"],4)

    def test_contract(self):
        doc = Document()
        doc.add_heading("Договор {{doc.number}}")
        p = doc.add_table(rows=1, cols=1).cell(0,0).paragraphs[0]
        p.add_run("{{client.").bold = True
        p.add_run("name}}")
        buf = io.BytesIO()
        doc.save(buf)
        upload = base64.b64encode(buf.getvalue()).decode()
        t = self.post("templates", title="Договор", prefix="AGR", upload=upload).raise_for_status().json()["id"]
        payload = dict(template=t, request=str(uuid4()), rev=1, values={"client.name":"Лев & Ко"})
        self.post("documents", **payload).raise_for_status()
        path = "/api/v1/documents/1/docx"
        data = self.client.get(path).content
        result = Document(io.BytesIO(data))
        cell = result.tables[0].cell(0,0)
        self.assertEqual(cell.text, "Лев & Ко")
        self.assertTrue(cell.paragraphs[0].runs[0].bold)
        self.post("templates", title="Версия 2", prefix="AGR", id=t, rev=1, upload=upload).raise_for_status()
        self.assertTrue(any(e["kind"]=="template" and e["obj"]==str(t) for e in main.inbox_events("admin")))
        payload["request"] = str(uuid4())
        self.assertEqual(self.post("documents", **payload).status_code,409)
        self.assertEqual(self.client.get(path).content, data)

    def test_directory_and_logout(self):
        self.post("contacts",category="client",name="Иван").raise_for_status()
        self.assertEqual(self.client.get("/api/v1/templates").json()["contacts"][0]["name"],"Иван")
        self.assertEqual(self.client.get("/api/source/crm").status_code,403)
        self.client.post("/api/logout",json={}).raise_for_status()
        self.assertEqual(self.client.get("/api/v1/documents").status_code,401)

    def test_invalid_upload(self):
        self.assertEqual(self.post("templates",title="Акт",prefix="A",upload="AAAA").status_code,422)
        self.assertEqual(self.post("templates",title="Акт",prefix="A",body="{{bad key}}").status_code,422)

    def sheet(self, rows):
        from openpyxl import load_workbook
        raw = self.client.get("/api/v1/sample?template=1&rev=1").raise_for_status().content
        book = load_workbook(io.BytesIO(raw))
        for row in rows:
            book.active.append(row)
        buf = io.BytesIO()
        book.save(buf)
        return dict(template=1,rev=1,upload=base64.b64encode(buf.getvalue()).decode(),request=str(uuid4()))

    def test_batch(self):
        from zipfile import ZipFile
        from PIL import Image
        payload = self.sheet([["Сервис","Иван","001","Ремонт",0],["Сервис","Анна","002","Тест",15]])
        buf = io.BytesIO()
        Image.new("RGB",(100,35),"orange").save(buf,"PNG")
        payload["images"] = {k:base64.b64encode(buf.getvalue()).decode() for k in ("logo","signature","stamp")}
        preview = self.post("batch",**payload).raise_for_status().json()
        self.assertEqual(preview["first"]["client.phone"],"001")
        self.assertEqual(self.client.get("/api/v1/documents").json()["count"],0)
        for _ in range(2):
            data = self.post("batch",**payload,confirm=True).raise_for_status().content
            with ZipFile(io.BytesIO(data)) as archive:
                self.assertEqual(len(archive.namelist()),4)
                doc = Document(io.BytesIO(archive.read(archive.namelist()[1])))
                self.assertEqual(len(doc.inline_shapes),3)
        self.assertEqual(self.client.get("/api/v1/documents").json()["count"],2)

        shorter = self.sheet([["Сервис","Иван","001","Ремонт",0]])
        payload["upload"] = shorter["upload"]
        self.assertEqual(self.post("batch",**payload,confirm=True).status_code,409)

    def test_rollback(self):
        for value in [None,"=1+2","   ","x"*4001]:
            payload = self.sheet([["a","b","c","d",0],["a","b","c","d",value]])
            self.assertEqual(self.post("batch",**payload,confirm=True).status_code,422)
        payload = self.sheet([["a","b","c","d",0],["a","b","c","d",1]])
        original = main.render.pdf
        def fail_second(text,number,*args):
            if number.endswith("2"):
                raise main.HTTPException(422)
            return original(text,number,*args)
        with patch.object(main.render,"pdf",side_effect=fail_second):
            self.assertEqual(self.post("batch",**payload,confirm=True).status_code,422)
        self.assertEqual(self.client.get("/api/v1/documents").json()["count"],0)
        self.post("batch",**payload,confirm=True).raise_for_status()
        self.assertTrue(self.client.get("/api/v1/documents").json()["items"][1]["number"].endswith("00001"))

    def test_mapping(self):
        form = str(uuid4())
        fields = {"form.n":"client.name","form.p":""}
        self.post("mapping",template=1,rev=1,form=form,fields=fields).raise_for_status()
        self.assertEqual(self.client.get("/api/v1/mapping?template=1&form="+form).json(),fields)
        self.assertEqual(self.client.get("/api/v1/mapping?template=2&form="+form).json(),{})
        self.assertEqual(self.client.get("/api/v1/convert/1").status_code,404)
