# Shared Fedora Copr make_srpm entrypoint for all packages in baileyrepo.
#
# Copr invokes this from the configured package subdirectory as:
#   make -f <repo_root>/.copr/Makefile srpm outdir="<outdir>" spec="<spec>"
#
# It also works locally:
#   cd packages/nym-vpn-client && make -f ../../.copr/Makefile srpm outdir=/tmp/srpm

SHELL := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c

outdir ?= $(CURDIR)

.PHONY: srpm
srpm:
	@if ! command -v rpmbuild >/dev/null 2>&1 || ! command -v spectool >/dev/null 2>&1; then \
		dnf -y install rpm-build rpmdevtools; \
	fi
	@spec_file="$(spec)"; \
	if [[ -z "$$spec_file" || -d "$$spec_file" ]]; then \
		search_dir="$${spec_file:-$(CURDIR)}"; \
		shopt -s nullglob; \
		specs=("$$search_dir"/*.spec); \
		if [[ "$${#specs[@]}" -ne 1 ]]; then \
			echo "Error: expected exactly 1 .spec file in $$search_dir, found $${#specs[@]}" >&2; \
			exit 1; \
		fi; \
		spec_file="$${specs[0]}"; \
	fi; \
	spec_file="$$(realpath "$$spec_file")"; \
	spec_dir="$$(dirname "$$spec_file")"; \
	mkdir -p "$(outdir)"; \
	sourcedir="$$(mktemp -d)"; \
	trap 'rm -rf "$$sourcedir"' EXIT; \
	echo "Building SRPM from $$spec_file (sources: $$spec_dir -> $(outdir))"; \
	cp -a "$$spec_dir"/. "$$sourcedir"/; \
	spectool -g -C "$$sourcedir" "$$spec_file"; \
	if [[ -f "$$sourcedir/checksums.sha256" ]]; then \
		echo "Verifying downloaded source checksums..."; \
		(cd "$$sourcedir" && sha256sum -c checksums.sha256); \
	fi; \
	rpmbuild -bs \
		--define "_sourcedir $$sourcedir" \
		--define "_srcrpmdir $(outdir)" \
		"$$spec_file"
