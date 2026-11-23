/* Seletor de tema do DetoNOTE (claro / escuro / sistema).
   A escolha fica salva em localStorage e a classe .dark e aplicada no <html>. */
(function () {
  var KEY = 'detonote.theme';
  var LABELS = { system: 'Sistema', light: 'Claro', dark: 'Escuro' };
  var mq = window.matchMedia('(prefers-color-scheme: dark)');

  function read() {
    try {
      return localStorage.getItem(KEY) || 'system';
    } catch (e) {
      return 'system';
    }
  }

  function isDark(mode) {
    return mode === 'dark' || (mode === 'system' && mq.matches);
  }

  function apply(mode) {
    document.documentElement.classList.toggle('dark', isDark(mode));
    document.documentElement.setAttribute('data-theme-mode', mode);
  }

  function sync() {
    var mode = read();
    document.querySelectorAll('[data-theme-option]').forEach(function (el) {
      el.setAttribute('data-active', String(el.getAttribute('data-theme-option') === mode));
    });
    document.querySelectorAll('[data-theme-label]').forEach(function (el) {
      el.textContent = LABELS[mode] || LABELS.system;
    });
  }

  function set(mode) {
    try {
      localStorage.setItem(KEY, mode);
    } catch (e) {
      /* armazenamento indisponivel: aplica so na sessao */
    }
    apply(mode);
    sync();
  }

  function closeMenus() {
    document.querySelectorAll('[data-theme-menu].is-open').forEach(function (menu) {
      menu.classList.remove('is-open');
    });
  }

  document.addEventListener('click', function (ev) {
    var target = ev.target;
    if (!target || !target.closest) return;

    var option = target.closest('[data-theme-option]');
    if (option) {
      set(option.getAttribute('data-theme-option'));
      closeMenus();
      return;
    }

    var toggle = target.closest('[data-theme-toggle]');
    if (toggle) {
      var menu = toggle.parentElement.querySelector('[data-theme-menu]');
      if (menu) menu.classList.toggle('is-open');
      ev.stopPropagation();
      return;
    }

    closeMenus();
  });

  mq.addEventListener('change', function () {
    if (read() === 'system') apply('system');
  });

  window.detonoteTheme = { get: read, set: set, apply: apply };

  apply(read());
  if (document.readyState !== 'loading') sync();
  else document.addEventListener('DOMContentLoaded', sync);
})();
