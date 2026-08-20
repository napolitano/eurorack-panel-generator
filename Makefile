.PHONY: validate lint repo-check test coverage build export package wiki clean

OUTPUT_DIR ?= build/drift-frontpanels
EXAMPLE := examples/drift

validate:
	PYTHONPATH=src python -m eurorack_panelgen.cli validate --panel $(EXAMPLE)/panel.yaml

lint:
	ruff check --select E9,F63,F7,F82 .
	python -m compileall -q src scripts

repo-check:
	python scripts/check_repo.py

test:
	PYTHONPATH=src python -m pytest -q

coverage:
	PYTHONPATH=src python -m pytest --cov=eurorack_panelgen --cov-report=term-missing --cov-branch

build: test
	PYTHONPATH=src python -m eurorack_panelgen.cli build \
		--panel $(EXAMPLE)/panel.yaml \
		--algorithms $(EXAMPLE)/algorithms.yaml \
		--variants $(EXAMPLE)/variants \
		--output-dir "$(OUTPUT_DIR)"

export:
	./scripts/export_kicad.sh "$(OUTPUT_DIR)"

package:
	python -m build
	python -m twine check dist/*

wiki:
	python scripts/build_wiki.py --output .wiki-build

clean:
	rm -rf build dist .wiki-build .coverage coverage.xml htmlcov
