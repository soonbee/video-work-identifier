# Shortcuts for the steps in docs/getting-started.md.
#   make setup      create .venv (Python 3.11) and install everything
#   make smoke      synthetic videos -> full pipeline (no download, ~1 min)
#   make blender    Blender open movies -> full pipeline (~520 MB download)

PYTHON ?= python3.11
VENV   ?= .venv
PY     := $(abspath $(VENV))/bin/python
MODEL  ?= MobileNetV3Large
SPEC   ?= experiments/smoke.yaml
IMAGE  ?= siselector-pipeline

export TF_CPP_MIN_LOG_LEVEL ?= 2

.PHONY: help setup test model smoke-data smoke blender-data blender run docker clean-outputs clean-env

help:
	@sed -n '1,5p' Makefile | sed 's/^# \{0,1\}//'
	@echo "Other targets: test model run docker clean-outputs clean-env (see docs/getting-started.md)"

setup:
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e "lib/siselector[test]" -r pipeline/requirements.txt

test:
	cd lib/siselector && $(PY) -m pytest -q

model:
	$(PY) tools/build_model.py $(MODEL)

smoke-data:
	$(PY) tools/dataset.py synthetic
	$(PY) tools/dataset.py clips data/raw/synth_testsrc data/raw/synth_mandelbrot data/raw/synth_life data/raw/synth_cellauto

smoke: model smoke-data
	$(PY) pipeline/run_local.py experiments/smoke.yaml

blender-data:
	$(PY) tools/dataset.py download
	$(PY) tools/dataset.py clips data/raw/big_buck_bunny data/raw/tears_of_steel data/raw/elephants_dream

blender: model blender-data
	$(PY) pipeline/run_local.py experiments/blender.yaml

run:
	$(PY) pipeline/run_local.py $(SPEC)

docker:
	docker build -f deploy/docker/Dockerfile -t $(IMAGE) .

clean-outputs:
	rm -rf data/interim data/processed reports

# Undo `make setup`: remove the virtual environment and build/test leftovers.
# models/ and data/ are not touched.
clean-env:
	@case "$(VENV)" in ""|"/"|"."|"..") echo "refusing to delete VENV='$(VENV)'"; exit 1;; esac
	rm -rf "$(VENV)"
	rm -rf lib/siselector/build lib/siselector/src/*.egg-info lib/siselector/.pytest_cache
	find lib pipeline tools predict inference -type d -name __pycache__ -prune -exec rm -rf {} +
