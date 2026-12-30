<img src="assets/logo.svg" alt="Bazaltix Docs" width="72" height="72">

# Bazaltix Docs

**0.1.0** · [English](#english) · [Roadmap](ROADMAP.md) · [MIT](LICENSE) · `#F97316`

Локальный генератор документов с шаблонами Word, справочником и архивом. Для работы достаточно одного контейнера. CRM и Forms подключаются по желанию.

![Заказ-наряд с данными тестовой заявки](assets/preview.png)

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

## Подключение Bazaltix

После первого запуска добавьте в существующий `.env` нужные строки. Проверьте имена сетей командой `docker network ls`. Запустите связанные приложения до повторного вызова `./setup.sh`.

```dotenv
CRM_NETWORK=bazaltix-crm_default
FORMS_NETWORK=bazaltix-forms_default
```

Для отдельных серверов вместо сетей укажите `CRM_URL` или `FORMS_URL` с HTTPS без суффикса `/api`. Адрес должен быть доступен контейнеру. Указывайте только подконтрольные адреса. Проверьте их перед входом. Docs передаёт введённые данные для входа соответствующему сервису, держит токены в памяти до 15 минут и не записывает пароли источников в базу.

- **Forms**. Откройте «Импорт из CRM и Forms», войдите в Forms, выберите форму и ответ, проверьте соответствие полей. Файлы не копируются. Если ответ содержит ID созданного заказа, доступна кнопка «Заполнить из заказа».
- **CRM**. Войдите с почтой и паролем CRM. Выберите доступный заказ. Цена подставляется владельцу, если задана в финансах заказа. Проверьте сумму и реквизиты до выпуска. Импорт нового ответа или заказа заменяет заполненные поля, кроме исполнителя.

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

Bazaltix Docs is a standalone, single-admin template generator with a Russian interface. Run `./setup.sh` with Docker Compose v2 and OpenSSL, then open [localhost:8100](http://127.0.0.1:8100) with the generated password. Keep `.env` private and back up the entire `/app/data` volume.

Create a text template or upload a trusted DOCX up to 3 MiB. Fill placeholders manually, use saved contacts or optionally import a Forms submission or CRM order. Issuing a document archives both formats with a shared serial number. DOCX keeps the template layout. PDF uses a separate text-only A4 layout. Excel batches and LibreOffice conversion are on the [roadmap](ROADMAP.md#english).

## Bazaltix

[Каталог приложений · Application catalog](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

[Foundation](https://github.com/pvtarget-glitch/Bazaltix-Foundation) · [CMS](https://github.com/pvtarget-glitch/Bazaltix-CMS) · [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) · [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) · [Desk](https://github.com/pvtarget-glitch/Bazaltix-Desk) · [Portal](https://github.com/pvtarget-glitch/Bazaltix-Portal) · [Analytics](https://github.com/pvtarget-glitch/Bazaltix-Analytics) · [Monitor](https://github.com/pvtarget-glitch/Bazaltix-Monitor) · [Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub) · [Flow](https://github.com/pvtarget-glitch/Bazaltix-Flow)
