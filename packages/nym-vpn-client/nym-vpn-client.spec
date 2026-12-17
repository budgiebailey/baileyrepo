%global debug_package %{nil}
%global __strip /bin/true
%global upstream_tag nym-vpn-v%{version}

Name:           nym-vpn-client
Version:        2026.18.0
Release:        1%{?dist}
Summary:        NymVPN client suite (daemon, CLI, and desktop app)

License:        GPL-3.0-only
URL:            https://github.com/nymtech/nym-vpn-client
ExclusiveArch:  x86_64 aarch64

Source0:        %{url}/releases/download/%{upstream_tag}/nym-vpn-core-v%{version}_linux_x86_64.tar.gz
Source1:        %{url}/releases/download/%{upstream_tag}/nym-vpn-core-v%{version}_linux_aarch64.tar.gz
Source2:        %{url}/releases/download/%{upstream_tag}/nym-vpn_%{version}_linux_x64
Source3:        %{url}/releases/download/%{upstream_tag}/nym-vpn_%{version}_linux_arm64
Source10:       nym-vpnd.service
Source11:       nym-vpn.conf
Source12:       nym-vpn.desktop
Source13:       nym-vpn.svg
Source14:       LICENSE
Source15:       checksums.sha256

BuildRequires:  coreutils
BuildRequires:  desktop-file-utils
BuildRequires:  systemd-rpm-macros

Requires:       nym-vpnd = %{version}-%{release}
Requires:       nym-vpnc = %{version}-%{release}
Requires:       nym-vpn-app = %{version}-%{release}

%description
NymVPN is a decentralized VPN providing mixnet anonymity and WireGuard-based
speeds.

This meta-package installs the complete NymVPN suite: the background daemon
(nym-vpnd), the command-line client (nym-vpnc), and the graphical desktop
application (nym-vpn-app).


%package -n nym-vpnd
Summary:        NymVPN background daemon service
Requires:       polkit
Recommends:     nym-vpnc = %{version}-%{release}
%{?systemd_requires}
%{?sysusers_requires_compat}

%description -n nym-vpnd
NymVPN is a decentralized VPN service that uses the Nym mixnet and WireGuard.

This package contains the nym-vpnd systemd service daemon along with the
nym-exclude split-tunnel helper and nym-socks5-proxy binary.

After installation, enable and start the service with:
  sudo systemctl enable --now nym-vpnd.service


%package -n nym-vpnc
Summary:        NymVPN command-line client
Requires:       nym-vpnd = %{version}-%{release}
Requires:       polkit

%description -n nym-vpnc
NymVPN is a decentralized VPN service that uses the Nym mixnet and WireGuard.

This package contains the nym-vpnc command-line client and shell completions
for bash, zsh, and fish.


%package -n nym-vpn-app
Summary:        NymVPN desktop client
Requires:       nym-vpnd = %{version}-%{release}
Requires:       hicolor-icon-theme
Recommends:     libayatana-appindicator-gtk3

%description -n nym-vpn-app
NymVPN is a decentralized VPN service that uses the Nym mixnet and WireGuard.

This package contains the NymVPN graphical desktop application built with
Tauri.


%prep
%setup -c -T

verify_sha256() {
    local file="$1"
    local name
    name="$(basename "$file")"
    local expected
    expected="$(awk -v f="$name" '$2 == f { print $1 }' %{SOURCE15})"
    test -n "$expected"
    printf '%s  %s\n' "$expected" "$file" | sha256sum -c -
}

%ifarch x86_64
verify_sha256 %{SOURCE0}
verify_sha256 %{SOURCE2}
tar -xzf %{SOURCE0}
cp -p %{SOURCE2} nym-vpn-app
%endif

%ifarch aarch64
verify_sha256 %{SOURCE1}
verify_sha256 %{SOURCE3}
tar -xzf %{SOURCE1}
cp -p %{SOURCE3} nym-vpn-app
%endif

install -pm 0644 %{SOURCE14} LICENSE


%build
%ifarch x86_64
CORE_DIR="nym-vpn-core-v%{version}_linux_x86_64"
%endif
%ifarch aarch64
CORE_DIR="nym-vpn-core-v%{version}_linux_aarch64"
%endif

chmod 0755 "${CORE_DIR}/nym-vpnc"
mkdir -p completions
"./${CORE_DIR}/nym-vpnc" completions bash > completions/nym-vpnc.bash
"./${CORE_DIR}/nym-vpnc" completions zsh > completions/_nym-vpnc
"./${CORE_DIR}/nym-vpnc" completions fish > completions/nym-vpnc.fish


%install
%ifarch x86_64
CORE_DIR="nym-vpn-core-v%{version}_linux_x86_64"
%endif
%ifarch aarch64
CORE_DIR="nym-vpn-core-v%{version}_linux_aarch64"
%endif

# nym-vpnd
install -Dpm 0755 "${CORE_DIR}/nym-vpnd" %{buildroot}%{_bindir}/nym-vpnd
install -Dpm 0755 "${CORE_DIR}/nym-exclude" %{buildroot}%{_bindir}/nym-exclude
install -Dpm 0755 "${CORE_DIR}/nym-socks5-proxy" %{buildroot}%{_bindir}/nym-socks5-proxy
install -Dpm 0644 %{SOURCE10} %{buildroot}%{_unitdir}/nym-vpnd.service
install -Dpm 0644 %{SOURCE11} %{buildroot}%{_sysusersdir}/nym-vpn.conf

# nym-vpnc
install -Dpm 0755 "${CORE_DIR}/nym-vpnc" %{buildroot}%{_bindir}/nym-vpnc
install -Dpm 0644 completions/nym-vpnc.bash %{buildroot}%{_datadir}/bash-completion/completions/nym-vpnc
install -Dpm 0644 completions/_nym-vpnc %{buildroot}%{_datadir}/zsh/site-functions/_nym-vpnc
install -Dpm 0644 completions/nym-vpnc.fish %{buildroot}%{_datadir}/fish/vendor_completions.d/nym-vpnc.fish

# nym-vpn-app
install -Dpm 0755 nym-vpn-app %{buildroot}%{_bindir}/nym-vpn-app
install -Dpm 0644 %{SOURCE12} %{buildroot}%{_datadir}/applications/nym-vpn.desktop
install -Dpm 0644 %{SOURCE13} %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/nym-vpn.svg


%check
desktop-file-validate %{buildroot}%{_datadir}/applications/nym-vpn.desktop


%if %{defined sysusers_create_compat}
%pre -n nym-vpnd
%sysusers_create_compat %{SOURCE11}
%endif


%post -n nym-vpnd
%systemd_post nym-vpnd.service


%preun -n nym-vpnd
%systemd_preun nym-vpnd.service


%postun -n nym-vpnd
%systemd_postun_with_restart nym-vpnd.service


%files
%license LICENSE


%files -n nym-vpnd
%license LICENSE
%{_bindir}/nym-vpnd
%attr(4755,root,root) %{_bindir}/nym-exclude
%{_bindir}/nym-socks5-proxy
%{_unitdir}/nym-vpnd.service
%{_sysusersdir}/nym-vpn.conf


%files -n nym-vpnc
%license LICENSE
%{_bindir}/nym-vpnc
%{_datadir}/bash-completion/completions/nym-vpnc
%{_datadir}/zsh/site-functions/_nym-vpnc
%{_datadir}/fish/vendor_completions.d/nym-vpnc.fish


%files -n nym-vpn-app
%license LICENSE
%{_bindir}/nym-vpn-app
%{_datadir}/applications/nym-vpn.desktop
%{_datadir}/icons/hicolor/scalable/apps/nym-vpn.svg


%changelog
* Thu Dec 17 2026 budgiebailey <220061860+budgiebailey@users.noreply.github.com> - 2026.18.0-1
- Initial Fedora Copr packaging of NymVPN client v2026.18.0
