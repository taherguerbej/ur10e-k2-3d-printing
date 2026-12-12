# make: build roadmap.pdf ; make clean: remove auxiliary files
roadmap.pdf: main.tex preamble.tex $(wildcard sections/*.tex figures/*.tex figures/img/*)
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
	cp main.pdf roadmap.pdf
clean:
	latexmk -C main.tex
.PHONY: clean
