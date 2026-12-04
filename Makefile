# Shortcuts. Every target is one command you can also type by hand.
.PHONY: up load test run report all down

up:        ## start both MariaDB servers
	docker compose up -d --wait

load:      ## create the shop database and load ~2.1M rows
	python load_data.py

test:      ## unit tests (database tests are skipped if no server runs)
	python -m pytest -q

run:       ## all six experiments -> results/$(MACHINE)/results.json
	python run_all.py --machine $(or $(MACHINE),my-machine)

report:    ## tables, charts and README block from the results
	python make_report.py --machine $(or $(MACHINE),my-machine)

all: up load test run report

down:      ## stop the servers (data volumes are kept)
	docker compose down
