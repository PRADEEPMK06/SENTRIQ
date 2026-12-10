#!/bin/sh
set -eu

SECRET_DIR=/run/sentriq-secrets
KUBECONFIG_DIR=/run/sentriq
mkdir -p "$KUBECONFIG_DIR"

if [ -z "${JWT_SECRET:-}" ] && [ -s "$SECRET_DIR/jwt_secret" ]; then
  JWT_SECRET="$(cat "$SECRET_DIR/jwt_secret")"
  export JWT_SECRET
fi

if [ -z "${DATABASE_URL:-}" ] && [ -s "$SECRET_DIR/database_password" ]; then
  DATABASE_PASSWORD="$(cat "$SECRET_DIR/database_password")"
  export DATABASE_PASSWORD
  DATABASE_PASSWORD_URL="$(python -c 'import os; from urllib.parse import quote; print(quote(os.environ["DATABASE_PASSWORD"], safe=""))')"
  DATABASE_URL="postgresql+psycopg://sentriq:${DATABASE_PASSWORD_URL}@postgres:5432/sentriq"
  export DATABASE_URL
fi

if [ -z "${ADMIN_PASSWORD:-}" ] && [ -s "$SECRET_DIR/admin_password" ]; then
  ADMIN_PASSWORD="$(cat "$SECRET_DIR/admin_password")"
  export ADMIN_PASSWORD
  if [ -f "$SECRET_DIR/admin_password_generated" ] && [ ! -f "$SECRET_DIR/admin_password_printed" ]; then
    printf 'SENTRIQ initial admin password (change it at first login): %s\n' "$ADMIN_PASSWORD"
    : > "$SECRET_DIR/admin_password_printed"
    chmod 600 "$SECRET_DIR/admin_password_printed"
  fi
fi

host_config=/run/host-kubeconfig
source_config=
if [ -f "$host_config" ]; then
  source_config="$host_config"
elif [ -d "$host_config" ]; then
  for candidate in "$host_config/config" "$host_config/kubeconfig"; do
    if [ -f "$candidate" ]; then
      source_config="$candidate"
      break
    fi
  done
fi

if [ -n "$source_config" ]; then
  if python -m app.scripts.prepare_kubeconfig "$source_config" "$KUBECONFIG_DIR/config"; then
    export KUBECONFIG="$KUBECONFIG_DIR/config"
  else
    kubeconfig_status=$?
    if [ "$kubeconfig_status" -eq 2 ]; then
      unset KUBECONFIG || true
    else
      exit "$kubeconfig_status"
    fi
  fi
else
  printf '%s\n' 'No host kubeconfig found; cluster checks will report setup instructions.'
  unset KUBECONFIG || true
fi

python -m alembic upgrade head
python -m app.scripts.seed
exec "$@"
