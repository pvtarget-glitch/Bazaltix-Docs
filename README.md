<img src="assets/logo.svg" alt="Bazaltix Docs" width="72" height="72">

# Bazaltix Docs

**0.7.0** · [English](#english) · [Roadmap](ROADMAP.md) · [MIT](LICENSE) · `#F97316`

Локальный генератор документов с шаблонами Word, справочником и архивом. Для работы достаточно одного контейнера. CRM и Forms подключаются по желанию.

![Заказ-наряд с данными тестовой заявки](assets/preview.png)

## Автоматизация через Flow

Flow 0.7.0 может выпускать документ через CRM 1.1.0-beta.12. Используется существующее подключение CRM к Docs. Убедитесь, что ID шаблона разрешён в CRM_DOCS_TEMPLATES. В CRM зафиксируйте ID и версию через FLOW_DOCS_TEMPLATE. Для новой заявки используйте шаблон без обязательной суммы. [Пошаговая настройка](https://github.com/pvtarget-glitch/Bazaltix-Flow#заявка-на-обслуживание).

## Карточка клиента в Hub

Hub 0.23.0 собирает карточку клиента по заказам CRM. В поиске Ctrl+K выберите результат «Клиент». Администратор видит документы с точной связью по организации и заказу CRM. Документы с похожим названием или именем заказчика не добавляются.

Подключение через [единый вход](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) необязательно. Локальная работа сохраняется.

## Поиск в Hub 0.22.0

Документы архива по номеру, названию или заказчику. В выдаче видны номер и название. Доступ имеет назначенный администратор.

После настройки [единого входа](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) нажмите Ctrl+K в Hub, выберите приложение и отправьте запрос. Без Hub продукт работает автономно.

## Центр уведомлений Hub

В ленте видны выпущенные документы и сохранения шаблонов. Нажмите «Открыть» для перехода к записи в архиве или к редактору шаблона. Изменения шаблонов учитываются с момента обновления. Файлы, реквизиты и имена клиентов остаются в Docs.

Для подключения настройте [единый вход Hub 0.20.0](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) и назначьте локальный аккаунт. Приложение работает самостоятельно без Hub и Notify.

## Запуск

Нужны Docker с Compose v2 и OpenSSL.

```bash
git clone https://github.com/pvtarget-glitch/Bazaltix-Docs.git
cd Bazaltix-Docs
./setup.sh
```

Откройте [127.0.0.1:8100](http://127.0.0.1:8100). При первом запуске скрипт покажет пароль администратора и сохранит его в `.env`. Не публикуйте этот файл. Для обновления выполните `git pull --ff-only && ./setup.sh`. В шапке после входа видна версия.

## Первый документ

1. В справочнике сохраните исполнителя и заказчика или заполните их вручную.
2. Выберите заказ-наряд, акт, счёт или гарантийный талон. Для договора создайте свой шаблон в редакторе или загрузите DOCX.
3. Проверьте текст справа и заполните все подсвеченные поля. Нажмите «Выпустить документ».
4. Скачайте PDF и DOCX из архива. Для поиска подойдут номер, название шаблона или имя заказчика.

Номер вида `WO-2026-00001` присваивается при выпуске. Счётчик общий для всех шаблонов и продолжается в следующем году. Изменение шаблона сохраняет выпущенные файлы в прежнем виде. Дата берётся с сервера, по умолчанию в Compose задано `TZ=Europe/Moscow`.

## Свой шаблон

```text
Договор № {{doc.number}} от {{doc.date}}

Исполнитель {{company.name}}
Заказчик {{client.name}}
Услуга {{order.title}}
Модель {{device.model}}
Стоимость {{order.total}} ₽
```

Номер и дата автоматические. Остальные имена полей начинаются с латинской буквы и могут содержать цифры, точку и подчёркивание. Каждую переменную пишите внутри одного абзаца. До 40 разных полей, 250 подстановок, 30 000 символов шаблона. Примеры документов адаптируйте под свои реквизиты и условия.

- **DOCX** до 3 МиБ. Используйте доверенные шаблоны с обычными абзацами, таблицами и колонтитулами. Внешние ссылки, макросы, поля Word, текстовые блоки и исправления не поддерживаются. Для правок загрузите новую версию. Исходные изображения и метаданные могут остаться в файле.
- **PDF** создаётся локально из текста в собственной вёрстке A4. Таблицы выводятся как последовательность значений, картинки и стили Word в PDF не переносятся. Для точного оформления откройте готовый DOCX в офисном редакторе.

## Пакетный выпуск из Excel

1. Выберите шаблон и раскройте «Пакетный выпуск из Excel». Скачайте образец XLSX для этого шаблона.
2. Заполните все столбцы под заголовками. Их можно переставлять. Сохраните один лист, до 50 строк данных и до 2 МБ. Не используйте формулы. Номера телефонов и коды с ведущими нулями вводите как текст.
3. При необходимости добавьте оформление до проверки. Загрузите книгу и нажмите «Проверить таблицу». Сверьте количество строк, первую и последнюю записи. Ручные поля не участвуют.
4. Подтвердите выпуск. Браузер скачает ZIP с двумя файлами на каждую строку. Каждый документ сохранится в архиве Docs. При ошибке выпуска вся операция откатывается. Если ZIP превысит 64 МиБ, разделите книгу на части.

### Оформление

В разделе «Логотип, подпись и печать» можно добавить до трёх PNG или JPEG по 768 КиБ и до 8 Мп каждый. Логотип размещается в начале, подпись и печать в конце. Предпросмотр показывает только текст. Картинки применяются ко всей пачке и сбрасываются после выпуска или смены шаблона. Они остаются внутри архивных файлов, откуда их можно извлечь. Используйте только разрешённые изображения. Графическая подпись не является электронной подписью.

### Дополнительный PDF через LibreOffice

Добавьте строку `OFFICE=true` в существующий `.env` и выполните `./setup.sh`. В архиве появится кнопка «PDF · LibreOffice». Она создаёт файл по запросу из сохранённого DOCX, включая таблицы и картинки. Вёрстка зависит от доступных шрифтов и совместимости Word. Стандартный PDF в архиве и ZIP остаётся прежним.

Конвертер запускается в отдельной внутренней сети без опубликованных портов. Чтобы отключить его, выполните `docker compose -f compose.yaml -f compose.office.yaml stop converter`, удалите строку `OFFICE=true` и повторите `./setup.sh`. Для установки без Docker можно запустить `BIND=127.0.0.1 python converter/server.py` с установленным soffice и передать Docs переменную `CONVERTER_URL=http://127.0.0.1:8200`. Используйте доверенные шаблоны и не открывайте порт конвертера в интернет.

## Подключение Bazaltix

После первого запуска добавьте в существующий `.env` нужные строки. Проверьте имена сетей командой `docker network ls`. Запустите связанные приложения до повторного вызова `./setup.sh`.

```dotenv
CRM_NETWORK=bazaltix-crm_default
FORMS_NETWORK=bazaltix-forms_default
```

Для отдельных серверов вместо сетей укажите `CRM_URL` или `FORMS_URL` с HTTPS без суффикса `/api`. Адрес должен быть доступен контейнеру. Указывайте только подконтрольные адреса. Проверьте их перед входом. Docs передаёт введённые данные для входа соответствующему сервису, держит токены в памяти до 15 минут и не записывает пароли источников в базу.

- **Forms**. Откройте «Импорт из CRM и Forms», войдите в Forms, выберите форму и ответ, проверьте соответствие полей. Чтобы повторно использовать выбор, отметьте «Запомнить для этой формы и шаблона». Сохраняются идентификаторы полей, включая пропущенные, без значений ответов. Файлы не копируются. Если ответ содержит ID созданного заказа, доступна кнопка «Заполнить из заказа».
- **CRM**. Войдите с почтой и паролем CRM. Выберите доступный заказ. Цена подставляется владельцу, если задана в финансах заказа. Проверьте сумму и реквизиты до выпуска. Импорт нового ответа или заказа заменяет заполненные поля, кроме исполнителя.

### Выпуск из карточки CRM

Владелец организации в CRM 1.1.0-beta.4 может выпускать документы, не открывая отдельную вкладку Docs. Оба приложения по-прежнему работают без Hub и без этой связи. Перед обновлением сохраните копии обеих баз. Для уже работающих стандартных установок с одной организацией и соседними каталогами выполните

```bash
cd ~/Projects/Bazaltix-Docs &&
git pull --ff-only &&
git -C ../Bazaltix-CRM pull --ff-only &&
python3 link_crm.py enable
```

Команда читает ID организации из работающего PostgreSQL, создаёт отдельный ключ в обоих .env, подключает Docs к сети CRM и пересобирает оба приложения. После ошибки сборки устраните её и повторите команду. Храните .env и копии в закрытом месте. Команда `python3 link_crm.py disable` отключает прямой выпуск, сохраняя архив и сеть для прежнего импорта.

Для ручной настройки создайте отдельный ключ командой `openssl rand -hex 32`. Укажите одинаковый CRM_DOCS_KEY в двух .env. В CRM задайте CRM_DOCS_ORG с UUID одной организации и CRM_DOCS_URL с адресом сервиса без пути, например `http://docs:8100` в общей сети или HTTPS для другого сервера. Для стандартного локального подключения в Docs нужен CRM_NETWORK=bazaltix-crm_default. Пересоздайте контейнеры. При нескольких организациях выбирайте привязку вручную.

В Docs переменная CRM_DOCS_TEMPLATES задаёт разрешённые ID через запятую без пробелов. По умолчанию это 1,2,3,4. Проверьте их содержимое перед включением. Ключ даёт доступ к выпуску и скачиванию связанных документов через API. Не передавайте его браузеру и не используйте один экземпляр Docs для независимых организаций. Администратор Docs видит все выпущенные документы.

В CRM сохраните заказ, откройте его заново и раскройте **Bazaltix Docs**. Выберите шаблон, проверьте поля и нажмите **Выпустить PDF и DOCX**. Правки полей действуют только для документа. Список показывает последние 50 выпусков из этой карточки. Ранее выпущенные вручную файлы остаются в архиве Docs.

### Переход по ссылке без прямого выпуска

В CRM 1.1.0-beta.2 можно перейти из карточки сохранённого заказа. Раскройте Bazaltix Docs и проверьте адрес. В Docs выберите шаблон, нажмите «Заполнить выбранный шаблон» и войдите в CRM. Ссылка содержит только ID заказа. Документ создаётся после вашего подтверждения.

Импорт запускается вручную. Docs не отправляет документы обратно и сохраняет локальный архив при отключении источников.

## Хранение и проверка

Один администратор, один процесс Uvicorn. Сессия Docs действует до 12 часов или до перезапуска. Установка по умолчанию слушает только loopback. Для удалённого доступа используйте защищённую сеть и HTTPS. Шаблоны, контакты и оба файла каждого документа хранятся без шифрования в SQLite в томе `documents`. Ограничьте доступ к диску и копиям. Удаление тома уничтожит архив.

Для резервной копии остановите запись и скопируйте весь каталог данных в новую папку.

```bash
backup="$HOME/docs-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -m 700 "$backup" && docker compose stop docs && docker compose cp docs:/app/data/. "$backup/"
docker compose start docs
```

Проверка сервера через `curl -fsS http://127.0.0.1:8100/api/health`. Манифест доступен по `/.well-known/bazaltix.json`.

Для разработки под Linux нужны Python 3.12 и fonts-dejavu-core.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
export ADMIN_PASSWORD="$(openssl rand -hex 16)"
printf '%s\n' "$ADMIN_PASSWORD"
uvicorn main:app --host 127.0.0.1 --port 8100
```

## English

For running sibling installations with a single CRM organization, run `python3 link_crm.py enable` in Docs after updating both repositories. This pairs the services and rebuilds them. The CRM owner can issue and download PDF and DOCX files in a saved order. Use `python3 link_crm.py disable` to revoke direct issuance without deleting the archive.

Bazaltix Docs is a standalone, single-admin template generator with a Russian interface. Run `./setup.sh` with Docker Compose v2 and OpenSSL, then open [localhost:8100](http://127.0.0.1:8100) with the generated password. Keep `.env` private and back up the entire `/app/data` volume.

Create a text template or upload a trusted DOCX up to 3 MiB. Fill placeholders manually, use saved contacts or optionally import a Forms submission or CRM order. Issuing a document archives both formats with a shared serial number. DOCX keeps the template layout. The default PDF uses an independent A4 layout. Download the XLSX sample to issue up to 50 documents in a single ZIP. Optional artwork applies to the whole batch. Set OFFICE=true in .env and run ./setup.sh for on-demand LibreOffice conversion from the archive. CRM 1.1.0-beta.2 supports order links. Forms mappings can be saved per template.

## Bazaltix

[Каталог приложений · Application catalog](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

[Foundation](https://github.com/pvtarget-glitch/Bazaltix-Foundation) · [CMS](https://github.com/pvtarget-glitch/Bazaltix-CMS) · [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) · [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) · [Desk](https://github.com/pvtarget-glitch/Bazaltix-Desk) · [Portal](https://github.com/pvtarget-glitch/Bazaltix-Portal) · [Analytics](https://github.com/pvtarget-glitch/Bazaltix-Analytics) · [Monitor](https://github.com/pvtarget-glitch/Bazaltix-Monitor) · [Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub) · [Flow](https://github.com/pvtarget-glitch/Bazaltix-Flow)


## Единый вход через Bazaltix Hub

По умолчанию выключен. Для подключения используйте [инструкцию Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) и команду `python3 pair.py enable docs` в каталоге Hub. Единственная роль admin даёт полный доступ к документам и шаблонам. Билет действует 30 секунд и используется один раз. Сеанс продукта действует до 15 минут. Локальный вход продолжает работать при остановке Hub. Не публикуйте .env и резервные копии.

Optional [Hub sign-in](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) is disabled by default. Local authentication remains independent. Hub grants an existing local identity for up to 15 minutes.
