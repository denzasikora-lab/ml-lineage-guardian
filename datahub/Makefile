PYTHON ?= python3
PIP ?= $(PYTHON) -m pip
DATAHUB ?= datahub

.PHONY: install core-up smoke

install:
	$(PIP) install -r requirements.txt

core-up:
	$(DATAHUB) docker quickstart

smoke:
	cd ../backend && DATAHUB_LIVE_SMOKE=1 $(PYTHON) -m unittest tests.test_datahub_live_smoke -v
