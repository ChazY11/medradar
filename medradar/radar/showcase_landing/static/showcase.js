/* SHOWCASE-001: progressive enhancement only. Content remains readable without JS. */
(function () {
  'use strict';
  document.documentElement.classList.add('sc-js');

  function activate(group, button, focus) {
    var tabs = Array.prototype.slice.call(group.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (tab) {
      var selected = tab === button;
      tab.setAttribute('aria-selected', selected ? 'true' : 'false');
      tab.tabIndex = selected ? 0 : -1;
      var panel = document.getElementById(tab.getAttribute('aria-controls'));
      if (panel) panel.hidden = !selected;
    });
    if (focus) button.focus();
  }

  document.querySelectorAll('[data-tabs]').forEach(function (group) {
    var tabs = Array.prototype.slice.call(group.querySelectorAll('[role="tab"]'));
    if (!tabs.length) return;
    tabs.forEach(function (tab, index) {
      tab.addEventListener('click', function () { activate(group, tab, false); });
      tab.addEventListener('keydown', function (event) {
        var next = null;
        if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (index + 1) % tabs.length;
        if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (index - 1 + tabs.length) % tabs.length;
        if (event.key === 'Home') next = 0;
        if (event.key === 'End') next = tabs.length - 1;
        if (next !== null) {
          event.preventDefault();
          activate(group, tabs[next], true);
        }
      });
    });
    activate(group, tabs[0], false);
  });

  var nav = document.querySelector('[data-mobile-nav]');
  if (nav) {
    var summary = nav.querySelector('summary');
    nav.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && nav.open) {
        event.preventDefault();
        nav.open = false;
        if (summary) summary.focus();
      }
    });
    nav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () { nav.open = false; });
    });
    document.addEventListener('click', function (event) {
      if (nav.open && !nav.contains(event.target)) nav.open = false;
    });
  }
}());
