PYTHON ?= python3
PIP ?= $(PYTHON) -m pip
DATAHUB ?= datahub

.PHONY: install core-up

install:
	$(PIP) install -r requirements.txt

core-up:
	$(DATAHUB) docker quickstart
