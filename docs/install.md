# التثبيت

## المتطلبات

| المتطلب | إلزامي | لماذا |
|---|---|---|
| Python ≥ 3.9 | ✅ | لغة التطبيق |
| PyGObject + GTK 3 | ✅ | الواجهة |
| `iproute2` (`ss`) | موصى به | كشف المنافذ وأصحابها |
| `polkit` (`pkexec`) | موصى به | العمليات التي تحتاج جذرًا |
| `flatpak` | اختياري | قراءة وحذف تطبيقات Flatpak |
| `snapd` | اختياري | قراءة وحذف تطبيقات Snap |

```bash
# Fedora
sudo dnf install python3-gobject gtk3 iproute polkit
# Debian/Ubuntu
sudo apt install python3-gi gir1.2-gtk-3.0 iproute2 policykit-1
# Arch
sudo pacman -S python-gobject gtk3 iproute2 polkit
# openSUSE
sudo zypper install python3-gobject gtk3 iproute2 polkit
# Alpine
sudo apk add py3-gobject3 gtk+3.0 iproute2 polkit
# Void
sudo xbps-install python3-gobject gtk+3.0 iproute2 polkit
```

## من المصدر

```bash
git clone https://github.com/abdookrm/rasid.git
cd rasid
python3 rasid.py
```

## RPM

```bash
rpmbuild -bb rasid.spec --define "_sourcedir $PWD"
sudo dnf install ~/rpmbuild/RPMS/noarch/rasid-7.0.0-1.noarch.rpm
```

## DEB

```bash
cp -a packaging/debian debian
dpkg-buildpackage -us -uc -b
sudo apt install ../rasid_7.0.0-1_all.deb
```

## Flatpak

```bash
flatpak install flathub org.gnome.Platform//48 org.gnome.Sdk//48
flatpak-builder --user --install --force-clean build-dir packaging/flatpak/io.github.rasid.Rasid.yml
flatpak run io.github.rasid.Rasid
```

## AppImage

```bash
sh packaging/AppImage/build.sh
./Rasid-7.0.0-x86_64.AppImage
```

## AUR

```bash
cd packaging/aur && makepkg -si
```

## التحقق من التثبيت

```bash
rasid --version          # Rasid 7.0.0
rasid --json --servers | head
```

## ملفات المستخدم

| المسار | المحتوى |
|---|---|
| `~/.config/rasid/config.json` | اللغة، السمة، الأرقام، التكبير، السجل |
| `~/.cache/rasid/ports.json` | ذاكنة أصحاب المنافذ |

الترحيل من `~/.config/appdeck.json` يحدث مرة واحدة تلقائيًا عند أول تشغيل.
