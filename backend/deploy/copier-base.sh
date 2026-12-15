#!/usr/bin/env bash
# Copie la base locale (Docker) vers la base de production, pour la première mise en ligne.
#
#   TARGET_URL='postgresql://…?sslmode=require' bash backend/deploy/copier-base.sh
#
# TARGET_URL : la chaîne SANS pooler (Neon : DATABASE_URL_UNPOOLED dans les variables du projet Vercel).
# La base locale doit tourner (docker compose up -d dans backend/). Rien n'est installé sur la machine :
# pg_dump et pg_restore viennent de l'image postgis/postgis:17-3.5.
#
# Seul le schéma public est copié (tables Django, versions, corrections). Les extensions tiger et
# topology que l'image locale ajoute ne sont pas copiées : la production n'a besoin que de postgis.
# Le script refuse d'écraser une base qui contient déjà les tables de l'app (FORCE=1 pour forcer,
# ce qui remplace aussi les corrections saisies en production).
set -euo pipefail
: "${TARGET_URL:?TARGET_URL manquante}"

MSYS_NO_PATHCONV=1 docker run --rm -i --network babi-transit_default \
  -e TARGET_URL -e FORCE="${FORCE:-0}" -e PGPASSWORD=dev-only-password \
  postgis/postgis:17-3.5 bash -s <<'EOF'
set -euo pipefail
existing=$(psql "$TARGET_URL" -tAc "select to_regclass('public.transport_stop') is not null")
if [ "$existing" = "t" ] && [ "$FORCE" != "1" ]; then
  echo "La base cible contient déjà les tables de l'app. Rien n'est copié (FORCE=1 pour écraser)." >&2
  exit 1
fi
pg_dump -h db -U babitransit -Fc --no-owner --no-acl --schema=public babitransit -f /tmp/bt.dump
psql "$TARGET_URL" -qc "create extension if not exists postgis"
clean=""; [ "$existing" = "t" ] && clean="--clean --if-exists"
# Le schéma public existe déjà dans toute base neuve : on retire sa création (et son commentaire) de la liste.
pg_restore -l /tmp/bt.dump | grep -v -E " SCHEMA - public | COMMENT - SCHEMA public " > /tmp/bt.list
pg_restore -d "$TARGET_URL" --no-owner --no-acl $clean -L /tmp/bt.list /tmp/bt.dump
psql "$TARGET_URL" -tAc "select 'arrêts copiés : ' || count(*) from transport_stop"
EOF
