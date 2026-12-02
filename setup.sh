set -e

echo "Starting MariaDB container..."
docker compose up -d --wait

echo "Waiting for MariaDB to be ready..."
until docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" -e "SELECT 1;" > /dev/null 2>&1; do
  sleep 2
done

echo "Loading schema and seed..."
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/schema.sql
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/seed.sql

echo "Running query experiments..."
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/queries.sql
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/bad-plan.sql
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/histograms.sql
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/costs.sql
docker compose exec -T mariadb mariadb -u root -p"${DB_ROOT_PASSWORD:-rootpass}" optworkbench < sql/context-recorder.sql

echo "Running benchmarks..."
python scripts/run_benchmarks.py

echo "Running plan comparison..."
python scripts/compare_plans.py

echo "Running tests..."
python -m pytest tests/ -v

echo "Setup complete."
