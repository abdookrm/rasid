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
- `.github/workflows/release.yml`: عند وسم `v*` أو `workflow_dispatch` مع `tag`، يبني RPM وDEB، ثم ينشر tar.gz وRPM وDEB و`SHA256SUMS` مع `release-notes/<version>.md` إن وُجد.
- `publish` يتخطى النشر إذا كان الإصدار موجودًا (`gh release view`)، فلا يطمس أصولًا منشورة يدويًا.
- `publish.sh` ينشئ المستودع فقط؛ لا يستخدمه الوكيل بلا طلب صريح.

### إصدار جديد — الخطوات

```bash
# 1. ارفع الإصدار في rasid/__init__.py وrasid.spec وdebian/changelog وPKGBUILD وREADME وrelease-notes/<v>.md
sh scripts/check-release.sh && python3 -m pytest tests -q && python3 -m pyflakes rasid tests tools
# 2. الوسم والدفع
git tag -a vX.Y.Z -m "Rasid X.Y.Z" && git push origin main && git push origin vX.Y.Z
# 3. الأصول (اختياري: workflow Release يبنيها، لكن الأصول المحلية تُتحقق قبل النشر)
git archive --format=tar.gz --prefix="rasid-X.Y.Z/" -o rasid-X.Y.Z.tar.gz vX.Y.Z
rpmbuild -bb rasid.spec --define "_sourcedir $PWD" --define "_topdir /tmp/rpmbuild" --define "version X.Y.Z"
cp -a packaging/debian ./debian && dpkg-buildpackage -us -uc -b && rm -rf debian
ARCH=x86_64 appimagetool <AppDir> Rasid-X.Y.Z-x86_64.AppImage
sha256sum *.tar.gz *.rpm *.deb *.AppImage > SHA256SUMS
# 4. النشر
gh release create vX.Y.Z --title "Rasid X.Y.Z" --notes-file release-notes/X.Y.Z.md --latest <الأصول...>
```

### محاذير النشر

- **الحاوية `fedora:41` في Actions لا تحتوي `git`**، فيفشل `actions/checkout` داخلها. ابنِ RPM عبر `docker run --rm -v "$PWD:/src" fedora:41 …` من مشغّل Ubuntu.
- وظيفة DEB تحتاج `build-essential` إضافة إلى `debhelper devscripts`، وإلا يفشل `dpkg-checkbuilddeps`.
- **لا تقرأ الاختبارات `/proc/<pid>/comm` الحقيقي**؛ تمرير `comm_root` في `parse_proc_net` هو الحل.
- نقل الوسم بعد النشر يحتاج `git push -f origin vX.Y.Z` ثم إعادة بناء الأصول و`gh release upload --clobber`، لأن أرشيف المصدر يتغير.
- رمز GitHub الحالي لا يملك صلاحية تعديل وصف المستودع أو موضوعاته (`PATCH /repos/{owner}/{repo}` يعيد 403)؛ تُعدَّل يدويًا.
- `gh api repos/{owner}/{repo}` يعمل من داخل المستودع فقط (يحتاج `.git`).

## النشر (دروس 7.0.1)

- `.github/workflows/release.yml` يبني RPM وDEB و`tar.gz` فقط. **لا يوجد job لـAppImage**؛ يُبنى محليًا عبر `packaging/AppImage/build.sh` (يحتاج `appimagetool`، ويعمل بـ`APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64` دون FUSE) ثم يُرفع بـ`gh release upload --clobber`.
- خطوة «Skip when the release is already published» تفحص وجود الوسم فقط. إذا أُلغي التشغيل بعد إنشاء الإصدار، يبقى إصدار ناقص الأصول ولن يعيد التشغيل التالي النشر. لا تُلغِ تشغيل `Release` بعد بدء خطوة النشر؛ أصلح الأصول يدويًا بـ`--clobber` أو احذف الإصدار وأعد التشغيل.
- تحقّق دائمًا بعد النشر: نزّل كل الأصول، ثم `sha256sum -c SHA256SUMS`، ثم شغّل كل حمولة بـ`--version`.
- `release-notes/<version>.md` هو نص الإصدار المنشور؛ لا تترك فيه `OWNER` أو روابط وهمية. لتحديث نص منشور: `gh release edit <tag> --notes-file release-notes/<version>.md`.

## الأداء والاستقرار (دروس 7.0.1)

التفاصيل والقياسات في `docs/performance.md`. القواعد التي لا تُخالَف:

- `pkg.owner(path)` للمسار الواحد فقط. في الحلقات استخدم `pkg.owners(paths)`؛ الاستعلام التسلسلي كلّف 21 ثانية لـ700 ملف سطح مكتب.
- `DataTable.fill()` تعبئة مجزّأة عبر `GLib.idle_add` مع رقم جيل يُلغي التعبئة السابقة. لا تُضِف صفوفًا إلى `store` مباشرة.
- لا شبكة عند اختيار صف: `_schedule_lookup` تؤجّل 300 مللي وتسمح بطلب واحد.
- `systemctl`/`gsettings`/`journalctl` خارج الحلقة الرئيسية (`window.bg`)، وما يبقى عليها يُخزَّن مؤقتًا.
- `window.bg(..., key=...)` مهمة واحدة لكل صفحة؛ والتحديث التلقائي للصفحة المعروضة فقط.
- فحص الحزم مخزّن 20 ثانية وأسماء حزم المستخدم 120 ثانية؛ بعد أي تثبيت/حذف استدعِ `refresh(force=True)`.
- الأيقونات مخزّنة بمفتاح `(name, size)` في `widgets._ICONS`.
- أي تحسين يحتاج قياسًا قبل/بعد واختبارًا يثبته (`tests/test_parsers.py`).

## التشخيص والتحديث (دروس 7.0.2)

التفاصيل في `docs/diagnostics.md`. القواعد:

- `errorlog.install()` يُستدعى مرة واحدة في `rasid/app.py` قبل بناء النافذة. أي مسار خلفية يستخدم `errorlog.record(...)` لا `print`.
- `errorlog` لا يرفع استثناءً أبدًا: كل قراءة/كتابة تبتلع `OSError`. السجل في `${XDG_CACHE_HOME}/rasid/logs/rasid.log`، ويدور عند 512 كيلوبايت بـ3 نسخ.
- `errorlog.set_page()` يُحدَّث من `pages.notify::visible-child-name`؛ لا تستدعِه يدويًا إلا لسياق خاص.
- `update.check()` لا يرفع استثناءً: يعيد `status` أحد `current`/`newer`/`error`. المقارنة رقمية عبر `parse()/is_newer()`، لا نصية.
- فحص التحديث الصامت مرة واحدة بعد 8 ثوانٍ من الإقلاع (`MainWindow._startup_update_check`)، ولا نافذة إن كان الإصدار محدّثًا.
- ملاحظات الإصدار Markdown من GitHub تُعرض عبر `update.plain_notes()`، لا كما هي.
- **`Gtk.Dialog.get_content_area().add(child)` لا يوسّع الطفل.** أي محتوى فيه `ScrolledWindow` يحتاج `content.set_vexpand(True)`، وإلا ظهرت منطقة النص بسطر واحد (كان هذا سبب «النص لا يظهر» في الحوارات وسجل الأخطاء).
- أزرار بطاقات الإعدادات تستخدم `text_button` (أيقونة + نص)، لا `icon_button` (أيقونة فقط): الأيقونة وحدها لا تُقرأ.

## أخطاء واجهة أُصلحت في 7.0.2 — لا تُعاد

1. **علم «مشغول» معلّق:** `_lookup_busy`/`_tick_busy` كانا يُرفعان قبل المهمة ولا يُنزّلان عند الفشل، فيتوقف بحث الإنترنت ومخطط الاستهلاك بعد أول انقطاع شبكة. استخدم `try/finally`.
2. **تحديث مُهمَل:** `refresh()` كان يعيد فورًا إذا كانت هناك مهمة جارية، فتظل الحزمة المحذوفة في القائمة. الطلب يُجدول الآن بـ`_rerun` ويعمل بعد انتهاء المهمة.
3. **التحديث التلقائي:** كان يستثني لوحة التحكم من تحديث قائمتي البرامج والسيرفرات، فتبقى أرقامها قديمة.
4. **`GtkPaned`:** الموضع المحسوب قد يتجاوز العرض فيظهر تحذير «negative dimensions» وتُطوى اللوحة. `_paned_position()` تقصّ القيمة.
5. **عنوان الشريط العلوي:** عنوان مخصّص بلا `ellipsize` يتراكب مع أزرار النافذة في العرض الضيق.
6. **بطاقات التفاصيل:** عناوين محدودة بعشرة أحرف ثم تُقصّ؛ صارت تلتف (`tile()` مع `wrap`).
7. **تدفّق البطاقات:** شبكة بخمسة أعمدة ثابتة تخرج عن النافذة الضيقة؛ صارت `Gtk.FlowBox` أو صفوفًا محسوبة.
8. **«الأرقام» `3 2 1`:** نص عربي + أرقام لاتينية بلا `bidi()`.
9. **تبويبات الصيانة الفارغة:** لا رسالة حالة قبل أول فحص.
10. **لقطة سوداء في الصور:** نافذة تلميح GTK تُقرأ سوداء في `pixbuf_get_from_window`؛ `tools/shots.py` يحرّك المؤشر إلى (2,2) قبل التصوير.

## أخطاء أُصلحت في 7.0.3 — لا تُعاد

1. **سجل الإجراءات المُرحَّل:** AppDeck كان يخزّن كل مدخل كقائمة أوامر (`["dnf","remove","htop"]`) لا كقاموس. `state._normalise_log()` يطبّع الشكلين، و`state.action_log()` هو القارئ الوحيد المسموح؛ لا تقرأ `state.get("log")` مباشرة في أي واجهة.
2. **`removed_names()` كانت تعتبر مدير الحزم اسم حزمة:** تُقرأ الأسماء بعد فعل الحذف (`REMOVE_VERBS`) فقط، وإلا بحثت عن `~/.config/dnf`.
3. **`set_scrollable(False)` على تبويبات لوحة التفاصيل:** يقصّ شريط التبويبات عند ضيق النافذة فتختفي. أبقِ `True` في `details.py` و`maintenance.py`.
4. **حدود `_responsive()` الثابتة (1200/1000):** تُقصّ `Gtk.StackSwitcher` إلى صفر على تكبير 1.13+. الحدود تُحسب الآن من `_header_need()` (العرض الطبيعي للتبويبات + أزرار الشريط).
5. **عمود الاسم في `DataTable`:** العمود الوحيد المتمدد كان ينهار إلى ما دون عرض الأيقونة عند ضيق النافذة فتظهر صفوف بلا أسماء. `rasid/ui/layout.fitted_widths()` (بلا GTK، مُختبَر) يضمن 170 بكسل للاسم ويقلّص الأعمدة الثانوية؛ سحب المستخدم للعمود يوقف الحساب التلقائي.
6. **وحدات systemd المُنشأة (`getty@tty1`, `user@1000`)** تظهر في `list-units` فقط؛ دمج القائمتين ضروري وإلا اختفت خدمات عاملة.
7. **عمود الحالة كان ثنائيًا (يعمل/متوقف):** `model.unit_state_key()` يعرض الحالة الحقيقية (فاشلة/قيد التشغيل/إيقاف/إعادة تحميل/محجوبة)، ولوحة التفاصيل تعرض `Result` و`ExecMainStatus`.
8. **`systemctl --failed`** قد يعيد رمزًا غير صفري مع خرج صالح؛ `Systemd.failed()` يقرأ `run()` مباشرة لا `lines()`.
9. **فشل التصعيد الصامت:** مع `sudo` وحده (بلا `pkexec`) لا يمكن طلب كلمة المرور من تطبيق رسومي. `platform.elevation_works()` يفحص `sudo -n`، و`actions.privilege_hint()` يشرح السبب، و`servers_page.control()` يمنع الأمر مسبقًا إن لم توجد أداة تصعيد.

## مشكلات معروفة

1. `rasid.svg` غير مثبت في بيئة الاختبار، فتظهر أيقونة عامة في اللقطات.
2. الحاويات تحتاج صلاحية `docker`/`podman`؛ بدونها تُعرض رسالة «غير متاح».
3. Alpine/Void: تاريخ التثبيت تقديري (أقدم طابع زمني للملفات).
4. `docs/plan-v7.md` خطة أصلية؛ ما نُفّذ فعليًا موصوف في `docs/architecture.md` و`docs/features.md`.
