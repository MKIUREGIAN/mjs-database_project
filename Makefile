.PHONY: setup ingest query eval test clean

setup:
	python -m pip install --upgrade pip
	python -m pip install -r requirements.txt
	python -m src.ingest --setup

ingest:
	python -m src.ingest --limit 300

query:
	python -m src.cli query "$(QUESTION)" --k 10

eval:
	python eval/run_eval.py --k 10 --runs 5

test:
	python -m pytest -q

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
