<div align="center">

<img src="rasid.svg" width="104" alt="Rasid">

# راصد · Rasid

**كل ما هو مثبَّت، وكل ما هو يعمل، في نافذة واحدة.**

*Everything installed, everything running — in one window.*

![الإصدار](https://img.shields.io/badge/الإصدار-7.0.4-0b7285)
![الرخصة](https://img.shields.io/badge/الرخصة-MIT-2f9e44)
![المنصات](https://img.shields.io/badge/المنصات-Fedora%20·%20Debian%20·%20Arch%20·%20openSUSE%20·%20Alpine%20·%20Void-1971c2)
![اللغات](https://img.shields.io/badge/اللغات-8-7048e8)
![الاختبارات](https://img.shields.io/badge/اختبارات-pytest-f08c00)

</div>

---

## لمحة سريعة

| | |
|---|---|
| **البرامج** | من مدير الحزم، Flatpak، Snap، AppImage، والمثبّت يدويًا — مع الحجم وتاريخ التثبيت |
| **السيرفرات** | خدمات systemd/OpenRC/runit، حاويات Docker/Podman، والعمليات التي تفتح منافذ |
| **المنافذ** | كشف صاحب كل منفذ مستمع، محليًا كان أم على كل الواجهات |
| **الصيانة** | تحديثات، بقايا تطبيقات محذوفة، ذاكرة مؤقتة، برامج بدء التشغيل |
| **الواجهة** | ثلاث درجات تجاوب: عريضة، متوسطة، ضيقة — بلا تشويه ولا نص مقطوع |
| **اللغة** | العربية والإنجليزية والإسبانية والفرنسية والألمانية والروسية والصينية والبرتغالية، مع RTL كامل |

## التثبيت

### من المصدر (يعمل على أي توزيعة فيها GTK 3)

```bash
git clone https://github.com/abdookrm/rasid.git
cd rasid
python3 rasid.py
```

### Fedora / RHEL

```bash
sudo dnf install python3-gobject gtk3 iproute polkit
sudo rpm -i rasid-7.0.4-1.noarch.rpm      # من صفحة الإصدارات
```

### Debian / Ubuntu

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 iproute2
sudo apt install ./rasid_7.0.4-1_all.deb  # من صفحة الإصدارات
```

### Arch / Manjaro

```bash
yay -S rasid          # من AUR (packaging/aur)
```

### openSUSE

```bash
sudo zypper install python3-gobject gtk3 iproute2 polkit
```

### Alpine / Void

```bash
sudo apk add py3-gobject3 gtk+3.0 iproute2   # Alpine
sudo xbps-install python3-gobject gtk+3.0 iproute2   # Void
```

### من أرشيف الإصدار (أي توزيعة)

```bash
tar xzf rasid-7.0.4.tar.gz
cd rasid-7.0.4
sudo ./install.sh                 # أو: PREFIX=$HOME/.local ./install.sh
sudo ./install.sh --uninstall     # للإزالة
```

### AppImage

```bash
chmod +x Rasid-7.0.4-x86_64.AppImage
./Rasid-7.0.4-x86_64.AppImage     # يستخدم python3 وGTK الموجودين على النظام
```

### Flatpak

```bash
flatpak-builder --user --install --force-clean build-dir packaging/flatpak/io.github.rasid.Rasid.yml
```

> أصول كل إصدار: أرشيف المصدر، حزمة RPM، حزمة DEB، AppImage، وملف `SHA256SUMS` للتحقق:
> `sha256sum -c SHA256SUMS`.

## مصفوفة المنصات

| القدرة | Fedora/RHEL | Debian/Ubuntu | Arch | openSUSE | Alpine | Void |
|---|---|---|---|---|---|---|
| مدير الحزم | `dnf` | `apt` | `pacman` | `zypper` | `apk` | `xbps` |
| الخدمات | systemd | systemd | systemd | systemd | OpenRC | runit |
| تصعيد الصلاحيات | `pkexec` | `pkexec`/`sudo` | `pkexec`/`sudo` | `sudo` | `doas`/`sudo` | `doas`/`sudo` |
| المنافذ | `ss` | `ss` | `ss` | `ss` | `ss`/`netstat` | `ss` |
| تاريخ التثبيت | ✅ من RPM | ✅ من dpkg | ✅ من pacman | ⚠️ تقديري | ⚠️ تقديري | ⚠️ تقديري |
| حذف آمن مع معاينة | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

الأدوات المفقودة تُكتشف وقت التشغيل؛ الأزرار التي تعتمد عليها تتعطّل مع سبب واضح بدل أن تفشل بصمت.

## الواجهة

| عريضة (≥1200px) | متوسطة (1000–1200) | ضيقة (<1000) |
|---|---|---|
| شريط جانبي + جدول + لوحة تفاصيل | مبدّل صفحات + لوحة تفاصيل | مبدّل صفحات + صفحة تفاصيل كاملة |

```bash
python3 tools/shots.py --langs ar en --widths 1500 1100 760 --pages dashboard apps servers
```

## البنية

```text
rasid.py              المشغّل (يعمل من المستودع أو من /usr/bin)
rasid/
  platform.py         كشف التوزيعة، مدير الحزم، الخدمات، الصلاحيات
  runners.py          تنفيذ الأوامر بلا shell، وتنسيق الحجم والتاريخ
  model.py            صفوف البيانات بلا GTK
  scan_apps.py        البرامج من كل المصادر
  scan_servers.py     الخدمات والحاويات والمنافذ
  actions.py          الحذف/التحديث/التشغيل مع معاينة، والتصدير
  state.py            إعدادات ذرّية + ترحيل من appdeck
  i18n.py             ثماني لغات + tr() + bidi() + أرقام عربية
  locales/*.json      قواميس الترجمة
  ui/                 النافذة، الصفحات، البطاقات، الحوارات، CSS
tests/                pytest للمنطق الخالص
tools/shots.py        لقطات آلية تحت Xvfb
packaging/            RPM، DEB، Flatpak، AppImage، AUR
```

## التطوير

```bash
python3 -m pytest tests -q          # 56 اختبارًا
python3 -m pyflakes rasid tests tools
sh scripts/check-release.sh         # تطابق الإصدار بين كل ملفات الحزم
timeout 25 xvfb-run -a python3 rasid.py   # فحص إقلاع (124 = نجاح)
```

## التشخيص والتحديث

- **سجل الأخطاء:** `~/.cache/rasid/logs/rasid.log` يجمع أخطاء بايثون وتحذيرات GTK مع الصفحة التي حدثت فيها. من «الإعدادات ← سجل الأخطاء» تعرضه أو تنسخ تقريرًا كاملًا أو تحفظه في ملف.
- **فحص التحديثات:** زر في الشريط العلوي وبطاقة في الإعدادات تقارن إصدارك بآخر إصدار على GitHub وتقترح الحزمة المناسبة لتوزيعتك.
- التفاصيل والقواعد: [docs/diagnostics.md](docs/diagnostics.md).

## الخصوصية

- لا شبكة إلا عند فتح «ابحث في الإنترنت» يدويًا لاسم العنصر.
- الحذف يمر بمعاينة وموافقة، والملفات تذهب إلى المهملات لا إلى `/dev/null`.
- الإعدادات في `~/.config/rasid/config.json`، والذاكنة في `~/.cache/rasid/ports.json`.
- بلا أي ضمان. راجع المعاينة قبل كل عملية.

## الرخصة

MIT — انظر [LICENSE](LICENSE).
