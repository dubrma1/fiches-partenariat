/**
 * Portail des Gems & Agents Copilot CSSMB — Interactions accessibles (ES6 + AbortController)
 * Compatible 100 % hors ligne (file://) et GitHub Pages.
 */
(() => {
  'use strict';

  const controller = new AbortController();
  const { signal } = controller;
  let toastTimer = null;

  /**
   * Affiche une confirmation brève lors de la copie d'un bloc d'instructions.
   * @param {string} message
   */
  function showToast(message) {
    const toast = document.getElementById('toast');
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add('is-visible');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 2400);
  }

  /**
   * Copie du texte avec repli compatible file:// si l'API Clipboard est restreinte.
   * @param {string} text
   */
  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        showToast('Instructions copiées dans le presse-papiers.');
        return;
      }
    } catch (_) {
      // Repli textarea ci-dessous
    }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand('copy');
      showToast('Instructions copiées dans le presse-papiers.');
    } catch (_) {
      showToast('Sélectionnez le texte manuellement pour le copier.');
    } finally {
      document.body.removeChild(ta);
    }
  }

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-action]');
    if (!trigger) return;

    const action = trigger.dataset.action;

    if (action === 'filter-gems') {
      const phase = trigger.dataset.phase || 'all';
      document.querySelectorAll('[data-action="filter-gems"]').forEach((btn) => {
        btn.classList.toggle('is-active', btn === trigger);
      });
      document.querySelectorAll('#gemsGrid .gem-card').forEach((card) => {
        const visible = phase === 'all' || card.dataset.phase === phase;
        card.classList.toggle('is-hidden', !visible);
      });
      return;
    }

    if (action === 'switch-impl') {
      const targetId = trigger.dataset.target;
      document.querySelectorAll('[data-action="switch-impl"]').forEach((tab) => {
        const active = tab === trigger;
        tab.classList.toggle('is-active', active);
        tab.setAttribute('aria-selected', active ? 'true' : 'false');
      });
      document.querySelectorAll('.impl-panel').forEach((panel) => {
        panel.classList.toggle('is-active', panel.id === targetId);
      });
      return;
    }

    if (action === 'copy-block') {
      const targetId = trigger.dataset.copyTarget;
      const el = targetId ? document.getElementById(targetId) : null;
      if (el) {
        copyText(el.textContent.trim());
      }
    }
  }, { signal });

  window.addEventListener('pagehide', () => controller.abort(), { once: true });
})();
