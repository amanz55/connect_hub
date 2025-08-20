#!/bin/bash

# bootstrap.sh - A script to handle Alembic migrations with optional --skip-gen

set -e

SKIP_GEN=false

if [[ "$1" == "--skip-gen" ]]; then
  SKIP_GEN=true
fi

echo "🚀 Starting Alembic bootstrap..."

if [[ "$SKIP_GEN" == false ]]; then
  echo "📝 Enter a message for the migration (e.g. 'add posts table'):"
  read -r MIGRATION_MSG
  if [[ -z "$MIGRATION_MSG" ]]; then
    echo "❌ Migration message cannot be empty."
    exit 1
  fi
  echo "📦 Generating migration with message: '$MIGRATION_MSG'..."
  alembic revision --autogenerate -m "$MIGRATION_MSG"
  echo "✅ Migration generated."
else
  echo "⏩ Skipping migration generation."
fi

echo "⬆️  Upgrading to latest revision..."
alembic upgrade head

echo "🎉 Alembic migration completed successfully!"
