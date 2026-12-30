<img src="assets/logo.svg" alt="Bazaltix Docs" width="72" height="72">

# Bazaltix Docs

**Planned** · [English](#english) · [Roadmap](ROADMAP.md) · [MIT](LICENSE) · `#F97316`

Генератор документов по шаблонам DOCX с собственным справочником контрагентов.

**В планах.** В репозитории опубликованы концепция и план разработки. Версии для установки пока нет.

### Самостоятельное использование

Юрист загружает договор с переменной `{{client.name}}`, выбирает контрагента, проверяет подстановки и сохраняет итоговый документ в архиве.

### Планируемые возможности

- Загрузить шаблон DOCX, обнаружить переменные и заполнить их вручную.
- Добавить реквизиты организаций, справочник контрагентов и сопоставление полей.
- Ввести нумерацию и архив. Проверить договоры, счета, акты и гарантийные талоны.
- Сформировать документы пакетом из Excel. Вынести экспорт PDF через LibreOffice в отдельный необязательный контейнер.

### Возможные интеграции

| Продукт | Сценарий |
| --- | --- |
| [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) | Заполнение акта данными заказа |
| [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) | Подстановка ответов в шаблон |
| [Portal](https://github.com/pvtarget-glitch/Bazaltix-Portal) | Публикация выбранных документов для клиента |

[План разработки](ROADMAP.md)

## English

A DOCX template engine with its own directory of business contacts.

**Planned.** This repository contains the design and roadmap. There is no installable release yet.

### Standalone use

A lawyer uploads a contract containing `{{client.name}}`, selects a contact, reviews the substitutions and archives the completed document.

### Planned features

- Upload a DOCX template, detect variables and fill them in manually.
- Add company details, a contact directory and field mapping.
- Add numbering and archiving. Test contracts, invoices, service reports and warranties.
- Generate documents in batches from Excel. Offer PDF export through an optional LibreOffice container.

### Optional integrations

| Product | Planned use |
| --- | --- |
| [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) | Populate a service report from an order |
| [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) | Map form fields to template variables |
| [Portal](https://github.com/pvtarget-glitch/Bazaltix-Portal) | Publish selected files to a client |

[Development plan](ROADMAP.md#english)

## Bazaltix

[Каталог приложений · Application catalog](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

[Foundation](https://github.com/pvtarget-glitch/Bazaltix-Foundation) · [CMS](https://github.com/pvtarget-glitch/Bazaltix-CMS) · [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) · [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) · [Desk](https://github.com/pvtarget-glitch/Bazaltix-Desk) · [Portal](https://github.com/pvtarget-glitch/Bazaltix-Portal) · [Analytics](https://github.com/pvtarget-glitch/Bazaltix-Analytics) · [Monitor](https://github.com/pvtarget-glitch/Bazaltix-Monitor) · [Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub) · [Flow](https://github.com/pvtarget-glitch/Bazaltix-Flow)
