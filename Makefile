.PHONY: setup check smoke e2e
setup:
	bash scripts/setup-kind.sh

check:
	python3 -m unittest discover -s tests -v
	python3 -m scripts.verify evidence
	helm lint chart
	helm template lab chart --set active=candidate >/dev/null
	! helm template lab chart --set active=invalid >/dev/null 2>&1
	bash -n scripts/lab.sh
	bash -n scripts/setup-kind.sh

smoke: check
	bash scripts/lab.sh --samples 20

e2e: check
	bash scripts/lab.sh --samples 200
