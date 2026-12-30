"""Small, single-sheet XLSX imports. Never evaluate formulas."""
from datetime import date, datetime
from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter


def sample(keys):
    book = Workbook()
    sheet = book.active
    sheet.title = "Docs"
    sheet.append(keys)
    sheet.freeze_panes = "A2"
    for i, key in enumerate(keys, 1):
        col = sheet.column_dimensions[get_column_letter(i)]
        col.width = max(24, len(key)+3)
        col.number_format = "@"
    out = BytesIO()
    book.save(out)
    return out.getvalue()


class InvalidSheet(ValueError):
    pass


def read(raw, keys):
    if not keys:
        raise InvalidSheet("В шаблоне нет полей для заполнения")
    with ZipFile(BytesIO(raw)) as archive:
        parts = archive.infolist()
        if len(parts)>100 or sum(p.file_size for p in parts)>6*1024**2:
            raise InvalidSheet("Слишком большая книга")
        for p in parts:
            if not p.filename.lower().endswith((".xml",".rels")):
                raise InvalidSheet("Используйте простую книгу без вложений")
            root = etree.fromstring(archive.read(p), etree.XMLParser(resolve_entities=False, no_network=True))
            if root.getroottree().docinfo.doctype:
                raise InvalidSheet("Неподдерживаемый XML")
            if p.filename.startswith("xl/worksheets/"):
                rows = list(root.iter("{*}row"))
                if len(rows)>51 or any(int(r.get("r","0"))>51 for r in rows):
                    raise InvalidSheet("Разрешены только строки 1–51, включая заголовок")
                if any(len(r)>40 for r in rows):
                    raise InvalidSheet("Максимум 40 столбцов")
    book = load_workbook(BytesIO(raw), read_only=True, keep_links=False)
    try:
        if len(book.sheetnames)!=1:
            raise InvalidSheet("Оставьте один лист")
        sheet = book.active
        # Ignore dimensions supplied by the editor. Bound sparse row indices.
        sheet.reset_dimensions()
        rows = sheet.iter_rows(max_row=52)
        head = [str(c.value or "").strip() for c in next(rows)]
        if len(head)!=len(keys) or set(head)!=set(keys):
            raise InvalidSheet("Названия столбцов должны совпадать с образцом без повторов")
        result = []
        for n, row in enumerate(rows, 2):
            if not any(c.value is not None for c in row):
                continue
            if len(row)>len(head):
                raise InvalidSheet(f"Строка {n}. Лишние столбцы")
            values = {}
            for i, key in enumerate(head):
                cell = row[i] if i<len(row) else None
                if cell and cell.data_type in ("f","e"):
                    raise InvalidSheet(f"Строка {n}, {key}. Замените формулу или ошибку значением")
                value = cell.value if cell else None
                if isinstance(value,(datetime,date)):
                    value = value.strftime("%d.%m.%Y")
                text = str(value).strip() if value is not None else ""
                if not text or len(text)>4000:
                    raise InvalidSheet(f"Строка {n}, {key}. Требуется от 1 до 4000 символов")
                values[key] = text
            result.append(values)
        if not result:
            raise InvalidSheet("Добавьте строки данных под заголовком")
        return result
    finally:
        book.close()
