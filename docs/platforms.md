# المنصات

## كيف يُكتشف النظام

`rasid/platform.py` يقرأ `/etc/os-release` ثم يبني كائنًا واحدًا فيه:

- `distro` و`family` (fedora, debian, arch, suse, alpine, void)
- `pkg`: مدير الحزم (`dnf`, `apt`, `pacman`, `zypper`, `apk`, `xbps`)
- `services`: مدير الخدمات (`systemd`, `openrc`, `runit`)
- `privilege`: أداة التصعيد المتاحة (`pkexec`, `sudo`, `doas`)
- `tools`: وجود `ss`, `flatpak`, `snap`, `docker`, `podman`

كل قدرة اختيارية تُختبر بالوجود الفعلي للأداة، لا بالاسم فقط.

## مديرو الحزم

| العائلة | سرد الحزم | التحديثات | الحذف | تاريخ التثبيت |
|---|---|---|---|---|
| dnf | `rpm -qa --qf` | `dnf check-update` | `dnf remove -y` | من RPM |
| apt | `dpkg-query -W` | `apt-get --just-print upgrade` | `apt-get remove -y` | من dpkg |
| pacman | `pacman -Q` | `pacman -Qu` | `pacman -Rns` | من قاعدة pacman المحلية |
| zypper | `rpm -qa --qf` | `zypper list-updates` | `zypper remove -y` | من RPM |
| apk | `apk info -v` | `apk version -l '<'` | `apk del` | تقديري |
| xbps | `xbps-query -l` | `xbps-install -un` | `xbps-remove -R` | تقديري |

«تقديري» تعني أن المدير لا يخزّن تاريخ التثبيت، فيُستخدم أقدم طابع زمني متاح للملفات.

## مديرو الخدمات

| المدير | السرد | التشغيل/الإيقاف | التفعيل عند الإقلاع |
|---|---|---|---|
| systemd | `systemctl list-units` | `systemctl start/stop/restart` | `systemctl enable/disable` |
| OpenRC | `rc-service --list` | `rc-service <s> start/stop` | `rc-update add/del` |
| runit | `sv status /var/service/*` | `sv up/down` | رابط في `/var/service` |

## القيود المعروفة

- **Alpine وVoid**: بعض الحزم لا تحمل تاريخ تثبيت، و`ss` قد يكون من `iproute2` غير مثبت افتراضيًا.
- **openSUSE**: `zypper list-updates` يعرض الإصدار المتاح لا المثبَّت، وهو ما يعرضه التطبيق.
- **الحاويات**: القراءة عبر `docker ps` أو `podman ps`؛ بدون صلاحية للمستخدم تظهر رسالة واضحة.
- **Flatpak في Flatpak**: التطبيق المعبّأ بـFlatpak يصل إلى `flatpak` على المضيف عبر `--talk-name=org.freedesktop.Flatpak` فقط إن كان مثبتًا.
