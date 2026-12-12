# make : compile le rapport -> report.pdf ; make zip : archive des sources ; make clean
report.pdf: main.tex preamble.tex references.bib $(wildcard chapters/*.tex appendices/*.tex tables/*.tex figures/architecture/*.tex)
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
	cp main.pdf report.pdf
zip: report.pdf
	rm -f ../plan_A_feasibility.zip
	cd .. && zip -qr plan_A_feasibility.zip plan_A_feasibility -x '*.aux' '*.log' '*.bbl' '*.bcf' '*.blg' '*.fls' '*.fdb_latexmk' '*.out' '*.toc' '*.lof' '*.lot' '*.run.xml' '*SAVE-ERROR' '*/main.pdf' '*__pycache__*'
clean:
	latexmk -C main.tex
.PHONY: zip clean
