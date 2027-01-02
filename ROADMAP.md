# Bazaltix Docs · Roadmap

0.7.0 · Карточка клиента в Hub. Администратор видит документы с точной связью по организации и заказу CRM. Документы с похожим названием или именем заказчика не добавляются.

0.6.0 · Поиск в Hub 0.22.0. Документы архива по номеру, названию или заказчику. В выдаче видны номер и название. Доступ имеет назначенный администратор.

0.5.0 · Личная лента Hub. В ленте видны выпущенные документы и сохранения шаблонов. Нажмите «Открыть» для перехода к записи в архиве или к редактору шаблона. Изменения шаблонов учитываются с момента обновления. Файлы, реквизиты и имена клиентов остаются в Docs.

[README](README.md) · [English](#english) · [Bazaltix](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

В 0.4.0 владелец CRM может выпускать и скачивать PDF и DOCX из заказа.

В 0.2.0 добавлены пакетный выпуск, изображения, дополнительный PDF через LibreOffice, сохранение сопоставлений Forms и переход из CRM.

- [x] **1.** Загрузить шаблон DOCX, обнаружить переменные и заполнить их вручную.
- [x] **2.** Добавить реквизиты организаций, справочник контрагентов и сопоставление полей.
- [x] **3.** Ввести нумерацию и архив. Проверить договоры, счета, акты и гарантийные талоны.
- [x] **4.** Сформировать документы пакетом из Excel. Вынести экспорт PDF через LibreOffice в отдельный необязательный контейнер.
- [x] **5.** Проверить сохранение таблиц и оформления, обработку пропусков и работу DOCX без конвертера.

### Сценарий приёмки

Юрист загружает договор с переменной `{{client.name}}`, выбирает контрагента, проверяет подстановки и сохраняет итоговый документ в архиве.

Сначала проверить этот сценарий без дополнительных интеграций. После отключения связанного сервиса локальные данные должны оставаться доступными.

## English

Version 0.4.0 adds scoped issuance and downloads from CRM orders.

Version 0.2.0 adds batches, images, optional LibreOffice conversion, saved Forms mappings and links from CRM.

- [x] **1.** Upload a DOCX template, detect variables and fill them in manually.
- [x] **2.** Add company details, a contact directory and field mapping.
- [x] **3.** Add numbering and archiving. Test contracts, invoices, service reports and warranties.
- [x] **4.** Generate documents in batches from Excel. Offer PDF export through an optional LibreOffice container.
- [x] **5.** Verify table layouts, formatting, missing values and DOCX generation without the converter.

### Acceptance scenario

A lawyer uploads a contract containing `{{client.name}}`, selects a contact, reviews the substitutions and archives the completed document.

Verify the standalone scenario before enabling any optional integration. After disconnecting a partner, local data must remain accessible.
