PYTHON ?= python3
CC ?= cc
CFLAGS ?= -O2 -g
HOST_FLAGS = -std=c99 -Wall -Wextra -Werror -pedantic
PROOFS ?= dist/proofs
FONT_ARG = $(if $(FONT),--font "$(FONT)")
.PHONY: check contracts proofs demo-host k3-probe page-demo package-m1 test-m1
check:
	$(PYTHON) tools/check_bootstrap.py

contracts: check
	$(PYTHON) -m unittest discover -s tests/contracts -v
	$(PYTHON) tools/validate_contracts.py story contracts/examples/story.json
	$(PYTHON) tools/validate_contracts.py pack contracts/examples/pack.json
	$(PYTHON) tools/validate_contracts.py save contracts/examples/save.json

proofs:
	$(PYTHON) tools/render.py --out "$(PROOFS)" $(FONT_ARG)

dist/host/page-demo: src/host/page_demo.c src/core/m1.c src/core/m1.h
	mkdir -p dist/host
	$(CC) $(CPPFLAGS) $(CFLAGS) $(HOST_FLAGS) src/core/m1.c src/host/page_demo.c -o $@

demo-host: proofs dist/host/page-demo
	dist/host/page-demo --pages "$(PROOFS)" --script tests/fixtures/m1-demo.txt

k3-probe:
	sh tools/build-k3.sh probe dist/k3/probe

page-demo:
	sh tools/build-k3.sh page-demo dist/k3/page-demo src/app/k3_demo.c src/core/m1.c

package-m1: proofs k3-probe page-demo
	$(PYTHON) tools/package_m1.py --proofs "$(PROOFS)" --output dist/m1

test-m1: contracts demo-host
	$(PYTHON) tests/acceptance/replay_m1.py --binary dist/host/page-demo
	$(PYTHON) -m unittest discover -s tests/render -v
	$(PYTHON) tests/test_host_preview.py
	$(PYTHON) -m unittest discover -s tests/acceptance -v
	@if [ "$$(uname -s)" = Linux ]; then sh tests/k3/run.sh; else printf '%s\n' 'SKIP Linux-only evdev and launcher host simulations'; fi
