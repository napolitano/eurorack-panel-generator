.PHONY: validate lint repo-check source-docs test coverage build export package wiki docs clean

OUTPUT_DIR ?= build/drift-frontpanels
EXAMPLE := examples/drift

validate:
	PYTHONPATH=src python -m eurorack_panelgen.cli validate --panel $(EXAMPLE)/panel.yaml

lint:
	python -m compileall -q src scripts panelgen.py
	ruff check src tests scripts panelgen.py
	python scripts/check_source_docs.py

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

docs:
	doxygen Doxyfile
	python scripts/postprocess_doxygen.py build/doxygen/html

clean:
	rm -rf build dist .wiki-build .coverage coverage.xml htmlcov
