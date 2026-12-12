/* PWA — Connection Setup */
(function() {
'use strict';

/* The service supplies paths explicitly: the subscription URL has no trailing slash. */
var PAGE_SCRIPT = document.currentScript || document.querySelector('script[data-config]');
var ASSET_PATH = PAGE_SCRIPT ? PAGE_SCRIPT.src.slice(0, PAGE_SCRIPT.src.lastIndexOf('/')) : '../pwa';
var CONFIG_PATH = (PAGE_SCRIPT && PAGE_SCRIPT.getAttribute('data-config')) || 'config.json';
var WORKER_PATH = (PAGE_SCRIPT && PAGE_SCRIPT.getAttribute('data-worker')) || '../pwa/sw.js';
var WORKER_SCOPE = (PAGE_SCRIPT && PAGE_SCRIPT.getAttribute('data-scope')) || '../';
window.meridianPwaAssetPath = ASSET_PATH;

/* -----------------------------------------------------------------------
 * i18n translations (English is the markup default)
 * ----------------------------------------------------------------------- */
var T = {
  en: {
    'route.full': 'Internet connections use the VPN; your local network stays direct.',
    'route.split': 'Matched Russian destinations and your local network connect directly. Other internet traffic uses the VPN.',
    'route.peers': 'Matched Russian destinations, local addresses and recognized BitTorrent peers connect directly. Other internet traffic uses the VPN.',
    'route.suffix': 'Local addresses and names ending in .ru, .su or .рф connect directly. Other internet traffic uses the VPN.',
    'route.custom': 'The owner set routing rules for this profile. Check them in your app after importing.',
    'route.raw': 'These links contain no routing rules. Set routing in your app.',
    'route.unknown': 'Which traffic uses the VPN depends on the profile your app imports. Check its routing settings.',
    'transfer.private': 'Use this link only on your own devices. Anyone with it can use your VPN.',
    'conns.show': 'Show all {n}',
    'conns.less': 'Show fewer',
    'install.other': 'Other install options',
    'install.appstore': 'App Store',
    'install.play': 'Google Play',
    'install.apk': 'Official APK',
    'install.exe': 'Windows installer',
    'install.dmg': 'macOS installer',
    'install.deb': 'DEB package',
    'install.rpm': 'RPM package',
    'install.appimage': 'AppImage',
    'install.releases': 'Release downloads',
    'arch.x64': 'x64 (Intel / AMD)',
    'arch.arm64': 'ARM64',
    'arch.universal': 'Universal',
    'arch.apple': 'Apple Silicon',
    'arch.intel': 'Intel',
    'store.ru': 'Russia',
    'platform.choice': 'Platform',
    'sub.label': 'Subscription URL',
    'setup.change': 'Change app or device',
    'app.choice': 'App',
    'platform.ios': 'iOS',
    'platform.android': 'Android',
    'platform.windows': 'Windows',
    'platform.macos': 'macOS',
    'platform.linux': 'Linux',
    'manual.import': 'Import manually',
    'manual.desc': 'Copy the URL, then use this menu in {name}:',
    'manual.generic': 'Add a subscription or remote profile from a URL.',
    'manual.copy': 'Copy URL',
    'step.connect': 'Connect',
    'connect.permission': 'Allow VPN permission if your device asks.',
    'connect.profile': 'Select the imported profile, then choose a server.',
    'connect.start': 'Tap the connect or power button.',
    'apps.none': 'No apps for this platform. Choose another platform.',
    'copy.error': 'Could not copy automatically. Select the text below and copy it.',
    'copy.text': 'Text to copy',
    'apps.desktop': 'Desktop',
    'apps.android.desktop': 'Android, desktop',
    'apps.ios.android': 'iOS, Android',
    'apps.ios.android.macos': 'iOS, Android, macOS',
    language: 'Language', close: 'Close', copy: 'Copy', 'qr.code': 'QR code',
    'tg.title': 'Telegram only (no VPN app)',
    'tg.desc': 'Connect Telegram without turning on a VPN app',
    'tg.note': 'Requires Telegram iOS 13.0+, Android 13.0+, or Desktop 7.1+. Voice and video calls still need the VPN.',
    'tg.open': 'Open in Telegram',
    'tg.fallback': 'Browser link',
  },
  ru: {
    'route.full': 'Интернет-трафик идёт через VPN, а локальная сеть доступна напрямую.',
    'route.split': 'Российские ресурсы, подходящие под правила, и локальная сеть доступны напрямую. Остальной трафик идёт через VPN.',
    'route.peers': 'Российские ресурсы, подходящие под правила, локальная сеть и распознанные пиры BitTorrent доступны напрямую. Остальной трафик идёт через VPN.',
    'route.suffix': 'Локальные адреса и домены .ru, .su и .рф доступны напрямую. Остальной трафик идёт через VPN.',
    'route.custom': 'Владелец задал для этого профиля свои правила. После импорта их можно посмотреть в приложении.',
    'route.raw': 'В этих ссылках нет правил маршрутизации. Настройте их в приложении.',
    'route.unknown': 'Какая часть трафика пойдёт через VPN, зависит от полученного профиля. Проверьте настройки маршрутизации в приложении.',
    'transfer.private': 'Ссылка только для ваших устройств. У кого она есть, тот может пользоваться вашим VPN.',
    'conns.show': 'Показать все ({n})',
    'conns.less': 'Свернуть',
    'install.other': 'Другие варианты установки',
    'install.appstore': 'App Store',
    'install.play': 'Google Play',
    'install.apk': 'Официальный APK',
    'install.exe': 'Установщик для Windows',
    'install.dmg': 'Установщик для macOS',
    'install.deb': 'DEB-пакет',
    'install.rpm': 'RPM-пакет',
    'install.appimage': 'AppImage',
    'install.releases': 'Страница загрузок',
    'arch.x64': 'x64 (Intel / AMD)',
    'arch.arm64': 'ARM64',
    'arch.universal': 'Универсальный',
    'arch.apple': 'Apple Silicon',
    'arch.intel': 'Intel',
    'store.ru': 'Россия',
    'platform.choice': 'Платформа',
    'setup.change': 'Сменить приложение или устройство',
    'app.choice': 'Приложение',
    'platform.ios': 'iOS',
    'platform.android': 'Android',
    'platform.windows': 'Windows',
    'platform.macos': 'macOS',
    'platform.linux': 'Linux',
    'manual.import': 'Добавить вручную',
    'manual.desc': 'Скопируйте ссылку и откройте в приложении {name}:',
    'manual.generic': 'Добавьте подписку или профиль по ссылке.',
    'manual.copy': 'Скопировать ссылку',
    'step.connect': 'Подключитесь',
    'connect.permission': 'Разрешите добавление конфигурации VPN, если устройство об этом спросит.',
    'connect.profile': 'Выберите добавленный профиль и нужный сервер.',
    'connect.start': 'Нажмите кнопку подключения.',
    'apps.none': 'Для этой платформы нет приложений. Выберите другую платформу.',
    'copy.error': 'Не удалось скопировать автоматически. Выделите текст ниже и скопируйте его вручную.',
    'copy.text': 'Текст для копирования',
    'apps.desktop': 'Компьютер',
    'apps.android.desktop': 'Android и компьютер',
    'apps.ios.android': 'iOS и Android',
    'apps.ios.android.macos': 'iOS, Android и macOS',
    language: 'Язык', close: 'Закрыть', copy: 'Скопировать', 'qr.code': 'QR-код',
    'primary.rec': 'Рекомендуем',
    clock: 'Проверьте часы на устройстве',
    'clock.desc': 'Часы на устройстве отстают — из-за этого VPN может не подключаться. Откройте «Настройки» → «Дата и время» и включите автоматическую установку времени.',
    ping: 'Не подключается?',
    'ping.desc': 'Проверьте, включена ли на устройстве автоматическая настройка даты и времени, а затем попробуйте другой вариант подключения из списка выше.',
    'ping.link': 'Попросите владельца сервера выполнить команду meridian test.',
    'install.title': 'Ярлык страницы настройки',
    'install.btn': 'Добавить ярлык',
    'sub.label': 'Ссылка на подписку',
    'import.add': 'Добавить в {name}',
    'install.shortcut': 'Сохраните ярлык, чтобы вернуться к этой странице.',
    'apps.all': 'Все платформы',
    'apps.other': 'Другие приложения',
    'apps.update': 'Вовремя обновляйте приложение',
    'apps.update.desc': 'В новых версиях исправляют ошибки подключения и обходят свежие блокировки. Включите автообновление в магазине приложений или иногда проверяйте обновления вручную.',
    'ping.red': 'Красный или «n/a» пинг в приложении не значит, что подключение сломано. Приложение проверяет связь своим способом, и эта проверка может не пройти, хотя VPN работает. Просто подключитесь и откройте любой сайт.',
    'sub.refresh': 'Приложение также само регулярно обновляет подписку. Чтобы обновить её прямо сейчас, потяните список вниз или откройте в приложении список подписок (или профилей) и нажмите «Обновить».',
    'sub.launch': 'Если в приложении есть настройка вроде «обновлять подписку при запуске» или «автообновление», включите её.',
    'tip.webrtc': 'Включите режим VPN (TUN), чтобы приложение управляло трафиком устройства. Какие адреса доступны напрямую, по-прежнему зависит от правил маршрутизации.',
    router: 'Роутер',
    'router.desc': 'Как подключить сразу всю домашнюю сеть',
    selfcheck: 'Проверить соединение',
    'selfcheck.desc': 'Три быстрые проверки с вашего устройства: точность часов, передача данных и доступность подписки. Перед запуском выключите VPN, чтобы проверить саму сеть.',
    'selfcheck.run': 'Запустить проверку',
    'show.qr': 'Показать QR-код',
    copied: 'Скопировано',
    'page_title': 'Настройка подключения',
    'error.title': 'Настройка подключения',
    'error.msg': 'Не удалось загрузить настройки подключения. Попробуйте обновить страницу.',
    'error.retry': 'Повторить',
    'error.slow': 'Загрузка идёт дольше обычного\u2026',
    'hero.title': 'Ваше подключение',
    'hero.for': 'Подключение: {name}',
    'hero.sub': 'Настройте VPN на этом устройстве.',
    'step.install': 'Установите приложение',
    'app.get': 'Скачать',
    'step.add': 'Добавьте подключение',
    'qr.title': 'Подключаете телефон?',
    'qr.desc': 'Нажмите «Показать QR-код» и отсканируйте его в VPN-приложении на телефоне.',
    conns: 'Отдельные подключения',
    'conns.desc': 'Отдельные ссылки не содержат правил маршрутизации. Какой трафик пойдёт через VPN, решает приложение.',
    'proto.reality': 'Основной — самый быстрый',
    'proto.xhttp': 'Сложнее заблокировать',
    'proto.hysteria2': 'UDP — для медленной или нестабильной сети',
    'proto.wss': 'Через CDN — запасной вариант',
    'open.short': 'Открыть',
    'tg.title': 'Только Telegram (без VPN-приложения)',
    'tg.desc': 'Подключите Telegram напрямую без VPN-приложения',
    'tg.note': 'Нужен Telegram для iOS 13.0+, Android 13.0+ или Desktop 7.1+. Для голосовых и видеозвонков всё равно нужен VPN.',
    'tg.open': 'Открыть в Telegram',
    'tg.fallback': 'Ссылка для браузера',
  },
  fa: {
    'route.full': 'ترافیک اینترنت از VPN می‌گذرد؛ اتصال به شبکهٔ محلی مستقیم است.',
    'route.split': 'مقصدهای روسیِ منطبق با قوانین و شبکهٔ محلی مستقیم وصل می‌شوند. بقیهٔ ترافیک اینترنت از VPN می‌گذرد.',
    'route.peers': 'مقصدهای روسیِ منطبق، نشانی‌های محلی و همتایان شناسایی‌شدهٔ BitTorrent مستقیم وصل می‌شوند. بقیهٔ ترافیک اینترنت از VPN می‌گذرد.',
    'route.suffix': 'نشانی‌های محلی و دامنه‌های ‎.ru، ‎.su و ‎.рф مستقیم وصل می‌شوند. بقیهٔ ترافیک اینترنت از VPN می‌گذرد.',
    'route.custom': 'صاحب سرور برای این پروفایل قوانین مسیریابی تعیین کرده است. پس از وارد کردن، آن‌ها را در برنامه بررسی کنید.',
    'route.raw': 'این پیوندها قانون مسیریابی ندارند. مسیریابی را در برنامه تنظیم کنید.',
    'route.unknown': 'اینکه چه ترافیکی از VPN می‌گذرد به پروفایلی بستگی دارد که برنامه دریافت می‌کند. تنظیمات مسیریابی برنامه را بررسی کنید.',
    'transfer.private': 'این پیوند را فقط در دستگاه‌های خودتان استفاده کنید. هرکس آن را داشته باشد می‌تواند از VPN شما استفاده کند.',
    'conns.show': 'نمایش همهٔ {n} اتصال',
    'conns.less': 'نمایش کمتر',
    'install.other': 'روش‌های دیگر نصب',
    'install.appstore': 'اپ استور',
    'install.play': 'گوگل پلی',
    'install.apk': 'APK رسمی',
    'install.exe': 'نصب‌کنندهٔ ویندوز',
    'install.dmg': 'نصب‌کنندهٔ macOS',
    'install.deb': 'بستهٔ DEB',
    'install.rpm': 'بستهٔ RPM',
    'install.appimage': 'AppImage',
    'install.releases': 'نسخه‌های منتشرشده',
    'arch.x64': 'x64 (اینتل / AMD)',
    'arch.arm64': 'ARM64',
    'arch.universal': 'همهٔ معماری‌ها',
    'arch.apple': 'اپل سیلیکون',
    'arch.intel': 'اینتل',
    'store.ru': 'روسیه',
    'platform.choice': 'پلتفرم',
    'setup.change': 'تغییر برنامه یا دستگاه',
    'app.choice': 'برنامه',
    'platform.ios': 'iOS',
    'platform.android': 'اندروید',
    'platform.windows': 'ویندوز',
    'platform.macos': 'macOS',
    'platform.linux': 'لینوکس',
    'manual.import': 'افزودن دستی',
    'manual.desc': 'نشانی را کپی کنید، سپس این منو را در {name} باز کنید:',
    'manual.generic': 'اشتراک یا پروفایل راه دور را از طریق نشانی اضافه کنید.',
    'manual.copy': 'کپی نشانی',
    'step.connect': 'وصل شوید',
    'connect.permission': 'اگر دستگاه اجازهٔ VPN خواست، آن را تأیید کنید.',
    'connect.profile': 'پروفایل اضافه‌شده و سپس یک سرور را انتخاب کنید.',
    'connect.start': 'دکمهٔ اتصال یا روشن‌کردن را بزنید.',
    'apps.none': 'برای این پلتفرم برنامه‌ای نیست. پلتفرم دیگری را انتخاب کنید.',
    'copy.error': 'کپی خودکار ممکن نشد. متن زیر را انتخاب و کپی کنید.',
    'copy.text': 'متن برای کپی',
    'apps.desktop': 'رایانه',
    'apps.android.desktop': 'اندروید و رایانه',
    'apps.ios.android': 'iOS و اندروید',
    'apps.ios.android.macos': 'iOS، اندروید و macOS',
    language: 'زبان', close: 'بستن', copy: 'کپی', 'qr.code': 'کد QR',
    'primary.rec': 'پیشنهادی',
    clock: 'همگام\u200Cسازی ساعت',
    'clock.desc': 'ساعت دستگاه عقب است. با ساعت نادرست ممکن است اتصال برقرار نشود. به تنظیمات > تاریخ و ساعت > \u00ABتنظیم خودکار\u00BB بروید.',
    ping: '\u0645\u062A\u0635\u0644 \u0646\u0645\u06CC\u200C\u0634\u0648\u06CC\u062F\u061F',
    'ping.desc': 'همگام‌سازی خودکار ساعت را بررسی کنید و یکی از گزینه‌های اتصال بالا را امتحان کنید.',
    'ping.link': 'از صاحب سرور بخواهید meridian test را اجرا کند.',
    'install.title': 'میان‌بر صفحهٔ راه‌اندازی',
    'install.btn': 'افزودن میان‌بر',
    'sub.label': 'پیوند اشتراک',
    'import.add': 'افزودن به {name}',
    'install.shortcut': 'برای باز کردن دوبارهٔ این صفحه یک میان‌بر اضافه کنید.',
    'apps.all': 'همهٔ پلتفرم\u200Cها',
    'apps.other': 'برنامه‌های دیگر',
    'apps.update': 'برنامه را به‌روز نگه دارید',
    'apps.update.desc': 'نسخه‌های جدید مشکلات اتصال را برطرف می‌کنند و با روش‌های تازهٔ مسدودسازی همگام می‌مانند. به‌روزرسانی خودکار را در فروشگاه برنامه روشن کنید یا هر از گاهی به صفحهٔ دانلود سر بزنید.',
    'ping.red': 'پینگ قرمز یا «n/a» در برنامه به معنی خراب بودن اتصال نیست. برنامه با آزمون مخصوص خودش می‌سنجد و ممکن است آن آزمون شکست بخورد، در حالی که اتصال کار می‌کند. فقط وصل شوید و یک وب‌سایت را باز کنید.',
    'sub.refresh': 'برنامه اشتراک را خودش هم به‌طور منظم به‌روز می‌کند. برای به‌روزرسانی فوری، فهرست را به پایین بکشید یا فهرست اشتراک‌ها (یا پروفایل‌ها) را در برنامه باز کنید و «به‌روزرسانی» را بزنید.',
    'sub.launch': 'اگر برنامه گزینه‌ای مثل «به‌روزرسانی اشتراک هنگام اجرا» یا «به‌روزرسانی خودکار» دارد، آن را روشن کنید.',
    'tip.webrtc': 'حالت VPN (TUN) را روشن کنید تا برنامه ترافیک دستگاه را مسیریابی کند. قوانین مسیریابی همچنان تعیین می‌کنند چه مقصدهایی مستقیم وصل شوند.',
    router: 'روتر',
    'router.desc': 'کل شبکهٔ خانگی را متصل کنید: راهنمای راه‌اندازی',
    selfcheck: 'بررسی اتصال من',
    'selfcheck.desc': 'سه آزمون سریع از همین دستگاه و همین شبکه: ساعت، جریان داده و اشتراک. ابتدا VPN را خاموش کنید تا آزمون شبکهٔ واقعی شما را ببیند.',
    'selfcheck.run': 'شروع بررسی',
    'show.qr': 'نمایش کد QR',
    copied: '\u06A9\u067E\u06CC \u0634\u062F',
    'page_title': 'تنظیم اتصال',
    'error.title': 'تنظیم اتصال',
    'error.msg': '\u0628\u0627\u0631\u06AF\u0630\u0627\u0631\u06CC \u067E\u06CC\u06A9\u0631\u0628\u0646\u062F\u06CC \u0627\u0646\u062C\u0627\u0645 \u0646\u0634\u062F. \u0644\u0637\u0641\u0627\u064B \u0635\u0641\u062D\u0647 \u0631\u0627 \u062F\u0648\u0628\u0627\u0631\u0647 \u0628\u0627\u0631\u06AF\u0630\u0627\u0631\u06CC \u06A9\u0646\u06CC\u062F.',
    'error.retry': '\u062A\u0644\u0627\u0634 \u0645\u062C\u062F\u062F',
    'error.slow': '\u0628\u0627\u0631\u06AF\u0630\u0627\u0631\u06CC \u0628\u06CC\u0634 \u0627\u0632 \u062D\u062F \u0645\u0639\u0645\u0648\u0644 \u0637\u0648\u0644 \u0645\u06CC\u200C\u06A9\u0634\u062F\u2026',
    'hero.title': 'اتصال شما',
    'hero.for': 'اتصال {name}',
    'hero.sub': 'VPN را روی این دستگاه راه‌اندازی کنید.',
    'step.install': 'یک برنامه نصب کنید',
    'app.get': 'دریافت',
    'step.add': 'اتصال خود را اضافه کنید',
    'qr.title': 'گوشی را تنظیم می‌کنید؟',
    'qr.desc': 'اسکنر کد QR را در برنامهٔ VPN گوشی باز کنید. سپس کد را اینجا نمایش دهید و آن را اسکن کنید.',
    conns: 'همهٔ اتصال‌ها',
    'conns.desc': 'پیوندهای جداگانه قانون مسیریابی ندارند. برنامه تعیین می‌کند چه ترافیکی از VPN بگذرد.',
    'proto.reality': 'سریع‌ترین — اول این را امتحان کنید',
    'proto.xhttp': 'تشخیصش سخت‌تر است',
    'proto.hysteria2': 'UDP — برای شبکه‌های کند یا ناپایدار',
    'proto.wss': 'از طریق CDN — آخرین راه',
    'open.short': 'باز کردن',
    'tg.title': 'فقط تلگرام (بدون برنامهٔ VPN)',
    'tg.desc': 'اتصال مستقیم تلگرام بدون روشن کردن برنامهٔ VPN',
    'tg.note': 'به تلگرام iOS 13.0+، اندروید 13.0+ یا دسکتاپ 7.1+ نیاز دارد. تماس صوتی و تصویری همچنان به VPN نیاز دارد.',
    'tg.open': 'باز کردن در تلگرام',
    'tg.fallback': 'پیوند مرورگر',
  },
  zh: {
    'route.full': '互联网流量通过 VPN，本地网络直连。',
    'route.split': '匹配规则的俄罗斯目的地和本地网络直连，其他互联网流量通过 VPN。',
    'route.peers': '匹配规则的俄罗斯目的地、本地地址和已识别的 BitTorrent 对等连接直连，其他互联网流量通过 VPN。',
    'route.suffix': '本地地址及以 .ru、.su 或 .рф 结尾的域名直连，其他互联网流量通过 VPN。',
    'route.custom': '服务器所有者为此配置设置了路由规则。导入后可在应用中查看。',
    'route.raw': '这些链接不包含路由规则。请在应用中设置路由。',
    'route.unknown': '哪些流量通过 VPN 取决于应用导入的配置。请查看应用中的路由设置。',
    'transfer.private': '仅在自己的设备上使用此链接。拿到它的人都可以使用你的 VPN。',
    'conns.show': '显示全部 {n} 个连接',
    'conns.less': '收起部分连接',
    'install.other': '其他安装方式',
    'install.appstore': 'App Store',
    'install.play': 'Google Play',
    'install.apk': '官方 APK',
    'install.exe': 'Windows 安装程序',
    'install.dmg': 'macOS 安装程序',
    'install.deb': 'DEB 软件包',
    'install.rpm': 'RPM 软件包',
    'install.appimage': 'AppImage',
    'install.releases': '应用发布页',
    'arch.x64': 'x64（Intel / AMD）',
    'arch.arm64': 'ARM64',
    'arch.universal': '通用版',
    'arch.apple': 'Apple 芯片',
    'arch.intel': 'Intel',
    'store.ru': '俄罗斯',
    'platform.choice': '平台',
    'setup.change': '更换应用或设备',
    'app.choice': '应用',
    'platform.ios': 'iOS',
    'platform.android': 'Android',
    'platform.windows': 'Windows',
    'platform.macos': 'macOS',
    'platform.linux': 'Linux',
    'manual.import': '手动导入',
    'manual.desc': '复制 URL，然后在 {name} 中打开以下菜单：',
    'manual.generic': '通过 URL 添加订阅或远程配置。',
    'manual.copy': '复制 URL',
    'step.connect': '连接',
    'connect.permission': '如果设备请求 VPN 权限，请允许。',
    'connect.profile': '选择导入的配置，再选择一个服务器。',
    'connect.start': '点击连接或电源按钮。',
    'apps.none': '此平台暂无应用，请选择其他平台。',
    'copy.error': '无法自动复制。请选择下方文本并手动复制。',
    'copy.text': '待复制文本',
    'apps.desktop': '电脑',
    'apps.android.desktop': 'Android 和电脑',
    'apps.ios.android': 'iOS 和 Android',
    'apps.ios.android.macos': 'iOS、Android 和 macOS',
    language: '语言', close: '关闭', copy: '复制', 'qr.code': '二维码',
    'primary.rec': '推荐',
    clock: '时钟同步',
    'clock.desc': '设备时钟慢了。时钟不准可能导致连接失败。前往设置 > 日期与时间 > 启用“自动设置”。',
    ping: '无法连接？',
    'ping.desc': '请确认设备已开启自动校时，然后尝试上面的其他连接方式。',
    'ping.link': '请让服务器所有者运行 meridian test。',
    'install.title': '保存设置页面',
    'install.btn': '添加快捷方式',
    'sub.label': '订阅链接',
    'import.add': '添加到 {name}',
    'install.shortcut': '添加快捷方式，方便下次打开此页面。',
    'apps.all': '全平台',
    'apps.other': '更多应用',
    'apps.update': '保持应用为最新版本',
    'apps.update.desc': '新版本会修复连接问题，并应对新的封锁手段。请在应用商店中开启自动更新，或不时查看下载页面。',
    'ping.red': '应用里的延迟显示红色或“n/a”，并不代表连接坏了。应用用自己的方式测试，这种测试可能失败，而连接其实可用。直接连接，然后打开一个网站试试。',
    'sub.refresh': '应用也会定期自动刷新订阅。如需立即刷新，请下拉列表，或在应用中打开订阅（或配置）列表并点击“更新”。',
    'sub.launch': '如果应用有“启动时更新订阅”或“自动更新”之类的设置，请开启。',
    'tip.webrtc': '开启 VPN（TUN）模式，让应用接管设备流量。哪些目的地直连仍由路由规则决定。',
    router: '路由器',
    'router.desc': '让整个家庭网络都能连接：设置指南',
    selfcheck: '检查我的连接',
    'selfcheck.desc': '从此设备和网络进行三项快速检查：时钟、数据传输和订阅。请先关闭 VPN，让检查看到您真实的网络环境。',
    'selfcheck.run': '开始检查',
    'show.qr': '显示二维码',
    copied: '已复制',
    'page_title': '连接设置',
    'error.title': '连接设置',
    'error.msg': '无法加载配置。请重新加载页面。',
    'error.retry': '重试',
    'error.slow': '加载时间比预期更长\u2026',
    'hero.title': '您的连接',
    'hero.for': '{name} 的连接',
    'hero.sub': '在此设备上设置 VPN。',
    'step.install': '安装应用',
    'app.get': '获取',
    'step.add': '添加您的连接',
    'qr.title': '要设置手机吗？',
    'qr.desc': '打开手机 VPN 应用的扫码功能，然后在这里显示二维码，用手机扫描。',
    conns: '所有连接',
    'conns.desc': '单个连接链接不包含路由规则。哪些流量通过 VPN 由应用决定。',
    'proto.reality': '最快 — 请先试这个',
    'proto.xhttp': '更难被发现',
    'proto.hysteria2': 'UDP — 适合缓慢或丢包的网络',
    'proto.wss': '经由 CDN — 最后的选择',
    'open.short': '打开',
    'tg.title': '仅连接 Telegram（无需 VPN 应用）',
    'tg.desc': '无需开启 VPN 应用即可连接 Telegram',
    'tg.note': '需要 Telegram iOS 13.0+、Android 13.0+ 或桌面版 7.1+。语音和视频通话仍需使用 VPN。',
    'tg.open': '在 Telegram 中打开',
    'tg.fallback': '浏览器链接',
  },
};

/* -----------------------------------------------------------------------
 * Platform detection
 * ----------------------------------------------------------------------- */
function detectPlatform() {
  var ua = navigator.userAgent;
  if (/iPhone|iPad|iPod/i.test(ua)) return 'ios';
  if (/Mac/i.test(ua) && navigator.maxTouchPoints > 1) return 'ios';
  if (/Android/i.test(ua)) return 'android';
  if (/Win/i.test(ua)) return 'windows';
  if (/Mac/i.test(ua)) return 'macos';
  return 'linux';
}

/* -----------------------------------------------------------------------
 * App catalog — where each app runs and where the page recommends it
 * ----------------------------------------------------------------------- */
var PLATFORM_KEYS = { ios: 'iOS', android: 'Android', windows: 'Windows', macos: 'macOS', linux: 'Linux' };
var PLATFORM_ORDER = ['android', 'ios', 'windows', 'macos', 'linux'];
var ALL_PLATFORMS = ['iOS', 'Android', 'Windows', 'macOS', 'Linux'];
var selectedPlatform = detectPlatform();
var selectedApp = '';
var showAllConnections = false;
var CONNECTION_PREVIEW = 3;
var ROUTER_DOCS = 'https://getmeridian.org/{lang}/routers/';

function appPlatforms(a) {
  if (a.platforms) return a.platforms;
  /* Older config.json entries carry only a display label: a named group or
     a comma-separated list such as "iOS, Android" */
  var legacy = { 'All platforms': ALL_PLATFORMS, 'Desktop': ['Windows', 'macOS', 'Linux'],
    'Android, desktop': ['Android', 'Windows', 'macOS', 'Linux'] };
  return Object.prototype.hasOwnProperty.call(legacy, a.platform) ? legacy[a.platform] : String(a.platform).split(', ');
}

function appUrl(a, key) {
  return (a.urls && a.urls[key]) || a.url;
}

/* Apps that run on `key`: recommended ones in catalog order, then the rest.
   Catalogs without recommendations put every app in `rec`. */
function appsFor(apps, key, needDeeplink) {
  var rec = [], more = [], other = [];
  for (var i = 0; apps && i < apps.length; i++) {
    var a = apps[i];
    if (needDeeplink && !a.deeplink) continue;
    if (appPlatforms(a).indexOf(key) === -1) other.push(a);
    else if (a.recommended && a.recommended.indexOf(key) !== -1) rec.push(a);
    else more.push(a);
  }
  if (!rec.length) { rec = more; more = []; }
  return { rec: rec, more: more, other: other };
}

/* -----------------------------------------------------------------------
 * Deep link construction
 * ----------------------------------------------------------------------- */
var iosFallbackUrl = '';

function tryOpenIOS(index) {
  var el = document.querySelector('[data-ios-idx="' + index + '"]');
  if (!el) return;
  var url = el.getAttribute('data-url');
  if (!url) return;
  var start = Date.now();
  window.location.href = url;
  setTimeout(function() {
    if (iosFallbackUrl && Date.now() - start < 2000) {
      window.location.href = iosFallbackUrl;
    }
  }, 1500);
}

/* -----------------------------------------------------------------------
 * Clipboard + toast
 * ----------------------------------------------------------------------- */
function copyToClipboard(value) {
  function failed() { showCopyFallback(value); return false; }
  if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') return Promise.resolve(failed());
  try {
    return Promise.resolve(navigator.clipboard.writeText(value)).then(function() {
      var old = document.getElementById('copy-fallback');
      if (old) old.remove();
      showToast();
      try { if (navigator.vibrate) navigator.vibrate(30); } catch (e) {}
      return true;
    }, failed);
  } catch (e) { return Promise.resolve(failed()); }
}

var copyFallbackFocus = null;
function showCopyFallback(value) {
  var old = document.getElementById('copy-fallback');
  if (old) old.remove();
  copyFallbackFocus = document.activeElement;
  var box = document.createElement('section');
  box.id = 'copy-fallback'; box.className = 'copy-fallback';
  var message = document.createElement('p');
  message.setAttribute('role', 'alert'); message.setAttribute('data-t', 'copy.error');
  message.textContent = text('copy.error'); box.appendChild(message);
  var field = document.createElement('textarea');
  field.value = value; field.setAttribute('readonly', ''); field.setAttribute('dir', 'ltr');
  field.setAttribute('aria-label', text('copy.text')); field.setAttribute('data-t-aria', 'copy.text');
  field.rows = value.indexOf('\n') !== -1 ? 8 : 3;
  box.appendChild(field);
  var close = document.createElement('button');
  close.className = 'btn btn-ghost btn-sm'; close.setAttribute('data-action', 'dismiss-copy');
  close.setAttribute('data-t', 'close'); close.textContent = text('close'); box.appendChild(close);
  document.body.appendChild(box);
  field.focus(); field.select();
}

function dismissCopyFallback() {
  var box = document.getElementById('copy-fallback');
  if (box) box.remove();
  if (copyFallbackFocus && document.documentElement.contains(copyFallbackFocus)) copyFallbackFocus.focus();
  copyFallbackFocus = null;
}

function showToast() {
  var t = document.getElementById('toast');
  if (!t) return;
  /* Update toast text to current language */
  var span = t.querySelector('[data-t="copied"]');
  if (span) {
    var dict = currentLang && T[currentLang];
    if (dict && dict.copied) span.textContent = dict.copied;
    else span.textContent = 'Copied';
  }
  t.classList.add('show');
  setTimeout(function() { t.classList.remove('show'); }, 1200);
}

/* -----------------------------------------------------------------------
 * Screen Wake Lock
 * ----------------------------------------------------------------------- */
var wakeLock = null;

function requestWakeLock() {
  if (!('wakeLock' in navigator)) return;
  navigator.wakeLock.request('screen').then(function(wl) {
    wakeLock = wl;
    wl.addEventListener('release', function() { wakeLock = null; });
  }).catch(function() {});
}

document.addEventListener('visibilitychange', function() {
  if (wakeLock === null && document.visibilityState === 'visible') {
    requestWakeLock();
  }
});

/* -----------------------------------------------------------------------
 * PWA install prompt
 * ----------------------------------------------------------------------- */
var deferredInstallPrompt = null;

window.addEventListener('beforeinstallprompt', function(e) {
  e.preventDefault();
  if (window.matchMedia('(display-mode: standalone)').matches || navigator.standalone) return;
  deferredInstallPrompt = e;
  var banner = document.getElementById('install-banner');
  if (banner) banner.classList.add('show');
});

function handleInstallClick() {
  if (!deferredInstallPrompt) return;
  deferredInstallPrompt.prompt();
  deferredInstallPrompt.userChoice.then(function() {
    deferredInstallPrompt = null;
    var banner = document.getElementById('install-banner');
    if (banner) banner.classList.remove('show');
  });
}

function dismissInstallBanner() {
  deferredInstallPrompt = null;
  var banner = document.getElementById('install-banner');
  if (banner) banner.classList.remove('show');
}

/* Placeholders: {url_raw} as-is, {url_b64} standard Base64, {url} and {name}
   percent-encoded. Function replacements keep `$` in values literal. */
function buildDeepLink(template, subUrl, name) {
  var values = {};
  return template.replace(/\{(url_raw|url_b64|url|name)\}/g, function(m, key) {
    if (Object.prototype.hasOwnProperty.call(values, key)) return values[key];
    if (key === 'url_raw') values[key] = subUrl;
    else if (key === 'url') values[key] = encodeURIComponent(subUrl);
    else if (key === 'name') values[key] = encodeURIComponent(name || 'Meridian');
    /* Handlers require standard Base64 of an ASCII URL, not UTF-16 bytes.
       Keep ASCII subscriptions verbatim; URL serializes Unicode when needed. */
    else values[key] = btoa(/[^\x00-\x7f]/.test(subUrl) ? new URL(subUrl).href : subUrl);
    return values[key];
  });
}

/* -----------------------------------------------------------------------
 * Clock skew detection
 * ----------------------------------------------------------------------- */
/* Same threshold as selfcheck.js and the CLI (core/defaults.py). A config
   generated in the device's future means the device clock is behind; a clock
   ahead looks like an old config here, so selfcheck.js reads the server's
   Date header for both directions. */
var CLOCK_WARN_MS = 60000;

function checkClockSkew(generatedAt) {
  if (!generatedAt) return 'ok';
  try {
    var serverTime = new Date(generatedAt).getTime();
    var age = Date.now() - serverTime;
    /* If page was generated more than 1h ago, can't reliably detect skew */
    if (Math.abs(age) > 3600000) return 'ok';
    return age < -CLOCK_WARN_MS ? 'bad' : 'ok';
  } catch (e) { return 'ok'; }
}

/* -----------------------------------------------------------------------
 * Validation helpers
 * ----------------------------------------------------------------------- */
var SKIP_NAMES = ['default', 'demo', 'test', 'client'];

function isPersonalName(name) {
  return name && SKIP_NAMES.indexOf(name.toLowerCase()) === -1;
}

/* Defense-in-depth for QR data injected into <img src> */
var B64_RE = /^[A-Za-z0-9+/=]+$/;
function isValidBase64(s) { return s && B64_RE.test(s); }

function object(value) { return !!value && typeof value === 'object' && !Array.isArray(value); }
function string(value, max, empty) { return typeof value === 'string' && (empty || value.length > 0) && value.length <= max; }
function webUrl(value, httpsOnly) {
  if (!string(value, 16384) || /[\u0000-\u001f\u007f]/.test(value)) return false;
  try {
    var url = new URL(value);
    return !url.username && !url.password && (url.protocol === 'https:' || (!httpsOnly && url.protocol === 'http:'));
  } catch (e) { return false; }
}
function imageSource(value) {
  if (!string(value, 2 * 1024 * 1024)) return false;
  if (/^data:image\/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/]+={0,2}$/.test(value)) return true;
  try {
    var url = new URL(value, location.href);
    return url.origin === location.origin && !url.username && !url.password && !url.search && !url.hash &&
      /\/pwa\/[a-z0-9-]+\.(svg|webp|png)$/.test(url.pathname);
  } catch (e) { return false; }
}
function platformList(list) {
  return Array.isArray(list) && list.length > 0 && list.length <= 5 && list.every(function(key, i) {
    return ALL_PLATFORMS.indexOf(key) !== -1 && list.indexOf(key) === i;
  });
}
function importTemplate(value) {
  if (!string(value, 512) || /[\u0000-\u001f\u007f]/.test(value)) return false;
  var schemes = ['happ', 'flclashx', 'clash', 'throne', 'sub', 'streisand', 'v2raytun', 'v2rayng',
    'sn', 'flclash', 'sing-box', 'hiddify', 'karing', 'v2box', 'stash'];
  var scheme = /^([a-z][a-z0-9+.-]*):\/\//.exec(value);
  return !!scheme && schemes.indexOf(scheme[1]) !== -1 && /\{url(?:_raw|_b64)?\}/.test(value) &&
    !/[{}]/.test(value.replace(/\{(?:url_raw|url_b64|url|name)\}/g, ''));
}
function localizedRecord(value, steps) {
  if (!object(value)) return false;
  return ['en', 'ru', 'fa', 'zh'].every(function(lang) {
    var entry = value[lang];
    return steps ? Array.isArray(entry) && entry.length >= 3 && entry.length <= 8 &&
      entry.every(function(line) { return string(line, 360); }) : string(entry, 360);
  });
}
function validInstallers(routes, platforms) {
  return Array.isArray(routes) && routes.length <= 24 && routes.every(function(route) {
    return object(route) && platforms.indexOf(route.platform) !== -1 && webUrl(route.url, true) &&
      ['appstore', 'play', 'apk', 'exe', 'dmg', 'deb', 'rpm', 'appimage', 'releases'].indexOf(route.kind) !== -1 &&
      (route.arch === undefined || ['x64', 'arm64', 'universal'].indexOf(route.arch) !== -1) &&
      (route.region === undefined || route.region === 'ru');
  });
}
function validApps(apps) {
  if (!Array.isArray(apps) || !apps.length || apps.length > 64) return false;
  var names = [];
  return apps.every(function(app) {
    if (!object(app) || !string(app.name, 80) || names.indexOf(app.name) !== -1 || !string(app.platform, 80) || !webUrl(app.url, true)) return false;
    names.push(app.name);
    var platforms = appPlatforms(app);
    if (!platformList(platforms)) return false;
    if (app.recommended !== undefined && (!platformList(app.recommended) || !app.recommended.every(function(key) { return platforms.indexOf(key) !== -1; }))) return false;
    if (app.urls !== undefined && (!object(app.urls) || !Object.keys(app.urls).every(function(key) {
      return platforms.indexOf(key) !== -1 && webUrl(app.urls[key], true);
    }))) return false;
    if (app.deeplink !== undefined && !importTemplate(app.deeplink)) return false;
    if (app.manual !== undefined && !localizedRecord(app.manual, false)) return false;
    if (app.connect !== undefined && !localizedRecord(app.connect, true)) return false;
    if (app.tun !== undefined && !localizedRecord(app.tun, false)) return false;
    if (app.installers !== undefined && !validInstallers(app.installers, platforms)) return false;
    return app.icon === undefined || imageSource(app.icon);
  });
}
function validCatalog(value) { return object(value) && value.version === 1 && validApps(value.apps); }
function validConfig(config) {
  if (!object(config) || config.version !== 1 || !Array.isArray(config.protocols) || config.protocols.length > 2048 || !validApps(config.apps)) return false;
  var labels = ['client_name', 'server_name', 'server_ip', 'domain'];
  if (!labels.every(function(key) { return config[key] === undefined || string(config[key], 256, true); })) return false;
  if (config.generated_at !== undefined && (!string(config.generated_at, 40) || !isFinite(Date.parse(config.generated_at)))) return false;
  if (config.subscription_url !== undefined && config.subscription_url !== '' && !webUrl(config.subscription_url, false)) return false;
  if (config.server_icon !== undefined && (!string(config.server_icon, 2 * 1024 * 1024, true) ||
      (config.server_icon.indexOf('data:') === 0 ? !imageSource(config.server_icon) : config.server_icon.length > 64))) return false;
  if (config.color !== undefined && ['ocean', 'sunset', 'forest', 'lavender', 'rose', 'slate', ''].indexOf(config.color) === -1) return false;
  if (config.subscription_qr_b64 !== undefined && !string(config.subscription_qr_b64, 1024 * 1024, true)) return false;
  if (config.telegram_proxies !== undefined) {
    if (!Array.isArray(config.telegram_proxies) || config.telegram_proxies.length > 64) return false;
    var validTelegram = config.telegram_proxies.every(function(item) {
      return object(item) && string(item.label, 256) && string(item.tg_url, 2048) && string(item.web_url, 2048) &&
        item.tg_url.indexOf('tg://webproxy?') === 0 && item.web_url.indexOf('https://t.me/webproxy?') === 0 &&
        (item.qr_b64 === undefined || string(item.qr_b64, 1024 * 1024, true));
    });
    if (!validTelegram) return false;
  }
  return config.protocols.every(function(proto) {
    return object(proto) && string(proto.key, 40) && string(proto.label, 512, true) && string(proto.url, 16384) &&
      /^(vless|hysteria2|hy2|vmess|ss|trojan):\/\//.test(proto.url) &&
      (proto.qr_b64 === undefined || string(proto.qr_b64, 1024 * 1024, true)) &&
      (proto.recommended === undefined || typeof proto.recommended === 'boolean');
  });
}

var iosButtonIndex = 0;

/* -----------------------------------------------------------------------
 * SVG icons (inline, no external requests)
 * ----------------------------------------------------------------------- */
function svg(body, size) {
  return '<svg xmlns="http://www.w3.org/2000/svg" width="' + size + '" height="' + size + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + '</svg>';
}
var ICON_BRAND = '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30" viewBox="6 6 52 52" fill="none" aria-hidden="true">' +
  '<defs><mask id="m-kh"><rect width="64" height="64" fill="#fff"/>' +
  '<circle cx="32" cy="29.4" r="3.9" fill="#000"/>' +
  '<path d="M29.5 31.8h5L36.2 46H27.8Z" fill="#000"/></mask></defs>' +
  '<g mask="url(#m-kh)" stroke="currentColor" stroke-width="2.3" stroke-linejoin="miter" stroke-miterlimit="3">' +
  '<path d="M32 8 56 32 32 56 8 32Z"/><circle cx="32" cy="29.4" r="5.1"/>' +
  '<path d="M28.6 33 26.7 46.8M35.4 33 37.3 46.8"/>' +
  '<path d="M32 8V24.3M8 32H26.9M56 32H37.1"/>' +
  '<path d="M32 8 26.2 25.2M32 8 37.8 25.2M20 20 27.6 26.2M44 20 36.4 26.2"/>' +
  '<path d="M8 32 26.2 25.2M56 32 37.8 25.2M8 32 25.8 37.4M56 32 38.2 37.4"/>' +
  '<path d="M20 44 27 37.4M44 44 37 37.4M32 56 26.7 45.6M32 56 37.3 45.6"/></g>' +
  '<path d="M32 55.4V42.2" stroke="currentColor" stroke-width="2.3"/></svg>';
var ICON_COPY = svg('<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>', 15);
var ICON_QR = svg('<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM20 14v.01M14 20v.01M17 20h4v-3"/>', 15);
var ICON_PLUS = svg('<path d="M12 5v14M5 12h14"/>', 16);
var ICON_LIST = svg('<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>', 18);
var ICON_HELP = svg('<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01"/>', 18);
var ICON_ROUTER = svg('<rect x="2" y="14" width="20" height="7" rx="2"/><path d="M6 17.5h.01M10 17.5h.01M15 14V9M8.5 8.5a6 6 0 0 1 13 0M11.5 10.5a3 3 0 0 1 7 0"/>', 18);
var ICON_SEND = svg('<path d="M22 2 11 13"/><path d="m22 2-7 20-4-9-9-4Z"/>', 18);
var ICON_CHEVRON = svg('<path d="m9 18 6-6-6-6"/>', 16);

/* -----------------------------------------------------------------------
 * Page rendering from config.json
 * ----------------------------------------------------------------------- */
function renderPage(config) {
  var app = document.getElementById('app');
  if (!app) return;
  var platform = selectedPlatform;
  iosButtonIndex = 0;
  var html = '';

  if (['ocean', 'sunset', 'forest', 'lavender', 'rose', 'slate'].indexOf(config.color) !== -1)
    document.documentElement.setAttribute('data-palette', config.color);

  html += '<div class="masthead">' + renderHero(config) + renderTopBar() + '</div>';

  if (checkClockSkew(config.generated_at) === 'bad') {
    html += '<div class="notice notice-bad">';
    html += '<strong data-t="clock">Clock Sync Required</strong>';
    html += '<span data-t="clock.desc">Your device clock is behind. Connections can fail when the clock is wrong. Go to Settings &gt; Date &amp; Time &gt; enable "Set Automatically".</span>';
    html += '</div>';
  }

  html += '<div class="account-overview" id="account-overview" hidden><a class="account-jump" href="#account-panel">' +
    '<span id="account-jump-label"></span>' + ICON_CHEVRON + '</a><span id="account-signal" role="status"></span>' +
    '<p id="account-warning" hidden></p><div id="unavailable-contact" hidden></div></div>';
  html += '<section class="notice owner-notice" id="owner-notice" aria-live="polite" hidden></section>';

  /* iOS "Open" falls back to the first recommended iOS app */
  var iosApps = appsFor(config.apps, 'iOS', false).rec;
  iosFallbackUrl = iosApps.length ? appUrl(iosApps[0], 'iOS') : '';

  var subUrl = config.subscription_url || '';
  html += renderSetup(config.apps, platform, subUrl, config.server_name || 'Meridian', config.subscription_qr_b64, config.routing);

  html += '<section class="card account" id="account-panel" tabindex="-1" aria-labelledby="account-heading" hidden></section>';
  html += '<div class="panels">';
  html += renderTelegramProxies(config);
  html += renderConnections(config, platform, !subUrl);
  html += renderTrouble();
  var routerHref = ROUTER_DOCS.replace('{lang}', currentLang);
  html += '<a class="panel panel-link" href="' + escapeHtml(routerHref) + '" target="_blank" rel="noopener">';
  html += '<span class="panel-icon">' + ICON_ROUTER + '</span>';
  html += '<span class="panel-text"><strong data-t="router">Router</strong>';
  html += '<span data-t="router.desc">Connect your whole home network: setup guide</span></span>';
  html += '<span class="panel-chevron">' + ICON_CHEVRON + '</span>';
  html += '</a>';
  html += '</div>';

  html += '<div class="install-banner' + (deferredInstallPrompt ? ' show' : '') + '" id="install-banner">';
  html += '<div class="install-banner-text"><strong data-t="install.title">Keep this setup page</strong><span data-t="install.shortcut">Add a shortcut to open this page again.</span></div>';
  html += '<button class="btn btn-primary btn-sm" data-action="install" data-t="install.btn">Add shortcut</button>';
  html += '<button class="install-dismiss" data-action="dismiss" data-t-aria="close" aria-label="Close">&times;</button>';
  html += '</div>';

  app.innerHTML = html;

  if (window.MeridianContact) window.MeridianContact.mount(document.getElementById('owner-contact'), config.owner_contact, currentLang);
  if (window.MeridianNotice) window.MeridianNotice.mount(document.getElementById('owner-notice'), config.notice, currentLang);

  loadSelfCheck();
  requestWakeLock();
  applyI18n(config.client_name, config.server_name);
  highlightActiveLang();
  loadAccountPanel();
  document.dispatchEvent(new Event('meridian-render'));
}

function renderTopBar() {
  var html = '<div class="topbar"><div class="lang-bar" role="group" data-t-aria="language" aria-label="Language">';
  var langs = [['en', 'EN'], ['ru', 'RU'], ['fa', 'FA'], ['zh', '中文']];
  var titles = { en: 'English', ru: 'Русский', fa: 'فارسی', zh: '中文' };
  for (var i = 0; i < langs.length; i++) {
    html += '<button class="lang-btn" data-lang="' + langs[i][0] + '" data-action="lang" title="' + titles[langs[i][0]] + '" lang="' + langs[i][0] + '">' + langs[i][1] + '</button>';
  }
  return html + '</div></div>';
}

function renderHero(config) {
  var html = '<header class="hero"><div class="hero-mark">';
  var icon = config.server_icon;
  if (icon && icon.indexOf('data:image/') === 0) {
    html += '<img src="' + escapeHtml(icon) + '" alt="" width="56" height="56">';
  } else if (icon) {
    html += '<span class="hero-emoji">' + escapeHtml(icon) + '</span>';
  } else {
    html += ICON_BRAND;
  }
  html += '</div><div class="hero-text">';
  if (config.server_name) {
    html += '<h1>' + escapeHtml(config.server_name) + '</h1>';
  } else {
    html += '<h1 data-t="hero.title">Your connection</h1>';
    var codes = validCountries(config.exit_countries);
    if (codes.length) html += '<p class="hero-place" data-countries="' + codes.join(',') + '"></p>';
  }
  if (isPersonalName(config.client_name)) {
    html += '<p data-t="hero.for">Connection for ' + escapeHtml(capitalize(config.client_name)) + '</p>';
  } else {
    html += '<p data-t="hero.sub">Set up your VPN on this device.</p>';
  }
  return html + '</div></header>';
}

function validCountries(list) {
  var codes = [];
  for (var i = 0; list && i < list.length; i++) {
    if (typeof list[i] === 'string' && /^[A-Z]{2}$/.test(list[i])) codes.push(list[i]);
  }
  return codes;
}

function countryFlag(code) {
  return String.fromCharCode(0xD83C, 0xDDE6 + code.charCodeAt(0) - 65, 0xD83C, 0xDDE6 + code.charCodeAt(1) - 65);
}

function countryName(code, lang) {
  try {
    if (window.Intl && Intl.DisplayNames) return new Intl.DisplayNames([lang], { type: 'region' }).of(code) || code;
  } catch (e) { /* unknown locale or region: keep the code */ }
  return code;
}

/* Exit countries are data: named in the page language, never via data-t */
function fillPlaces(lang) {
  document.querySelectorAll('[data-countries]').forEach(function(el) {
    var codes = el.dataset.countries.split(',');
    var parts = [];
    for (var i = 0; i < codes.length; i++) parts.push(countryFlag(codes[i]) + ' ' + countryName(codes[i], lang));
    el.textContent = parts.join(' · ');
  });
}

/* -----------------------------------------------------------------------
 * Setup card: 1. install an app, 2. add the subscription to it
 * ----------------------------------------------------------------------- */
function renderAppMark(a, size) {
  if (a.icon) {
    return '<img class="app-mark" src="' + escapeHtml(a.icon) + '" alt="" width="' + size + '" height="' + size + '">';
  }
  return '<span class="app-mark app-mark-letter">' + escapeHtml(a.name.charAt(0)) + '</span>';
}

function renderAppRow(a, platform) {
  var key = PLATFORM_KEYS[platform] || 'Linux';
  var html = '<a class="app-row" data-ui-key="install-' + escapeHtml(a.name + '-' + key) + '" href="' + escapeHtml(appUrl(a, key)) + '" target="_blank" rel="noopener">';
  html += renderAppMark(a, 40);
  html += '<span class="app-row-text"><strong>' + escapeHtml(a.name) + '</strong>';
  html += '<span>' + escapeHtml(text('platform.' + platform, key)) + '</span></span>';
  var kind = 'app.get';
  var host = new URL(appUrl(a, key)).hostname;
  if (host === 'play.google.com') kind = 'install.play';
  else if (host === 'apps.apple.com') kind = 'install.appstore';
  html += '<span class="app-row-get" data-t="' + kind + '">' + escapeHtml(text(kind, 'Get')) + '</span>';
  return html + '</a>';
}

function installerLabel(route) {
  var label = text('install.' + route.kind);
  if (route.arch) {
    var arch = route.arch;
    if (route.platform === 'macOS') arch = arch === 'arm64' ? 'apple' : 'intel';
    label += ' · ' + text('arch.' + arch);
  }
  if (route.region === 'ru') label += ' · ' + text('store.ru');
  return label;
}

function renderInstallAlternatives(app, platform) {
  var routes = app.installers || [];
  var links = '';
  for (var i = 0; i < routes.length; i++) {
    var route = routes[i];
    if (route.platform !== platform || route.url === appUrl(app, platform)) continue;
    links += '<li><a href="' + escapeHtml(route.url) + '" target="_blank" rel="noopener">' + escapeHtml(installerLabel(route)) + '</a></li>';
  }
  return links ? renderDisclosure('<span data-t="install.other">Other install options</span>',
    '<ul class="install-routes">' + links + '</ul>', 'install-alternatives') : '';
}

function renderImportButton(a, subUrl, serverName, primary) {
  var href;
  try { href = buildDeepLink(a.deeplink, subUrl, serverName); }
  catch (e) { return ''; }
  var html = '<a data-import data-ui-key="import-' + escapeHtml(a.name) + '" class="btn btn-block ' + (primary ? 'btn-primary' : 'btn-soft') + '" href="' + escapeHtml(href) + '">';
  html += a.icon ? renderAppMark(a, 22) : ICON_PLUS;
  html += '<span data-t="import.add" data-t-name="' + escapeHtml(a.name) + '">Add to ' + escapeHtml(a.name) + '</span>';
  return html + '</a>';
}

function renderDisclosure(label, body, key, cls) {
  return '<details class="disclose' + (cls ? ' ' + cls : '') + '"' + (key ? ' data-disclosure="' + key + '"' : '') + '><summary' + (key ? ' data-ui-key="summary-' + key + '"' : '') + '>' + label + ICON_CHEVRON + '</summary>' +
    '<div class="disclose-body">' + body + '</div></details>';
}

function renderSubUrl(subUrl, compact) {
  if (compact) {
    /* Beside a visible URL, copying is an action, not a second field. */
    return '<button class="btn btn-soft btn-block" data-ui-key="subscription-copy" data-action="copy" data-url="' + escapeHtml(subUrl) + '">' +
      ICON_COPY + '<span data-t="manual.copy">Copy URL</span></button>';
  }
  return '<button class="sub-url" data-ui-key="subscription-copy" data-action="copy" data-url="' + escapeHtml(subUrl) + '">' +
    '<span class="sub-url-value">' + escapeHtml(subUrl) + '</span>' + ICON_COPY + '</button>';
}

function renderQr(b64, cls) {
  return '<div class="qr ' + cls + '"><img src="data:image/png;base64,' + b64 + '" data-t-alt="qr.code" alt="QR code" width="200" height="200"></div>';
}

function chooseApp(apps, key) {
  var groups = appsFor(apps, key, false);
  var available = groups.rec.concat(groups.more);
  for (var i = 0; i < available.length; i++) if (available[i].name === selectedApp) return available[i];
  var app = available[0] || null;
  selectedApp = app ? app.name : '';
  return app;
}

function renderPickers(apps, platform, chosen) {
  var html = '<div class="setup-pickers"><label for="platform-choice"><span data-t="platform.choice">Platform</span>';
  html += '<select id="platform-choice" data-ui-key="platform-choice">';
  for (var i = 0; i < PLATFORM_ORDER.length; i++) {
    var key = PLATFORM_ORDER[i];
    html += '<option value="' + key + '"' + (key === platform ? ' selected' : '') + '>' +
      escapeHtml(text('platform.' + key, PLATFORM_KEYS[key])) + '</option>';
  }
  html += '</select></label><label for="app-choice"><span data-t="app.choice">App</span>';
  html += '<select id="app-choice" data-ui-key="app-choice"' + (!chosen ? ' disabled' : '') + '>';
  var groups = appsFor(apps, PLATFORM_KEYS[platform], false);
  var lists = [groups.rec, groups.more];
  for (var j = 0; j < lists.length; j++) {
    if (!lists[j].length) continue;
    html += '<optgroup label="' + escapeHtml(j ? text('apps.other', 'More apps') : text('primary.rec', 'Recommended')) + '">';
    for (var k = 0; k < lists[j].length; k++) {
      var app = lists[j][k];
      html += '<option value="' + escapeHtml(app.name) + '"' + (chosen && app.name === chosen.name ? ' selected' : '') + '>' + escapeHtml(app.name) + '</option>';
    }
    html += '</optgroup>';
  }
  return html + '</select></label></div>';
}

function privateTransfer() {
  return '<p class="muted" data-t="transfer.private">' + escapeHtml(text('transfer.private')) + '</p>';
}

function renderManualImport(app, subUrl, direct) {
  var menu = app && app.manual && app.manual[currentLang];
  var body = '<p class="muted">' + escapeHtml(text('manual.desc').replace('{name}', app ? app.name : text('app.choice'))) + '</p>';
  body += '<p class="manual-path">' + escapeHtml(menu || text('manual.generic')) + '</p>';
  body += '<textarea class="manual-url" data-ui-key="manual-url" data-action="select-text" data-t-aria="sub.label" aria-label="Subscription URL" dir="ltr" readonly rows="2">' + escapeHtml(subUrl) + '</textarea>';
  body += renderSubUrl(subUrl, true) + privateTransfer();
  var label = '<span data-t="manual.import">Import manually</span>';
  return direct ? '<div class="manual-import manual-direct"><strong>' + label + '</strong>' + body + '</div>' :
    renderDisclosure(label, body, 'manual-import', 'manual-import');
}

function renderConnectSteps(app, mobile) {
  var steps = app && app.connect && app.connect[currentLang];
  steps = steps ? steps.slice() : [text('connect.permission'), text('connect.profile'), text('connect.start')];
  if (!mobile && app && app.tun && app.tun[currentLang]) steps.splice(steps.length - 1, 0, app.tun[currentLang]);
  var html = '<div class="step"><span class="step-num">3</span><div class="step-body">';
  html += '<h2 data-t="step.connect">Connect</h2><ol class="connect-steps">';
  for (var i = 0; i < steps.length; i++) html += '<li>' + escapeHtml(steps[i]) + '</li>';
  return html + '</ol></div></div>';
}

function routingText(policy, app) {
  var format = app && app.format;
  if (policy === 'app-dependent' || !format) return text('route.unknown');
  if (format === 'base64') return text('route.raw');
  if (['xray-json', 'mihomo', 'stash', 'singbox'].indexOf(format) < 0) return text('route.unknown');
  if (policy === 'full' || policy === 'custom') return text('route.' + policy);
  if (policy === 'ru-split') return text(format === 'xray-json' ? 'route.peers' : format === 'singbox' ? 'route.suffix' : 'route.split');
  return text('route.unknown');
}

function renderSetup(apps, platform, subUrl, serverName, subQrB64, routing) {
  var key = PLATFORM_KEYS[platform] || 'Linux';
  var mobile = platform === 'ios' || platform === 'android';
  var chosen = chooseApp(apps, key);
  var hasQr = subUrl && isValidBase64(subQrB64);
  var aside = hasQr && !mobile;
  var html = '<section id="setup-card" class="card setup' + (aside ? ' setup-wide' : '') + '"><div class="setup-steps">';
  html += '<div class="step"><span class="step-num">1</span><div class="step-body">';
  html += '<h2 data-t="step.install">Install an app</h2>';
  html += chosen ? '<div class="app-list">' + renderAppRow(chosen, platform) + '</div>' :
    '<p class="muted" data-t="apps.none">No apps for this platform. Choose another platform.</p>';
  var pickers = renderPickers(apps, platform, chosen);
  html += chosen ? '<div class="setup-options">' +
    renderDisclosure('<span data-t="setup.change">Change app or device</span>', pickers, 'app-choices') +
    renderInstallAlternatives(chosen, key) + '</div>' : pickers;
  html += '</div></div>';
  if (subUrl) {
    html += '<div class="step"><span class="step-num">2</span><div class="step-body">';
    html += '<h2 data-t="step.add">Add your connection</h2>';
    html += '<p class="muted" id="import-routing">' + escapeHtml(routingText(routing, chosen)) + '</p>';
    html += '<p class="muted import-status" id="import-status" role="status" hidden></p>';
    var button = chosen && chosen.deeplink ? renderImportButton(chosen, subUrl, serverName, true) : '';
    html += '<div class="import-actions">' + button + renderManualImport(chosen, subUrl, !button) + '</div>';
    if (hasQr && mobile) html += renderDisclosure('<span data-t="show.qr">Show QR code</span>', renderQr(subQrB64, 'qr-inline') + privateTransfer(), 'subscription-qr');
    html += '</div></div>';
    html += renderConnectSteps(chosen, mobile);
  }
  html += '</div>';
  if (aside) {
    html += '<aside class="setup-qr"><span class="transfer-mark" aria-hidden="true">' + ICON_QR + '</span>';
    html += '<strong data-t="qr.title">Setting up a phone?</strong>';
    html += '<span data-t="qr.desc">Open the QR scanner in your phone’s VPN app, then show the code here and scan it.</span>';
    html += renderDisclosure('<span data-t="show.qr">Show QR code</span>', renderQr(subQrB64, 'qr-aside') + privateTransfer(), 'desktop-qr') + '</aside>';
  }
  return html + '</section>';
}

/* Refresh only setup when the optional catalog arrives: a self-check may be
   running, and the visitor may have opened instructions or focused an action. */
function updateSetup(config) {
  var old = document.getElementById('setup-card');
  if (!old) return;
  var open = {};
  old.querySelectorAll('[data-disclosure]').forEach(function(el) { open[el.dataset.disclosure] = el.open; });
  var active = document.activeElement;
  var focusKey = active && old.contains(active) && active.getAttribute('data-ui-key');
  var selection = focusKey && typeof active.selectionStart === 'number' ? [active.selectionStart, active.selectionEnd] : null;
  var holder = document.createElement('div');
  holder.innerHTML = renderSetup(config.apps, selectedPlatform, config.subscription_url || '', config.server_name || 'Meridian', config.subscription_qr_b64, config.routing);
  var fresh = holder.firstElementChild;
  old.parentNode.replaceChild(fresh, old);
  fresh.querySelectorAll('[data-disclosure]').forEach(function(el) { el.open = !!open[el.dataset.disclosure]; });
  applyI18n(config.client_name, config.server_name);
  if (focusKey) fresh.querySelectorAll('[data-ui-key]').forEach(function(el) {
    if (el.dataset.uiKey !== focusKey) return;
    el.focus();
    if (selection && el.setSelectionRange) el.setSelectionRange(selection[0], selection[1]);
  });
  document.dispatchEvent(new Event('meridian-setup'));
}

/* -----------------------------------------------------------------------
 * Secondary panels: individual links, troubleshooting
 * ----------------------------------------------------------------------- */
var PROTOCOL_HINTS = {
  reality: '<span data-t="proto.reality">Fastest — try first</span>',
  xhttp: '<span data-t="proto.xhttp">Harder to detect</span>',
  hysteria2: '<span data-t="proto.hysteria2">UDP — for slow or lossy networks</span>',
  wss: '<span data-t="proto.wss">Through a CDN — last resort</span>'
};

function renderConnection(proto, platform) {
  var url = escapeHtml(proto.url);
  var hasQr = isValidBase64(proto.qr_b64);
  var html = '<div class="conn"><div class="conn-main"><div class="conn-text">';
  html += '<span class="conn-name">' + escapeHtml(proto.label) + '</span>';
  html += '<span class="conn-meta">';
  if (proto.recommended) html += '<span class="badge" data-t="primary.rec">Recommended</span>';
  if (PROTOCOL_HINTS.hasOwnProperty(proto.key)) html += PROTOCOL_HINTS[proto.key];
  html += '</span></div><div class="conn-actions">';
  if (platform === 'ios') {
    html += '<a data-import href="#" class="btn btn-soft btn-sm" data-ios-idx="' + (iosButtonIndex++) + '" data-url="' + url + '" data-action="open-ios" data-t="open.short">Open</a>';
  } else {
    html += '<a data-import href="' + url + '" class="btn btn-soft btn-sm" data-t="open.short">Open</a>';
  }
  html += '<button class="btn btn-ghost btn-icon" data-action="copy" data-url="' + url + '" data-t-aria="copy" aria-label="Copy">' + ICON_COPY + '</button>';
  if (hasQr) html += '<button class="btn btn-ghost btn-icon" data-action="toggle-qr" data-t-aria="qr.code" aria-expanded="false" aria-label="QR code">' + ICON_QR + '</button>';
  html += '</div></div>';
  if (hasQr) html += '<div class="conn-qr" hidden>' + renderQr(proto.qr_b64, 'qr-inline') + '</div>';
  return html + '</div>';
}

function renderTelegramProxies(config) {
  var list = config.telegram_proxies || [];
  if (!list.length) return '';
  var rows = '';
  for (var i = 0; i < list.length; i++) {
    var item = list[i];
    var tgUrl = escapeHtml(item.tg_url);
    var webUrl = escapeHtml(item.web_url);
    var hasQr = isValidBase64(item.qr_b64);
    rows += '<div class="conn"><div class="conn-main"><div class="conn-text"><span class="conn-name">' +
      escapeHtml(item.label) + '</span></div><div class="conn-actions">' +
      '<a data-import href="' + tgUrl + '" class="btn btn-primary btn-sm" data-t="tg.open">Open in Telegram</a>' +
      '<a data-import href="' + webUrl + '" class="btn btn-soft btn-sm" target="_blank" rel="noopener noreferrer" data-t="tg.fallback">Browser link</a>' +
      '<button class="btn btn-ghost btn-icon" data-action="copy" data-url="' + webUrl + '" data-t-aria="copy" aria-label="Copy">' + ICON_COPY + '</button>';
    if (hasQr) {
      rows += '<button class="btn btn-ghost btn-icon" data-action="toggle-qr" data-t-aria="qr.code" aria-expanded="false" aria-label="QR code">' + ICON_QR + '</button>';
    }
    rows += '</div></div>';
    if (hasQr) rows += '<div class="conn-qr" hidden>' + renderQr(item.qr_b64, 'qr-inline') + '</div>';
    rows += '</div>';
  }
  var html = '<details id="telegram-proxy-panel" class="panel" open><summary>';
  html += '<span class="panel-icon">' + ICON_SEND + '</span>';
  html += '<span class="panel-text"><strong data-t="tg.title">Telegram only (no VPN app)</strong>';
  html += '<span data-t="tg.desc">Connect Telegram without turning on a VPN app</span></span>';
  html += '<span class="count">' + formatCount(list.length) + '</span><span class="panel-chevron">' + ICON_CHEVRON + '</span>';
  html += '</summary><div class="panel-body conn-list">' + rows;
  html += '<p class="card-hint" data-t="tg.note">Requires Telegram iOS 13.0+, Android 13.0+, or Desktop 7.1+. Voice and video calls still need the VPN.</p>';
  html += '</div></details>';
  return html;
}

function renderConnections(config, platform, open) {
  var rows = '';
  var protocols = config.protocols || [];
  var count = protocols.length;
  var preview = Math.min(count, CONNECTION_PREVIEW);
  for (var i = 0; i < preview; i++) rows += renderConnection(protocols[i], platform);
  if (count > preview) {
    var rest = '';
    if (showAllConnections) for (var j = preview; j < count; j++) rest += renderConnection(protocols[j], platform);
    rows += '<div class="conn-extra" id="more-connections"' + (showAllConnections ? '' : ' hidden') + '>' + rest + '</div>';
    rows += '<button class="btn btn-ghost btn-sm" data-action="show-connections" aria-controls="more-connections" aria-expanded="' +
      (showAllConnections ? 'true' : 'false') + '" data-t="' + (showAllConnections ? 'conns.less' : 'conns.show') + '" data-t-count="' + count + '">' +
      escapeHtml(showAllConnections ? text('conns.less') : text('conns.show').replace('{n}', formatCount(count))) + '</button>';
  }
  if (!count) return '';
  var html = '<details id="connections-panel" class="panel"' + (open ? ' open' : '') + '><summary>';
  html += '<span class="panel-icon">' + ICON_LIST + '</span>';
  html += '<span class="panel-text"><strong data-t="conns">All connections</strong>';
  html += '<span data-t="conns.desc">Individual links contain no routing rules. Your app chooses which traffic uses the VPN.</span></span>';
  html += '<span class="count">' + formatCount(count) + '</span><span class="panel-chevron">' + ICON_CHEVRON + '</span>';
  html += '</summary><div class="panel-body conn-list">' + rows + '</div></details>';
  return html;
}

function formatCount(count) {
  try { return new Intl.NumberFormat(currentLang).format(count); } catch (e) { return String(count); }
}

function toggleConnections(button) {
  var extra = document.getElementById('more-connections');
  var config = window._meridianConfig;
  if (!extra || !config) return;
  showAllConnections = !showAllConnections;
  if (showAllConnections && !extra.firstElementChild) {
    var html = '';
    for (var i = CONNECTION_PREVIEW; i < config.protocols.length; i++) html += renderConnection(config.protocols[i], selectedPlatform);
    extra.innerHTML = html;
  }
  extra.hidden = !showAllConnections;
  button.setAttribute('aria-expanded', showAllConnections ? 'true' : 'false');
  button.setAttribute('data-t', showAllConnections ? 'conns.less' : 'conns.show');
  applyI18n(config.client_name, config.server_name);
  document.dispatchEvent(new Event('meridian-setup'));
}

function renderTrouble() {
  var html = '<details class="panel"><summary>';
  html += '<span class="panel-icon">' + ICON_HELP + '</span>';
  html += '<span class="panel-text"><strong data-t="ping">Not connecting?</strong>';
  html += '<span data-t="selfcheck">Check my connection</span></span>';
  html += '<span class="panel-chevron">' + ICON_CHEVRON + '</span>';
  html += '</summary><div class="panel-body">';
  html += '<ul class="tips">';
  html += '<li data-t="ping.red">A red or “n/a” ping in your app does not mean the connection is broken. Apps test with their own probe, which can fail while the tunnel works. Just connect and open a website.</li>';
  html += '<li data-t="ping.desc">Check automatic time sync on your device, then try another connection option above.</li>';
  html += '<li data-t="sub.refresh">Your app also refreshes the subscription regularly on its own. To refresh it now, pull the list down, or open the subscription (or profile) list in the app and tap Update.</li>';
  html += '<li data-t="sub.launch">If your app has a setting like “update subscription on launch” or “auto-update”, turn it on.</li>';
  html += '<li data-t="tip.webrtc">Turn on VPN (TUN) mode to let the app route device traffic. Its routing rules still decide which destinations connect directly.</li>';
  html += '<li><strong data-t="apps.update">Keep your app updated</strong> ';
  html += '<span data-t="apps.update.desc">New versions fix connection problems and keep up with new blocking. Turn on automatic updates in your app store, or check the download page now and then.</span></li>';
  html += '<li data-t="ping.link">Ask the server owner to run meridian test.</li>';
  html += '</ul>';
  html += '<div id="owner-contact" hidden></div>';
  html += '<div class="selfcheck">';
  html += '<p class="muted" data-t="selfcheck.desc">Runs three quick tests from this device and network: clock, data flow, and subscription. Turn your VPN off first so the test sees your real network.</p>';
  html += '<button class="btn btn-primary btn-block" data-action="selfcheck-run" data-t="selfcheck.run">Run check</button>';
  html += '<div class="selfcheck-results" id="selfcheck-results" aria-live="polite"></div>';
  html += '</div></div></details>';
  return html;
}

function toggleQr(button) {
  var row = button.closest('.conn');
  var qr = row && row.querySelector('.conn-qr');
  if (!qr) return;
  qr.hidden = !qr.hidden;
  button.setAttribute('aria-expanded', qr.hidden ? 'false' : 'true');
  button.classList.toggle('active', !qr.hidden);
}

/* -----------------------------------------------------------------------
 * i18n
 * ----------------------------------------------------------------------- */
var currentLang = null;

function switchLang(lang) {
  if (lang !== 'en' && !T[lang]) return;
  var wasFocused = document.activeElement && document.activeElement.getAttribute('data-lang');
  currentLang = lang;
  setDocumentLanguage();
  try { localStorage.setItem('meridian-lang', lang); } catch (e) {}
  /* Re-render the entire page — English text is baked into renderPage(),
     so we can't just swap data-t values; we need a full rebuild. */
  if (window._meridianConfig) {
    renderPage(window._meridianConfig);
    var choice = wasFocused && document.querySelector('[data-lang="' + lang + '"]');
    if (choice) choice.focus();
  } else {
    init();
  }
}

function text(key, fallback) {
  return (T[currentLang] && T[currentLang][key]) || T.en[key] || fallback || key;
}

function setDocumentLanguage() {
  document.documentElement.lang = currentLang || 'en';
  document.documentElement.dir = currentLang === 'fa' ? 'rtl' : 'ltr';
}

function detectLang() {
  /* The head script has already chosen saved > person/fleet > browser > English. */
  var lang = window.MeridianLanguage ? window.MeridianLanguage.current : document.documentElement.lang;
  return T[lang] ? lang : 'en';
}

function highlightActiveLang() {
  var lang = currentLang || 'en';
  document.querySelectorAll('.lang-btn').forEach(function(btn) {
    var active = btn.getAttribute('data-lang') === lang;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
}

function applyI18n(clientName, serverName) {
  setDocumentLanguage();
  fillPlaces(currentLang);
  var dict = T[currentLang] || {};
  document.querySelectorAll('[data-t]').forEach(function(el) {
    var k = el.dataset.t;
    var v = dict[k];
    if (!v) return;
    if (k === 'hero.for' && isPersonalName(clientName)) {
      el.textContent = v.replace('{name}', capitalize(clientName));
    } else if (k === 'import.add' && el.dataset.tName) {
      el.textContent = v.replace('{name}', el.dataset.tName);
    } else if (el.dataset.tCount) {
      el.textContent = v.replace('{n}', formatCount(Number(el.dataset.tCount)));
    } else {
      el.textContent = v;
    }
  });
  document.querySelectorAll('[data-t-aria]').forEach(function(el) {
    el.setAttribute('aria-label', text(el.dataset.tAria));
  });
  document.querySelectorAll('[data-t-alt]').forEach(function(el) {
    el.setAttribute('alt', text(el.dataset.tAlt));
  });
  highlightActiveLang();
  updatePageMeta(clientName, serverName);
}

function updatePageMeta(clientName, serverName) {
  /* Update <title> and <html lang> to match current language */
  var dict = currentLang && T[currentLang];
  if (serverName) {
    document.title = serverName;
  } else {
    var titleText = (dict && dict['page_title']) || 'Connection Setup';
    if (isPersonalName(clientName)) {
      titleText += ' — ' + capitalize(clientName);
    }
    document.title = titleText;
  }

  /* Map internal lang codes to BCP 47 */
  var langMap = { en: 'en', ru: 'ru', fa: 'fa', zh: 'zh' };
  document.documentElement.lang = langMap[currentLang] || 'en';
}

/* -----------------------------------------------------------------------
 * Utilities
 * ----------------------------------------------------------------------- */
function escapeHtml(s) {
  /* Safe in both text nodes and quoted attributes. A text-node serializer
     leaves quotes intact, which once allowed data-url to become attributes. */
  return s === undefined || s === null ? '' : String(s).replace(/&/g, '&amp;')
    .replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function capitalize(s) {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
}

/* -----------------------------------------------------------------------
 * Service worker
 * ----------------------------------------------------------------------- */
function registerSW() {
  if (!('serviceWorker' in navigator)) return;
  navigator.serviceWorker.register(WORKER_PATH, { scope: WORKER_SCOPE }).catch(function() {});
}

/* Loaded from here, not the shell, so pages rendered before it existed get it too */
function loadSelfCheck() {
  if (document.getElementById('selfcheck-js')) return;
  var s = document.createElement('script');
  s.id = 'selfcheck-js';
  s.src = ASSET_PATH + '/selfcheck.js';
  document.body.appendChild(s);
}

/* Injected here so existing per-client shells receive the account panel too. */
function loadAccountPanel() {
  if (document.getElementById('account-js')) return;
  var script = document.createElement('script');
  script.id = 'account-js';
  script.src = ASSET_PATH + '/account.js';
  document.body.appendChild(script);
}



/* -----------------------------------------------------------------------
 * Event delegation — replaces all inline onclick handlers
 * ----------------------------------------------------------------------- */
document.addEventListener('click', function(e) {
  var disabled = e.target.closest('[data-import][aria-disabled="true"]');
  if (disabled) { e.preventDefault(); return; }
  var target = e.target.closest('[data-action]');
  if (!target) return;
  var action = target.getAttribute('data-action');

  if (action === 'copy') {
    var url = target.getAttribute('data-url');
    if (url) copyToClipboard(url);
  } else if (action === 'show-connections') {
    toggleConnections(target);
  } else if (action === 'select-text') {
    target.select();
  } else if (action === 'dismiss-copy') {
    dismissCopyFallback();
  } else if (action === 'toggle-qr') {
    toggleQr(target);
  } else if (action === 'open-ios') {
    e.preventDefault();
    var iosIdx = target.getAttribute('data-ios-idx');
    if (iosIdx !== null) tryOpenIOS(parseInt(iosIdx, 10));
  } else if (action === 'lang') {
    var lang = target.getAttribute('data-lang');
    if (lang) switchLang(lang);
  } else if (action === 'install') {
    handleInstallClick();
  } else if (action === 'dismiss') {
    dismissInstallBanner();
  } else if (action === 'retry') {
    init();
  }
});

document.addEventListener('change', function(event) {
  var config = window._meridianConfig;
  if (!config) return;
  if (event.target.id === 'platform-choice' && Object.prototype.hasOwnProperty.call(PLATFORM_KEYS, event.target.value)) {
    selectedPlatform = event.target.value; selectedApp = '';
    updateSetup(config);
    var old = document.getElementById('connections-panel');
    if (old) {
      var holder = document.createElement('div');
      iosButtonIndex = 0;
      holder.innerHTML = renderConnections(config, selectedPlatform, old.open);
      old.parentNode.replaceChild(holder.firstElementChild, old);
      applyI18n(config.client_name, config.server_name);
      document.dispatchEvent(new Event('meridian-setup'));
    }
  } else if (event.target.id === 'app-choice') {
    selectedApp = event.target.value; updateSetup(config);
  }
});

/* -----------------------------------------------------------------------
 * Expose globals (minimal — selfcheck.js copies its report through this)
 * ----------------------------------------------------------------------- */
window.copyToClipboard = copyToClipboard;

/* -----------------------------------------------------------------------
 * Init
 * ----------------------------------------------------------------------- */
var initId = 0;
var CATALOG_TIMEOUT_MS = 5000;
function init() {
  var id = ++initId;
  registerSW();

  var app = document.getElementById('app');
  var slowTimer = setTimeout(function() {
    if (id !== initId) return;
    if (!app || app.querySelector('.load-slow')) return;
    var dict = currentLang && T[currentLang];
    var el = document.createElement('p');
    el.className = 'load-slow';
    el.textContent = (dict && dict['error.slow']) || 'Taking longer than expected…';
    app.appendChild(el);
  }, 10000);

  var catalog = null, catalogDone = false, configLoaded = false;
  var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  var catalogTimer = setTimeout(function() {
    catalogDone = true;
    if (controller) controller.abort();
  }, CATALOG_TIMEOUT_MS);
  function applyCatalog() {
    if (!configLoaded || !catalog || id !== initId) return;
    window._meridianConfig.apps = catalog.apps;
    updateSetup(window._meridianConfig);
  }
  fetch(ASSET_PATH + '/apps.json', { credentials: 'omit', redirect: 'error', signal: controller ? controller.signal : undefined })
    .then(function(r) { return r.ok ? r.json() : null; })
    .then(function(value) {
      if (catalogDone || id !== initId) return;
      catalogDone = true; clearTimeout(catalogTimer);
      if (validCatalog(value)) { catalog = value; applyCatalog(); }
    }, function() { catalogDone = true; clearTimeout(catalogTimer); });

  fetch(CONFIG_PATH, { cache: 'no-store', credentials: 'omit', redirect: 'error' })
    .then(function(r) {
      if (!r.ok) throw new Error('config.json fetch failed');
      return r.json();
    })
    .then(function(config) {
      clearTimeout(slowTimer);
      if (id !== initId) return;
      if (!validConfig(config)) throw new Error('config');
      window._meridianConfig = config;
      renderPage(config);
      configLoaded = true;
      applyCatalog();
    })
    .catch(function() {
      clearTimeout(slowTimer);
      if (id !== initId) return;
      if (app) {
        var dict = currentLang && T[currentLang];
        var errTitle = (dict && dict['error.title']) || 'Connection Setup';
        document.title = errTitle;
        var errMsg = (dict && dict['error.msg']) || 'Could not load configuration. Please reload the page.';
        var errRetry = (dict && dict['error.retry']) || 'Retry';
        app.innerHTML = '<div class="load-error"><h1>' + escapeHtml(errTitle) + '</h1>' +
          '<p>' + escapeHtml(errMsg) + '</p>' +
          '<button class="btn btn-primary" data-action="retry">' + escapeHtml(errRetry) + '</button></div>';
      }
    });
}

/* Choose the locale before a slow-load message or a fetch error can render. */
currentLang = detectLang() || 'en';
setDocumentLanguage();
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}

})();
