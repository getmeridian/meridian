(() => {
  const params = new URLSearchParams(location.search);
  const lang = params.get('lang') || 'en';
  const langTag = lang === 'zh' ? 'zh-CN' : lang;
  document.documentElement.lang = langTag;
  document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
  const dataEl = document.getElementById('i18n');
  if (!dataEl) return;
  const all = JSON.parse(dataEl.textContent || '{}');
  const dict = all[lang];
  if (!dict) return;
  document.querySelectorAll('[data-t]').forEach((el) => {
    const key = el.getAttribute('data-t');
    if (key && dict[key] !== undefined) el.textContent = dict[key];
  });
  document.querySelectorAll('[data-html]').forEach((el) => {
    const key = el.getAttribute('data-html');
    if (key && dict[key] !== undefined) el.innerHTML = dict[key];
  });
})();
