#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if [ ! -e .env ]; then
  password=$(openssl rand -hex 16)
  (set -C; printf 'ADMIN_PASSWORD=%s\n' "$password" > .env)
  printf 'Пароль администратора (сохранён в .env)  %s\n' "$password"
fi
set -- -f compose.yaml
if grep -q '^CRM_NETWORK=.' .env; then set -- "$@" -f compose.crm.yaml; fi
if grep -q '^FORMS_NETWORK=.' .env; then set -- "$@" -f compose.forms.yaml; fi
if grep -q "^OFFICE=true$" .env; then set -- "$@" -f compose.office.yaml; fi
docker compose "$@" up -d --build
