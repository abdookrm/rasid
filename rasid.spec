Name:       rasid
Version:    6.0
Release:    1
Summary:    Manage installed apps, local servers and ports
License:    MIT
BuildArch:  noarch
Source0:    rasid.py
Source1:    rasid.desktop
Source2:    rasid.svg
Obsoletes:  appdeck < 6.0
Requires:   python3, python3-gobject, python3-cairo, gtk3, iproute, polkit
%description
Rasid lists installed applications, local servers and their ports.
%install
install -Dm755 %{SOURCE0} %{buildroot}/usr/bin/rasid
install -Dm644 %{SOURCE1} %{buildroot}/usr/share/applications/rasid.desktop
install -Dm644 %{SOURCE2} %{buildroot}/usr/share/icons/hicolor/scalable/apps/rasid.svg
%files
/usr/bin/rasid
/usr/share/applications/rasid.desktop
/usr/share/icons/hicolor/scalable/apps/rasid.svg
