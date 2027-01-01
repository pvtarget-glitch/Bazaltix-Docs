"""Opt-in connection for standard sibling Docker Compose installations."""
import argparse
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path
from uuid import UUID

DOCS = Path(__file__).resolve().parent
CRM = DOCS.parent / "Bazaltix-CRM"


def read(path):
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f"Недопустимая ссылка {path}")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_uid != os.getuid():
        raise ValueError(f"Проверьте владельца {path}")
    return path.read_text()


def value(text,key):
    lines = [line.strip() for line in text.splitlines()
             if re.match(r"^\s*(?:export\s+)?"+key+r"\b",line)]
    if not lines:
        return ""
    if len(lines)!=1 or not lines[0].startswith(key+"="):
        raise ValueError(f"Ожидается одна строка {key}=значение")
    return lines[0].split("=",1)[1]


def change(text,updates):
    for key in updates:
        value(text,key)
    lines = [line for line in text.splitlines() if line.partition("=")[0].strip() not in updates]
    lines.extend(k+"="+v for k,v in updates.items() if v)
    return "\n".join(lines)+"\n"


def write(path,text):
    if text is None:
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as tmp:
        try:
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name,path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def configure(enable):
    paths = [DOCS/".env",CRM/".env"]
    before = [read(p) for p in paths]
    docs,crm = before[0],before[1] or ""
    if not docs or "CRM_DOCS_KEY" not in (CRM/"compose.yaml").read_text():
        raise ValueError("Установите Docs и обновите CRM")
    keys = [value(t,"CRM_DOCS_KEY") for t in (docs,crm)]
    if keys[0]!=keys[1] or (keys[0] and not re.fullmatch("[a-f0-9]{64}",keys[0])):
        raise ValueError("Проверьте CRM_DOCS_KEY в обоих .env")
    org,key = "",""
    network = value(docs,"CRM_NETWORK")
    if enable:
        if value(crm,"CRM_DOCS_URL") not in ("","http://docs:8100") or value(docs,"CRM_URL"):
            raise ValueError("Для нестандартных адресов настройте .env вручную")
        network = network or "bazaltix-crm_default"
        subprocess.run(["docker","network","inspect",network],check=True,stdout=subprocess.DEVNULL)
        ids = subprocess.check_output(["docker","compose","exec","-T","db","psql","-XAt","-U","crm",
            "-d","crm","-c","SELECT id FROM organizations LIMIT 2"],cwd=CRM,text=True).splitlines()
        if len(ids)!=1:
            raise ValueError("Нужна ровно одна организация CRM. Для нескольких настройте CRM_DOCS_ORG вручную")
        org = str(UUID(ids[0]))
        if value(crm,"CRM_DOCS_ORG") not in ("",org):
            raise ValueError("В CRM уже настроена другая организация")
        key = keys[0] or secrets.token_hex(32)
    after = [change(docs,{"CRM_DOCS_KEY":key,"CRM_NETWORK":network}),
             change(crm,{"CRM_DOCS_KEY":key,"CRM_DOCS_ORG":org})]
    for i,path in enumerate(paths):
        try:
            if read(path)!=before[i]:
                raise ValueError("Настройки изменились, повторите команду")
            write(path,after[i])
        except Exception:
            if i:
                write(paths[0],before[0])
            raise
    subprocess.run(["./setup.sh"],cwd=DOCS,check=True)
    subprocess.run(["docker","compose","up","-d","--build","api","web"],cwd=CRM,check=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["enable","disable"])
    args=parser.parse_args()
    os.umask(0o077)
    try:
        configure(args.action=="enable")
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        parser.error(f"{error}. Проверьте конфигурацию и повторите команду.")
    print("Выпуск из CRM включён" if args.action=="enable" else "Выпуск из CRM отключён")
