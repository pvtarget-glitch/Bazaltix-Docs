import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import main


class OrderDocs(unittest.TestCase):
    def test_scoped_archive(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        secret = secrets.token_hex(32)
        self.enterContext(patch.multiple(main, DB=Path(tmp)/"docs.sqlite", PASSWORD=secrets.token_hex(18)))
        self.enterContext(patch.dict(os.environ, CRM_DOCS_KEY="", CRM_DOCS_TEMPLATES="1"))
        client = self.enterContext(TestClient(main.app))
        path = f"/api/v1/crm/{uuid4()}/{uuid4()}"
        client.headers["Authorization"]="Bearer "+secret
        self.assertEqual(client.get(path).status_code,403)
        os.environ["CRM_DOCS_KEY"]=secret
        self.assertEqual(client.get("/api/v1/templates").status_code,401)
        self.assertEqual(client.get("/api/v1/documents").status_code,401)
        template, = client.get(path).json()["templates"]
        self.assertNotIn("body",template)
        data = dict(template=1,rev=template["rev"],request=str(uuid4()),
                    values={k:"Тест" for k in template["keys"]})
        for change,status in [({"template":2},403),({"rev":100},409),({"values":{}},422)]:
            self.assertEqual(client.post(path,json={**data,**change}).status_code,status)
        doc = client.post(path,json=data).raise_for_status().json()
        self.assertEqual(client.post(path,json=data).json(),doc)
        self.assertEqual(client.get(path).json()["items"],[doc])
        for fmt,signature in [("pdf",b"%PDF"),("docx",b"PK")]:
            url = path+f"/{doc['id']}/{fmt}"
            self.assertTrue(client.get(url).content.startswith(signature))
            for part in (4,5):
                parts = url.split("/")
                parts[part]=str(uuid4())
                self.assertEqual(client.get("/".join(parts)).status_code,404)
        data["values"]["client.name"]="Другой"
        self.assertEqual(client.post(path,json=data).status_code,409)


class Pairing(unittest.TestCase):
    def test_setup_and_disable(self):
        import link_crm
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        docs,crm = root/"docs",root/"crm"
        docs.mkdir()
        crm.mkdir()
        (docs/".env").write_text("ADMIN_PASSWORD=sample\n")
        (crm/"compose.yaml").write_text("CRM_DOCS_KEY")
        self.enterContext(patch.multiple(link_crm,DOCS=docs,CRM=crm))
        self.enterContext(patch("subprocess.run"))
        lookup=self.enterContext(patch("subprocess.check_output",return_value=str(uuid4())))
        link_crm.configure(True)
        key=link_crm.value((docs/".env").read_text(),"CRM_DOCS_KEY")
        self.assertEqual(len(key),64)
        self.assertIn(key,(crm/".env").read_text())
        self.assertEqual((crm/".env").stat().st_mode & 0o777,0o600)
        lookup.return_value=str(uuid4())+"\n"+str(uuid4())
        with self.assertRaises(ValueError):
            link_crm.configure(True)
        link_crm.configure(False)
        for folder in (docs,crm):
            self.assertNotIn(key,(folder/".env").read_text())
        self.assertIn("ADMIN_PASSWORD=sample",(docs/".env").read_text())
