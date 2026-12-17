#!/usr/bin/env python3
"""Check upstream nymtech/nym-vpn-client for new stable Linux releases and update packaging."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

UPSTREAM_REPO = "nymtech/nym-vpn-client"
RELEASES_API = f"https://api.github.com/repos/{UPSTREAM_REPO}/releases?per_page=30"
RAW_BASE = f"https://raw.githubusercontent.com/{UPSTREAM_REPO}"

STABLE_TAG_RE = re.compile(r"^nym-vpn-v([0-9]+)\.([0-9]+)\.([0-9]+)$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

UPSTREAM_ASSETS = {
    "nym-vpnd.service": "nym-vpn-core/crates/nym-vpnd/linux/unit-scripts/nym-vpnd.service",
    "nym-vpn.conf": "nym-vpn-core/crates/nym-vpnd/linux/sysusers.d/nym-vpn.conf",
    "nym-vpn.desktop": "nym-vpn-app/.pkg/app.desktop",
    "nym-vpn.svg": "nym-vpn-app/.pkg/icon.svg",
    "LICENSE": "LICENSE",
}


def required_linux_files(version: str) -> list[str]:
    return [
        f"nym-vpn-core-v{version}_linux_x86_64.tar.gz",
        f"nym-vpn-core-v{version}_linux_aarch64.tar.gz",
        f"nym-vpn_{version}_linux_x64",
        f"nym-vpn_{version}_linux_arm64",
    ]


def http_get(url: str, accept: str | None = None) -> bytes:
    headers = {"User-Agent": "baileyrepo-updater/1.0"}
    if accept:
        headers["Accept"] = accept
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and ("api.github.com" in url or "github.com" in url):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def parse_version(ver: str) -> tuple[int, int, int]:
    parts = ver.strip().split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"Unsupported version format: {ver!r}")
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def find_latest_stable_linux_release() -> tuple[str, str, dict[str, str]]:
    """Return (version, tag_name, asset_download_urls) for the latest stable Linux release."""
    raw = http_get(RELEASES_API, accept="application/vnd.github+json")
    releases = json.loads(raw.decode("utf-8"))

    candidates: list[tuple[tuple[int, int, int], str, str, dict[str, str]]] = []
    for rel in releases:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        tag = rel.get("tag_name", "")
        match = STABLE_TAG_RE.match(tag)
        if not match:
            continue

        version = ".".join(match.groups())
        ver_tuple = tuple(int(g) for g in match.groups())
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}

        needed = required_linux_files(version) + ["checksums.txt"]
        if not all(name in assets for name in needed):
            # Skip platform-specific hotfix releases (e.g. Android-only or Windows-only).
            continue

        candidates.append((ver_tuple, version, tag, assets))

    if not candidates:
        raise RuntimeError(f"No qualifying stable Linux releases found in {UPSTREAM_REPO}")

    candidates.sort(key=lambda item: item[0], reverse=True)
    _, version, tag, assets = candidates[0]
    return version, tag, assets


def read_current_version(spec_path: Path) -> str:
    content = spec_path.read_text(encoding="utf-8")
    match = re.search(r"^Version:\s+(\S+)\s*$", content, re.MULTILINE)
    if not match:
        raise RuntimeError(f"Could not find Version: field in {spec_path}")
    return match.group(1)


def parse_checksums(checksums_text: str, filenames: list[str]) -> list[tuple[str, str]]:
    by_name: dict[str, str] = {}
    for line in checksums_text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest, fname = parts[0].lower(), parts[-1].lstrip("*")
        if SHA256_RE.match(digest):
            by_name[fname] = digest

    result: list[tuple[str, str]] = []
    missing = [f for f in filenames if f not in by_name]
    if missing:
        raise RuntimeError(f"checksums.txt is missing expected Linux artifacts: {missing}")
    for fname in filenames:
        result.append((by_name[fname], fname))
    return result


def update_spec(spec_path: Path, new_version: str, tag: str, same_version: bool) -> None:
    content = spec_path.read_text(encoding="utf-8")

    content, n_ver = re.subn(
        r"^(Version:\s+)\S+",
        rf"\g<1>{new_version}",
        content,
        count=1,
        flags=re.MULTILINE,
    )
    if n_ver != 1:
        raise RuntimeError(f"Failed to update Version: in {spec_path}")

    if not same_version:
        content, n_rel = re.subn(
            r"^(Release:\s+)\S+",
            r"\g<1>1%{?dist}",
            content,
            count=1,
            flags=re.MULTILINE,
        )
        if n_rel != 1:
            raise RuntimeError(f"Failed to reset Release: in {spec_path}")

        rpm_date = datetime.datetime.now(datetime.timezone.utc).strftime("%a %b %d %Y")
        # RPM changelog dates use non-zero-padded single-digit days or zero-padded;
        # standard rpmbuild accepts "%a %b %d %Y" (e.g., Thu Dec 17 2026).
        entry = (
            f"* {rpm_date} BaileyRepo Bot <220061860+budgiebailey@users.noreply.github.com> - {new_version}-1\n"
            f"- Update to upstream release {tag}\n\n"
        )
        content, n_chg = re.subn(
            r"(^%changelog\s*\n)",
            rf"\g<1>{entry}",
            content,
            count=1,
            flags=re.MULTILINE,
        )
        if n_chg != 1:
            raise RuntimeError(f"Failed to prepend %changelog entry in {spec_path}")

    spec_path.write_text(content, encoding="utf-8")


def write_github_output(outputs: dict[str, str]) -> None:
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if not gh_out:
        return
    with open(gh_out, "a", encoding="utf-8") as fh:
        for key, value in outputs.items():
            fh.write(f"{key}={value}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pkg-dir",
        type=Path,
        default=Path("packages/nym-vpn-client"),
        help="Path to the nym-vpn-client packaging directory",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Only check for updates without modifying any files",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Refresh checksums and upstream assets even if already at the latest version",
    )
    args = parser.parse_args()

    spec_path = args.pkg_dir / "nym-vpn-client.spec"
    current_version = read_current_version(spec_path)
    latest_version, tag, assets = find_latest_stable_linux_release()

    current_tuple = parse_version(current_version)
    latest_tuple = parse_version(latest_version)

    print(f"Current packaged version: {current_version}")
    print(f"Latest upstream stable Linux release: {latest_version} (tag: {tag})")

    if latest_tuple < current_tuple:
        print("Warning: packaged version is newer than latest upstream release; skipping.")
        write_github_output({"updated": "false", "version": current_version, "tag": tag})
        return 0

    same_version = latest_tuple == current_tuple
    if same_version and not args.force:
        print("Already up to date.")
        write_github_output({"updated": "false", "version": current_version, "tag": tag})
        return 0

    if args.check_only:
        print(f"Update available: {current_version} -> {latest_version}")
        write_github_output({"updated": "true", "version": latest_version, "tag": tag})
        return 0

    # Fetch and verify checksums.txt
    checksums_raw = http_get(assets["checksums.txt"]).decode("utf-8")
    pinned = parse_checksums(checksums_raw, required_linux_files(latest_version))
    checksums_content = "".join(f"{digest}  {fname}\n" for digest, fname in pinned)
    (args.pkg_dir / "checksums.sha256").write_text(checksums_content, encoding="utf-8")

    # Refresh upstream packaging files from the exact release tag
    for local_name, upstream_path in UPSTREAM_ASSETS.items():
        url = f"{RAW_BASE}/{tag}/{upstream_path}"
        data = http_get(url)
        if not data.endswith(b"\n"):
            data += b"\n"
        (args.pkg_dir / local_name).write_bytes(data)

    update_spec(spec_path, latest_version, tag, same_version=same_version)

    print(f"Successfully updated {args.pkg_dir} to {latest_version} ({tag}).")
    write_github_output({"updated": "true", "version": latest_version, "tag": tag})
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as exc:
        print(f"HTTP error {exc.code} fetching {exc.url}: {exc.reason}", file=sys.stderr)
        raise SystemExit(1)
