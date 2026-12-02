set -e

DB_USER="${DB_USER:-root}"
DB_PASS="${DB_ROOT_PASSWORD:-rootpass}"
DB_NAME="${DB_NAME:-optworkbench}"

echo "Creating database if not exists..."
docker compose exec -T mariadb mariadb -u root -p"$DB_PASS" -e "CREATE DATABASE IF NOT EXISTS $DB_NAME;"

echo "Loading schema..."
docker compose exec -T mariadb mariadb -u root -p"$DB_PASS" "$DB_NAME" < sql/schema.sql

echo "Loading seed..."
docker compose exec -T mariadb mariadb -u root -p"$DB_PASS" "$DB_NAME" < sql/seed.sql

echo "Verifying row counts..."
docker compose exec -T mariadb mariadb -u root -p"$DB_PASS" "$DB_NAME" -e "
SELECT 'events' AS tbl, COUNT(*) AS n FROM events
UNION ALL SELECT 'event_tags', COUNT(*) FROM event_tags
UNION ALL SELECT 'daily_summary', COUNT(*) FROM daily_summary;"
