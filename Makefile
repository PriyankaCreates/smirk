PY ?= python3

.PHONY: package install test data surfaces studies spreads figures headline paper all

install:
	$(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest -q

data:              ## NSE F&O bhavcopies (NIFTY rows only) + NIFTY and India VIX closes, 2019 on
	$(PY) scripts/download_data.py --start 2019-01-01

surfaces:          ## forwards, implied vols, cleaning, SVI and SSVI for every day (about 15 min on 4 cores)
	$(PY) scripts/build_surfaces.py --workers 4

studies:           ## fit quality, India VIX rebuild, weekly straddle, 30-day VRP, smile dynamics
	$(PY) scripts/run_studies.py

spreads:           ## put-spread backtest with NSE costs, slippage and margin
	$(PY) scripts/run_spreads.py
	$(PY) scripts/make_spread_figure.py
	$(PY) scripts/run_timing.py
	$(PY) scripts/make_timing_figure.py

figures:
	$(PY) scripts/make_figures.py

headline:
	$(PY) scripts/make_headline.py

package:           ## build the smirkvol wheel and check it
	$(PY) -m build && $(PY) -m twine check dist/*

paper:             ## research note -> paper/research_note.pdf (needs pandoc + LibreOffice)
	cd paper && pandoc research_note.md -o research_note.docx --resource-path=.:.. && \
	soffice --headless --convert-to pdf research_note.docx >/dev/null && rm -f research_note.docx

all: test data surfaces studies spreads figures headline
