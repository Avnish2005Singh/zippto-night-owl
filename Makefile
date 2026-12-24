.PHONY: install analyze test clean

install:
	python -m pip install -r requirements.txt

analyze:
	python src/analyze.py

test:
	python -m unittest discover -s tests -v

clean:
	rm -f outputs/*.csv outputs/*.json outputs/*.png outputs/*.md
	rm -f reports/*.html reports/*.pdf reports/*.xlsx
