# baileyrepo

Personal Fedora Copr packaging repository for software without native Fedora RPM packages.

## Packages

### `nym-vpn-client`

Packages official stable Linux releases of [nymtech/nym-vpn-client](https://github.com/nymtech/nym-vpn-client) for Fedora (`x86_64` and `aarch64`), verified against upstream `checksums.txt`.

Produces four RPMs from [packages/nym-vpn-client/nym-vpn-client.spec](packages/nym-vpn-client/nym-vpn-client.spec):

| Package | Description |
| --- | --- |
| `nym-vpn-client` | Meta-package installing the full suite (`nym-vpnd`, `nym-vpnc`, `nym-vpn-app`) |
| `nym-vpnd` | Background daemon (`nym-vpnd`, `nym-exclude`, `nym-socks5-proxy`), systemd unit, and `sysusers.d` group |
| `nym-vpnc` | Command-line client plus bash, zsh, and fish completions |
| `nym-vpn-app` | Desktop GUI application, `.desktop` launcher, and SVG icon |

#### Installing on Fedora (once published on Copr)

```bash
sudo dnf copr enable <your-copr-username>/<your-copr-project>
sudo dnf install nym-vpn-client
sudo systemctl enable --now nym-vpnd.service
```

For headless/CLI-only setups, install just the daemon and CLI:

```bash
sudo dnf install nym-vpnd nym-vpnc
sudo systemctl enable --now nym-vpnd.service
```

---

## Automatic Upstream Updates + Copr Webhook Flow

1. **Upstream release watcher** ([.github/workflows/update-nym-vpn-client.yml](.github/workflows/update-nym-vpn-client.yml)) runs every 6 hours (and can be triggered manually via **Actions -> Update nym-vpn-client -> Run workflow**).
2. [scripts/update-nym-vpn-client.py](scripts/update-nym-vpn-client.py) queries `nymtech/nym-vpn-client` releases and selects the latest release that:
   - is **not** a draft or prerelease,
   - matches a stable tag `nym-vpn-vX.Y.Z` (excludes nightlies, betas, RCs, etc.), and
   - includes all Linux release artifacts (`x86_64`, `aarch64`, and `checksums.txt`), automatically skipping Android-only or Windows-only hotfixes.
3. When a newer release is found, the workflow updates `nym-vpn-client.spec`, pins the upstream SHA-256 digests in `checksums.sha256`, refreshes upstream desktop/systemd/sysusers/license files from the release tag, and commits + pushes to `main`.
4. **Fedora Copr's GitHub webhook** receives the push event and builds a fresh SRPM via [.copr/Makefile](.copr/Makefile) (`make_srpm`), verifies the downloaded release artifacts against `checksums.sha256`, and builds RPMs for all enabled Fedora chroots.

---

## Fedora Copr Setup

### 1. Create the Copr project

In [Fedora Copr](https://copr.fedorainfracloud.org/):

1. Create a new project and enable the Fedora chroots you want (both `x86_64` and `aarch64` are supported, e.g. `fedora-42-x86_64`, `fedora-42-aarch64`, `fedora-43-x86_64`, `fedora-43-aarch64`, `fedora-rawhide-x86_64`, `fedora-rawhide-aarch64`).
2. Leave **"Enable internet access during builds"** unchecked — binary downloads happen during SRPM generation (`make_srpm`), not inside the RPM build mock chroot.

### 2. Add the `nym-vpn-client` package

Go to **Packages -> New Package -> SCM** and configure:

- **Package name:** `nym-vpn-client`
- **Clone URL:** `https://github.com/budgiebailey/baileyrepo.git`
- **Committish:** `main`
- **Subdirectory:** `packages/nym-vpn-client`
- **Spec File:** `nym-vpn-client.spec`
- **How to build SRPM from the source:** `make_srpm`
- **Auto-rebuild:** checked (enables rebuilds on webhook pushes affecting `packages/nym-vpn-client`)

### 3. Connect the GitHub Webhook

1. In your Copr project, open **Settings -> Integrations** and copy the **GitHub** webhook payload URL (e.g. `https://copr.fedorainfracloud.org/webhooks/github/<id>/<uuid>/`).
2. In this GitHub repository, open **Settings -> Webhooks -> Add webhook**:
   - **Payload URL:** paste the Copr webhook URL
   - **Content type:** `application/json`
   - **Which events would you like to trigger this webhook?** Select **Just the push event**
   - **Active:** checked
3. Click **Add webhook**, then trigger an initial build in Copr (**Packages -> nym-vpn-client -> Rebuild**).

> **Note:** Future packages added under `packages/<other-pkg>/` share the same root [.copr/Makefile](.copr/Makefile). Because each Copr package specifies its own **Subdirectory**, webhook pushes only rebuild packages whose subdirectory changed.

---

## Local Testing

Build an SRPM locally (on Fedora or in a `fedora:latest` container with `make`, `rpm-build`, and `rpmdevtools`):

```bash
cd packages/nym-vpn-client
make -f ../../.copr/Makefile srpm outdir=/tmp/srpm spec="$PWD/nym-vpn-client.spec"
```

Check for upstream updates without modifying files:

```bash
python3 scripts/update-nym-vpn-client.py --check-only
```
