Name:       rasid
Version:    7.0
Release:    1
Summary:    Inspect installed apps, local servers and open ports
License:    MIT
URL:        https://github.com/OWNER/rasid
BuildArch:  noarch
Source0:    rasid.py
Source1:    rasid.desktop
Source2:    rasid.svg
Source3:    %{name}-%{version}.tar.gz
Obsoletes:  appdeck < 6.0
Requires:   python3
Requires:   python3-gobject
Requires:   gtk3
Recommends: iproute
Recommends: polkit
Recommends: flatpak

%description
Rasid shows what is installed and what is running on a Linux machine:
applications from every package source, systemd/OpenRC/runit services,
containers and the processes that listen on local ports. The interface is
available in eight languages, including full right-to-left Arabic.

%prep
%setup -q -n %{name}-%{version}

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_bindir}/rasid
install -Dm644 %{SOURCE1} %{buildroot}%{_datadir}/applications/rasid.desktop
install -Dm644 %{SOURCE2} %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/rasid.svg
mkdir -p %{buildroot}%{_datadir}/rasid
cp -a rasid %{buildroot}%{_datadir}/rasid/rasid
find %{buildroot}%{_datadir}/rasid -name '__pycache__' -type d -prune -exec rm -rf {} +

%files
%{_bindir}/rasid
%{_datadir}/applications/rasid.desktop
%{_datadir}/icons/hicolor/scalable/apps/rasid.svg
%{_datadir}/rasid

%changelog
* Wed Dec 24 2025 Rasid maintainers <maintainers@example.com> - 7.0-1
- Split the single-file app into modules, added eight languages, an
  adaptive GTK layout, multi-distribution package managers, a pytest
  suite and release automation.
