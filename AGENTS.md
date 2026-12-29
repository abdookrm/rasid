# AGENTS.md — ذاكرة المشروع

## نظرة عامة

«راصد · Rasid» تطبيق GTK3 عربي/إنجليزي (وثماني لغات) يعرض البرامج المثبتة، السيرفرات المحلية، والمنافذ المفتوحة. الإصدار 7.0.0. الرخصة MIT.

## البنية

```text
rasid.py            المشغّل (مستودع أو /usr/bin بعد التثبيت)
rasid/
  __init__.py       VERSION, APP_ID
  app.py            خيارات CLI ثم GTK
  platform.py       os-release، مدير الحزم، الخدمات، الصلاحيات، الأدوات
  runners.py        run(*argv) بلا shell، human/day/bidi/clean
  model.py          صفوف البيانات (بلا GTK)
  scan_apps.py      البرامج من كل المصادر
  scan_servers.py   الخدمات والحاويات والمنافذ
  actions.py        خطط الحذف/التحديث + التنفيذ + التصدير
  state.py          إعدادات ذرّية + ترحيل من appdeck
  i18n.py           tr/num/direction + تحميل القواميس
  locales/*.json    ar en es fr de ru zh pt
  ui/               window, apps_page, servers_page, dashboard, maintenance,
                    settings, details, widgets, dialogs
tests/              5 ملفات pytest للمنطق الخالص
tools/shots.py      لقطات آلية (xvfb)
scripts/check-release.sh   تطابق الإصدار بين ملفات الحزم
packaging/          debian, flatpak, AppImage, aur
rasid.spec          RPM (يثبّت الحزمة في /usr/share/rasid)
```

## أوامر التحقق

```bash
/usr/bin/python3 -m pytest tests -q          # 36 اختبارًا
/usr/bin/python3 -m pyflakes rasid tests tools
sh scripts/check-release.sh
timeout 30 xvfb-run -a /usr/bin/python3 rasid.py    # exit=124 يعني إقلاعًا سليمًا
xvfb-run -a --server-args="-screen 0 1700x1000x24" /usr/bin/python3 tools/shots.py \
  --out /tmp/shots --langs ar en --widths 1500 760 --pages apps servers dashboard
```

- شاشة Xvfb الافتراضية 1280×1024؛ لالتقاط 1500 لا بد من `--server-args`.
- `gi` متاح في `/usr/bin/python3` فقط، لا في `/usr/local/bin/python`.

## قواعد لا تُخترق

1. لا `shell=True`، وكل أمر عبر `runners.run(*argv)`.
2. `platform.py` لا يستورد GTK؛ و`ui/*` لا ينفّذ أوامر.
3. كل نص واجهة عبر `tr()`، وكل مفتاح جديد يُضاف إلى **القواميس الثمانية** (يختبره `test_i18n`).
4. لا إيموجي في الواجهة: الحاوية بلا خط إيموجي وتظهر مربّعات. استخدم أيقونات رمزية أو نصًا مترجمًا (مثال: منفذ عام يُكتب «(كل الواجهات)» لا «🌐»).
5. أعمدة الجدول: العمود الأول `expand` والبقية `FIXED` بعرض ثابت؛ لا تعتمد على العرض الطبيعي للنص وإلا تجاوز الجدول النافذة.
6. `Gtk.Paned.pack1(child, resize=True, shrink=True)`: بدون `shrink` يتمدد الجدول على عرض النافذة الكامل ويغطي الشريط الجانبي.
7. الشريط الجانبي يُبنى مخفيًا (`set_no_show_all(True)`)؛ عند الانتقال إلى الوضع العريض لا بد من `set_no_show_all(False)` ثم `show_all()` وإلا ظهر فارغًا.
8. رفع الإصدار يلمس: `rasid/__init__.py`, `rasid.spec` (Version)، `packaging/debian/changelog`, `packaging/aur/PKGBUILD`, README. `scripts/check-release.sh` يتحقق.

## الواجهة المتجاوبة

| الوضع | الشرط | العنوان | التفاصيل |
|---|---|---|---|
| wide | ≥ 1200 | `title_label` | `Gtk.Paned` جانبي |
| mid | 1000–1200 | `switcher` | `Gtk.Paned` جانبي |
| narrow | < 1000 | `page_button` | صفحة كاملة + زر رجوع |

- رأس الصفحة صفّان (`widgets.page_header`): العنوان والعدّاد، ثم البحث/المرشّح/التحديث. صف واحد كان يتصادم في العربية عند 760px.
- `details_visible` يتحكم بإظهار لوحة التفاصيل؛ لا تُظهرها فارغة.

## اللغات

- المفاتيح الحالية ~200 لكل لغة. أضف المفتاح إلى `en.json` أولًا ثم إلى السبع الأخرى بنفس العناصر `{placeholder}`.
- `i18n.num()` يحوّل الأرقام فقط عندما تكون اللغة عربية والإعداد `arabic`.
- اتجاه الواجهة من `i18n.direction()` ويُضبط مرة واحدة في `ui/window.run()`.

## المنصات

| العائلة | مدير الحزم | الخدمات | التصعيد |
|---|---|---|---|
| fedora | dnf | systemd | pkexec |
| debian | apt | systemd | pkexec/sudo |
| arch | pacman | systemd | pkexec/sudo |
| suse | zypper | systemd | sudo |
| alpine | apk | openrc | doas/sudo |
| void | xbps | runit | doas/sudo |

- `parse_*` دوال نقية تُختبر بـ`tests/test_parsers.py`؛ عند إضافة تنسيق مخرجات جديد أضف له حالة اختبار بنفس الشكل الحقيقي للأداة.
- `zypper list-updates`: العمود الأول `v`/`i`، والاسم الثالث، والإصدار المتاح الخامس.
- `apt-get --just-print upgrade` و`apt list --upgradable` كلاهما مدعوم.

## الإصدار والنشر

- `.github/workflows/ci.yml`: pyflakes + pytest على 3.10/3.12، وفحص إقلاع Xvfb، ولقطات كأثر.
- `.github/workflows/release.yml`: عند وسم `v*` يبني tar.gz + RPM (حاوية fedora) + DEB، وينشر مع `SHA256SUMS`.
- `publish.sh` ينشئ المستودع فقط؛ لا يستخدمه الوكيل بلا طلب صريح.

## مشكلات معروفة

1. `rasid.svg` غير مثبت في بيئة الاختبار، فتظهر أيقونة عامة في اللقطات.
2. الحاويات تحتاج صلاحية `docker`/`podman`؛ بدونها تُعرض رسالة «غير متاح».
3. Alpine/Void: تاريخ التثبيت تقديري (أقدم طابع زمني للملفات).
4. `docs/plan-v7.md` خطة أصلية؛ ما نُفّذ فعليًا موصوف في `docs/architecture.md` و`docs/features.md`.
