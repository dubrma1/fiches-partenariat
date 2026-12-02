/**
 * Observatoire Changement Conceptuel — Partenariat UQAM × BSCS/QC × PDA PFEQ
 * Architecture Data-First ES6+, 100 % hors ligne (file://), Charte Québec, AbortController.
 */
(() => {
  'use strict';

  const DATA = window.PARTENARIAT_DATA;
  if (!DATA) return;

  const PAGE_SIZE = 20;
  const controller = new AbortController();
  const { signal } = controller;

  const STRAT_LABELS = {
    poe: 'POE / Obstacles intégrés',
    dialogique: 'Approche dialogique',
    refutation: 'Texte de réfutation',
    demonstration: 'Démonstration (conflit)',
    metacognitive: 'Approche métacognitive'
  };

  const PERSIST_LABELS = {
    REDUCTION_OBSERVEE: { text: 'Réduction observée', cls: 'badge--persist-red' },
    FORTE_RESISTANCE: { text: 'Forte résistance', cls: 'badge--persist-res' },
    DIAGNOSTIC_SANS_POST: { text: 'Diagnostic seul', cls: 'badge--univ-nos' },
    MIXTE_OU_PARTIELLE: { text: 'Évolution partielle', cls: 'badge--fiab-mid' }
  };

  // Indexation rapide O(1) en mémoire
  const ficheById = new Map();
  const mcByCode = new Map();
  const pdaById = new Map();

  function norm(str) {
    return (str || '').toString().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  }

  function esc(str) {
    return (str || '').toString()
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function highlight(text, tokens) {
    const raw = (text || '').toString();
    if (!tokens || !tokens.length) return esc(raw);
    const nText = norm(raw);
    const map = [];
    for (let i = 0; i < raw.length; i++) {
      const ch = raw[i].normalize('NFD').replace(/[\u0300-\u036f]/g, '');
      for (let k = 0; k < ch.length; k++) map.push(i);
    }
    const ranges = [];
    for (const tk of tokens) {
      if (tk.length < 2) continue;
      let pos = nText.indexOf(tk);
      while (pos !== -1) {
        const s = map[pos];
        const e = (map[pos + tk.length - 1] ?? raw.length - 1) + 1;
        ranges.push([s, e]);
        pos = nText.indexOf(tk, pos + tk.length);
      }
    }
    if (!ranges.length) return esc(raw);
    ranges.sort((a, b) => a[0] - b[0]);
    const merged = [ranges[0]];
    for (let i = 1; i < ranges.length; i++) {
      const last = merged[merged.length - 1];
      if (ranges[i][0] <= last[1]) last[1] = Math.max(last[1], ranges[i][1]);
      else merged.push(ranges[i]);
    }
    let out = '';
    let cur = 0;
    for (const [s, e] of merged) {
      out += esc(raw.slice(cur, s)) + '<mark>' + esc(raw.slice(s, e)) + '</mark>';
      cur = e;
    }
    out += esc(raw.slice(cur));
    return out;
  }

  for (const p of DATA.pda) {
    p._search = norm([
      p.id, p.univ, p.sec, p.cat, p.concept, p.text, p.verb, p.bloom,
      p.tags.join(' '), p.mcs.join(' '), p.fiches.join(' '),
      p.prog.map((x) => `${x.p} ${x.num}`).join(' ')
    ].join(' '));
    pdaById.set(p.id, p);
  }

  for (const m of DATA.conceptions) {
    m._search = norm([
      m.code, m.name, m.cogType, m.domain, m.topic, m.mech, m.idea, m.lever,
      m.text, m.ref, m.legacy.join(' '), m.related.join(' '),
      m.fiches.join(' '), m.pdas.join(' '), m.progs.join(' ')
    ].join(' '));
    mcByCode.set(m.code, m);
  }

  for (const f of DATA.fiches) {
    const mcTexts = f.mcs.map((c) => {
      const mc = mcByCode.get(c);
      return mc ? `${mc.code} ${mc.text}` : c;
    }).join(' ');
    const pdaTexts = f.pdas.map((pid) => {
      const p = pdaById.get(pid);
      return p ? `${p.id} ${p.concept}` : pid;
    }).join(' ');
    f._searchShort = norm([
      f.id, f.titre, f.auteurs, f.milieu, f.progs.join(' '), f.univs.join(' '),
      f.motsCles, f.resume, f.resultat, f.legacyMcs.join(' '), mcTexts, pdaTexts
    ].join(' '));
    f._searchFull = f._searchShort + ' ' + norm(f.transcrit + ' ' + JSON.stringify(f.sections || {}));
    ficheById.set(f.id, f);
  }

  const state = {
    tab: 'fiches',
    // Onglet Fiches
    fq: '',
    fFull: false,
    fProg: '',
    fProgCompat: false,
    fUniv: '',
    fDevis: '',
    fFiab: '',
    fStrat: '',
    fStratMode: 'mise',
    fPersist: '',
    fAnnee: '',
    fMilieu: '',
    fSort: 'annee-desc',
    fCrossMc: '',
    fCrossPda: '',
    fPage: 1,
    fFiltered: [],

    // Onglet Conceptions
    mcq: '',
    mcSrc: '',
    mcStatutPfeq: '',
    mcDom: '',
    mcTopic: '',
    mcProg: '',
    mcDiff: '',
    mcPrev: 0,
    mcSort: 'uqam-desc',
    mcPage: 1,
    mcFiltered: [],

    // Onglet PDA
    pdaq: '',
    pdaProg: '',
    pdaStatut: '',
    pdaUniv: '',
    pdaType: '',
    pdaBloom: '',
    pdaMode: 'all',
    pdaPage: 1,
    pdaFiltered: [],

    // Modale Fiche
    activeFicheId: null,
    modalTab: 'synthese'
  };

  function univBadgeCls(u) {
    const n = norm(u);
    if (n.includes('materiel')) return 'badge--univ-mat';
    if (n.includes('vivant')) return 'badge--univ-viv';
    if (n.includes('terre')) return 'badge--univ-ter';
    if (n.includes('technolog')) return 'badge--univ-tec';
    return 'badge--univ-nos';
  }

  function fiabBadgeCls(fiab) {
    if (fiab.startsWith('Rapport')) return 'badge--fiab-ok';
    if (fiab.startsWith('Vidéo')) return 'badge--fiab-mid';
    return 'badge--fiab-warn';
  }

  function showToast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(showToast._tid);
    showToast._tid = setTimeout(() => { t.hidden = true; }, 2800);
  }

  function downloadCsv(filename, headers, rows) {
    const bom = '\uFEFF';
    const escCell = (v) => {
      const s = (v ?? '').toString().replace(/\r?\n/g, ' ').trim();
      return /[;";]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [headers.join(';')];
    for (const r of rows) {
      lines.push(r.map(escCell).join(';'));
    }
    const blob = new Blob([bom + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast(`Export CSV généré (${rows.length} lignes)`);
  }

  function renderPagination(container, page, totalItems, actionName) {
    const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
    if (totalPages <= 1) {
      container.innerHTML = '';
      return;
    }
    const parts = [];
    parts.push(`<button type="button" class="page-btn" data-action="${actionName}" data-page="${page - 1}" ${page <= 1 ? 'disabled' : ''}>&laquo; Préc.</button>`);
    for (let p = 1; p <= totalPages; p++) {
      if (p === 1 || p === totalPages || Math.abs(p - page) <= 2) {
        parts.push(`<button type="button" class="page-btn ${p === page ? 'is-active' : ''}" data-action="${actionName}" data-page="${p}">${p}</button>`);
      } else if (parts[parts.length - 1] !== '<span class="leg-sep">…</span>') {
        parts.push('<span class="leg-sep">…</span>');
      }
    }
    parts.push(`<button type="button" class="page-btn" data-action="${actionName}" data-page="${page + 1}" ${page >= totalPages ? 'disabled' : ''}>Suiv. &raquo;</button>`);
    container.innerHTML = parts.join('');
  }

  // ==================== INITIALISATION DES SÉLECTEURS ====================
  function initControls() {
    const progChips = document.getElementById('fProgChips');
    progChips.innerHTML = DATA.meta.programsOrder.map((p) =>
      `<button type="button" class="prog-chip" data-action="toggle-f-prog" data-prog="${esc(p)}">${esc(p)}</button>`
    ).join('');

    const milieux = Array.from(new Set(DATA.fiches.map((f) => f.milieu).filter(Boolean))).sort((a, b) => a.localeCompare(b, 'fr'));
    const fMilieu = document.getElementById('fMilieuSelect');
    for (const m of milieux) {
      const opt = document.createElement('option');
      opt.value = m;
      opt.textContent = m;
      fMilieu.appendChild(opt);
    }

    const mcProg = document.getElementById('mcProgSelect');
    const pdaProg = document.getElementById('pdaProgSelect');
    for (const p of DATA.meta.programsOrder) {
      mcProg.insertAdjacentHTML('beforeend', `<option value="${esc(p)}">${esc(p)}</option>`);
      pdaProg.insertAdjacentHTML('beforeend', `<option value="${esc(p)}">${esc(p)}</option>`);
    }

    updateMcTopicOptions();
  }

  function updateMcTopicOptions() {
    const sel = document.getElementById('mcTopicSelect');
    const cur = sel.value;
    const topics = Array.from(new Set(
      DATA.conceptions
        .filter((m) => !state.mcDom || m.domain === state.mcDom)
        .map((m) => m.topic)
    )).sort((a, b) => a.localeCompare(b, 'fr'));
    sel.innerHTML = '<option value="">Tous les thèmes</option>' +
      topics.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join('');
    if (topics.includes(cur)) sel.value = cur;
    else state.mcTopic = '';
  }

  // ==================== ONGLET 1 : RENDU FICHES UQAM ====================
  function filterAndRenderFiches() {
    const qTokens = norm(state.fq).split(/\s+/).filter(Boolean);
    const res = DATA.fiches.filter((f) => {
      if (state.fCrossMc && !f.mcs.includes(state.fCrossMc)) return false;
      if (state.fCrossPda && !f.pdas.includes(state.fCrossPda)) return false;
      if (state.fProg) {
        const pool = state.fProgCompat ? f.progsPda : f.progs;
        if (!pool.includes(state.fProg)) return false;
      }
      if (state.fUniv && !f.univs.includes(state.fUniv)) return false;
      if (state.fDevis && f.devis !== state.fDevis) return false;
      if (state.fFiab && f.fiabilite !== state.fFiab) return false;
      if (state.fStrat) {
        const pool = state.fStratMode === 'all' ? f.smise.concat(f.ssug) : f.smise;
        if (!pool.includes(state.fStrat)) return false;
      }
      if (state.fPersist && f.persistance !== state.fPersist) return false;
      if (state.fAnnee && f.annee !== state.fAnnee) return false;
      if (state.fMilieu && f.milieu !== state.fMilieu) return false;
      if (qTokens.length) {
        const hay = state.fFull ? f._searchFull : f._searchShort;
        for (const tk of qTokens) {
          if (!hay.includes(tk)) return false;
        }
      }
      return true;
    });

    res.sort((a, b) => {
      if (state.fSort === 'n-desc') return (b.n || -1) - (a.n || -1);
      if (state.fSort === 'id-asc') return a.id.localeCompare(b.id, 'fr');
      if (state.fSort === 'titre-asc') return a.titre.localeCompare(b.titre, 'fr');
      return b.annee.localeCompare(a.annee, 'fr') || b.id.localeCompare(a.id, 'fr');
    });

    state.fFiltered = res;
    const hasFilter = Boolean(
      state.fq || state.fProg || state.fUniv || state.fDevis || state.fFiab ||
      state.fStrat || state.fPersist || state.fAnnee || state.fMilieu || state.fCrossMc || state.fCrossPda
    );
    document.getElementById('resetFichesBtn').hidden = !hasFilter;
    document.getElementById('clearFSearch').hidden = !state.fq;

    const banner = document.getElementById('activeCrossFilterBar');
    if (state.fCrossMc || state.fCrossPda) {
      banner.hidden = false;
      if (state.fCrossMc) {
        const mc = mcByCode.get(state.fCrossMc);
        document.getElementById('activeCrossFilterText').textContent =
          `Études ciblant la conception ${state.fCrossMc} : « ${mc ? mc.text : ''} »`;
      } else {
        const p = pdaById.get(state.fCrossPda);
        document.getElementById('activeCrossFilterText').textContent =
          `Études rattachées à la manifestation ${state.fCrossPda} (${p ? p.concept : ''})`;
      }
    } else {
      banner.hidden = true;
    }

    // KPIs
    const withReport = res.filter((x) => x.fiabilite.startsWith('Rapport')).length;
    const totalN = res.reduce((acc, x) => acc + (x.n || 0), 0);
    const interGrp = res.filter((x) => x.devis.startsWith('Quasi-expérimental')).length;
    document.getElementById('fichesKpis').innerHTML = `
      <div class="kpi-item"><span class="kpi-val">${res.length} / ${DATA.fiches.length}</span><span class="kpi-lbl">Études affichées</span></div>
      <div class="kpi-item"><span class="kpi-val">${totalN}</span><span class="kpi-lbl">Élèves cumulés (effectifs connus)</span></div>
      <div class="kpi-item"><span class="kpi-val">${interGrp}</span><span class="kpi-lbl">Devis comparatifs inter-groupes</span></div>
      <div class="kpi-item"><span class="kpi-val">${withReport}</span><span class="kpi-lbl">Avec rapport écrit vérifié</span></div>
    `;

    const listEl = document.getElementById('fichesList');
    if (!res.length) {
      listEl.innerHTML = '<div class="empty-state">Aucune étude ne correspond aux filtres sélectionnés.</div>';
      document.getElementById('fichesPagination').innerHTML = '';
      return;
    }

    const start = (state.fPage - 1) * PAGE_SIZE;
    const slice = res.slice(start, start + PAGE_SIZE);

    listEl.innerHTML = slice.map((f) => {
      const pInfo = PERSIST_LABELS[f.persistance] || { text: f.persistance, cls: 'badge--univ-nos' };
      const strats = f.smise.map((s) => STRAT_LABELS[s] || s).join(' · ') || 'Aucune des 5 stratégies déclarée';
      const mcChips = f.mcs.map((code) => {
        const m = mcByCode.get(code);
        const cls = code.startsWith('QC') ? 'code-pill--qc' : 'code-pill--bscs';
        return `<button type="button" class="link-chip" data-action="jump-to-mc" data-code="${esc(code)}" title="${esc(m ? m.text : code)}">
          <span class="code-pill ${cls}">${esc(code)}</span>
          <span>${esc(m ? m.text.slice(0, 58) + (m.text.length > 58 ? '…' : '') : code)}</span>
        </button>`;
      }).join('');

      const pdaChips = f.pdas.map((pid) => {
        const p = pdaById.get(pid);
        return `<button type="button" class="link-chip" data-action="jump-to-pda" data-pda="${esc(pid)}" title="${esc(p ? p.text : pid)}">
          <span class="code-pill">${esc(pid)}</span>
          <span>${esc(p ? p.concept : pid)}</span>
        </button>`;
      }).join('');

      return `
        <article class="obs-card">
          <div class="card-top">
            <div class="badge-row">
              <span class="code-pill">${esc(f.id)}</span>
              <span class="badge badge--univ-nos">${esc(f.annee)}</span>
              ${f.progs.map((p) => `<span class="badge badge--prog">${esc(p)}</span>`).join('')}
              ${f.univs.map((u) => `<span class="badge ${univBadgeCls(u)}">${esc(u)}</span>`).join('')}
              <span class="badge badge--univ-nos">${esc(f.devis)}</span>
            </div>
            <div class="badge-row">
              <span class="badge ${pInfo.cls}">${esc(pInfo.text)}</span>
              <span class="badge ${fiabBadgeCls(f.fiabilite)}" title="${esc(f.srcBrutes)}">${esc(f.fiabilite)}</span>
            </div>
          </div>

          <h3 class="card-title">${highlight(f.titre, qTokens)}</h3>
          <p class="card-meta">${highlight(f.auteurs, qTokens)} · ${esc(f.milieu)} · <strong>Effectif :</strong> <span class="qc-value">${f.n !== null ? f.n + ' élèves' : esc(f.effBrut || 'non rapporté')}</span></p>
          <p class="card-resume">${highlight(f.resume, qTokens)}</p>

          <div class="linked-strip">
            <span class="strip-label">Conceptions (${f.mcs.length}) :</span>
            ${mcChips}
          </div>

          <div class="linked-strip">
            <span class="strip-label">Ancrage PDA :</span>
            ${pdaChips}
            <span class="leg-sep">|</span>
            <span class="strip-label">Stratégies :</span>
            <span>${esc(strats)}</span>
          </div>

          <div class="card-actions">
            <div class="badge-row">
              ${f.urlProjet ? `<a class="btn-text-sm" href="${esc(f.urlProjet)}" target="_blank" rel="noopener noreferrer">Page UQAM ↗</a>` : ''}
              ${f.urlVideo ? `<a class="btn-text-sm" href="${esc(f.urlVideo)}" target="_blank" rel="noopener noreferrer">Vidéo Panopto ↗</a>` : ''}
              ${f.urlRapport ? `<a class="btn-text-sm" href="${esc(f.urlRapport)}" target="_blank" rel="noopener noreferrer">Rapport écrit ↗</a>` : ''}
            </div>
            <button type="button" class="btn-primary-sm" data-action="open-fiche" data-id="${esc(f.id)}">Ouvrir dossier &amp; transcrit</button>
          </div>
        </article>
      `;
    }).join('');

    renderPagination(document.getElementById('fichesPagination'), state.fPage, res.length, 'page-fiches');
  }

  // ==================== ONGLET 2 : RENDU CONCEPTIONS & P-PRIMS UNIFIÉS ====================
  function filterAndRenderMc() {
    const qTokens = norm(state.mcq).split(/\s+/).filter(Boolean);
    const res = DATA.conceptions.filter((m) => {
      if (state.mcSrc === 'PPRIMS_ALL' && !['DF1_PPRIMS', 'DF2_GENIE_CHIMIE_BIO'].includes(m.src)) return false;
      if (['QC_EXT', 'BSCS_AAAS', 'DF1_PPRIMS', 'DF2_GENIE_CHIMIE_BIO'].includes(state.mcSrc) && m.src !== state.mcSrc) return false;
      if (state.mcSrc === 'UQAM_LINKED' && m.fiches.length === 0) return false;
      if (state.mcStatutPfeq && m.statutPfeq !== state.mcStatutPfeq) return false;
      if (state.mcDom && m.domain !== state.mcDom) return false;
      if (state.mcTopic && m.topic !== state.mcTopic) return false;
      if (state.mcProg && !m.progs.includes(state.mcProg)) return false;
      if (state.mcDiff && m.diffQc !== state.mcDiff) return false;
      if (state.mcPrev > 0 && m.maxPrev < state.mcPrev) return false;
      if (qTokens.length) {
        for (const tk of qTokens) {
          if (!m._search.includes(tk)) return false;
        }
      }
      return true;
    });

    res.sort((a, b) => {
      if (state.mcSort === 'prev-desc') return b.maxPrev - a.maxPrev || b.fiches.length - a.fiches.length;
      if (state.mcSort === 'code-asc') return a.code.localeCompare(b.code, 'fr');
      const rankSrc = (s) => (s === 'DF1_PPRIMS' || s === 'DF2_GENIE_CHIMIE_BIO' ? 2 : s === 'QC_EXT' ? 1 : 0);
      return b.fiches.length - a.fiches.length || rankSrc(b.src) - rankSrc(a.src) || b.maxPrev - a.maxPrev;
    });

    state.mcFiltered = res;
    const hasFilter = Boolean(state.mcq || state.mcSrc || state.mcStatutPfeq || state.mcDom || state.mcTopic || state.mcProg || state.mcDiff || state.mcPrev > 0);
    document.getElementById('resetMcBtn').hidden = !hasFilter;
    document.getElementById('clearMcSearch').hidden = !state.mcq;

    const pprimsCount = res.filter((x) => x.src === 'DF1_PPRIMS' || x.src === 'DF2_GENIE_CHIMIE_BIO').length;
    const qcCount = res.filter((x) => x.src === 'QC_EXT').length;
    const horsPfeq = res.filter((x) => x.statutPfeq === 'HORS_PFEQ_SEC' || x.statutPfeq === 'TRANSVERSAL_NON_PRESCRIT').length;
    document.getElementById('mcKpis').innerHTML = `
      <div class="kpi-item"><span class="kpi-val">${res.length} / ${DATA.conceptions.length}</span><span class="kpi-lbl">Entrées affichées</span></div>
      <div class="kpi-item"><span class="kpi-val">${pprimsCount}</span><span class="kpi-lbl">P-prims &amp; Inventaires CI (df1+df2)</span></div>
      <div class="kpi-item"><span class="kpi-val">${qcCount}</span><span class="kpi-lbl">Extension Québec (Techno/PFEQ)</span></div>
      <div class="kpi-item"><span class="kpi-val">${horsPfeq}</span><span class="kpi-lbl">Hors PFEQ sec. / Transversales (PDA vide)</span></div>
    `;

    const listEl = document.getElementById('mcList');
    if (!res.length) {
      listEl.innerHTML = '<div class="empty-state">Aucune entrée ne correspond aux filtres actifs.</div>';
      document.getElementById('mcPagination').innerHTML = '';
      return;
    }

    const start = (state.mcPage - 1) * PAGE_SIZE;
    const slice = res.slice(start, start + PAGE_SIZE);

    listEl.innerHTML = slice.map((m) => {
      const codeCls = (m.src === 'QC_EXT' || m.src.startsWith('DF')) ? 'code-pill--qc' : 'code-pill--bscs';
      const stBadge = m.statutPfeq === 'COUVERT'
        ? '<span class="badge badge--fiab-ok">PFEQ : COUVERT</span>'
        : m.statutPfeq === 'PARTIEL'
          ? '<span class="badge badge--fiab-mid">PFEQ : PARTIEL</span>'
          : `<span class="badge badge--fiab-warn" title="Champs PDA laissés volontairement vides (zéro hallucination)">${esc(m.statutPfeq)}</span>`;

      const fChips = m.fiches.map((fid) =>
        `<button type="button" class="link-chip" data-action="open-fiche" data-id="${esc(fid)}"><span class="code-pill">${esc(fid)}</span></button>`
      ).join('');
      const pChips = m.pdas.slice(0, 4).map((pid) => {
        const p = pdaById.get(pid);
        return `<button type="button" class="link-chip" data-action="jump-to-pda" data-pda="${esc(pid)}"><span class="code-pill">${esc(pid)}</span><span>${esc(p ? p.concept : pid)}</span></button>`;
      }).join('');
      const relChips = (m.related || []).map((rc) =>
        `<button type="button" class="link-chip" data-action="jump-to-mc" data-code="${esc(rc)}"><span class="code-pill">${esc(rc)}</span></button>`
      ).join('');

      const rightLabel = m.idea ? 'Modèle scientifique visé (PFEQ)' : 'Levier didactique / Raffinement productif (Recherche)';
      const rightContent = m.idea || m.lever || '*(Non renseigné dans la source — aucun comblement artificiel)*';
      const firstUrl = (m.url || '').split('|')[0].trim();

      return `
        <article class="obs-card">
          <div class="card-top">
            <div class="badge-row">
              <span class="code-pill ${codeCls}">${esc(m.code)}</span>
              <span class="badge ${univBadgeCls(m.domain)}">${esc(m.domain)}</span>
              <span class="badge badge--univ-nos">${esc(m.cogType || m.src)}</span>
              <span class="badge badge--univ-nos">${esc(m.topic)}</span>
              ${stBadge}
              ${m.diffQc ? `<span class="badge ${m.diffQc === 'Très difficile' ? 'badge--diff-high' : 'badge--diff-med'}">Épreuves QC : ${esc(m.diffQc)}</span>` : ''}
            </div>
            <div class="badge-row">
              ${m.gb ? `<span class="badge badge--prog qc-value">${esc(m.gb)}</span>` : ''}
              ${m.legacy.length ? `<span class="badge badge--univ-nos">Fusion : ${esc(m.legacy.join(', '))}</span>` : ''}
            </div>
          </div>

          ${m.name ? `<h3 class="card-title">${highlight(m.name, qTokens)}</h3>` : ''}
          ${m.mech ? `<p class="card-meta"><strong>Mécanisme cognitif :</strong> ${highlight(m.mech, qTokens)}</p>` : ''}

          <div class="dual-box">
            <div class="box-misconception">
              <span class="box-lbl">Manifestation élève / Conception associée</span>
              <div>${highlight(m.text, qTokens)}</div>
            </div>
            <div class="box-scientific">
              <span class="box-lbl">${esc(rightLabel)}</span>
              <div>${highlight(rightContent, qTokens)}</div>
            </div>
          </div>

          <div class="linked-strip">
            <span class="strip-label">Programmes PFEQ :</span>
            ${m.progs.length ? m.progs.map((p) => `<span class="badge badge--prog">${esc(p)}</span>`).join('') : '<span class="card-meta">Aucun (hors PFEQ sec. ou transversal — laissé vide)</span>'}
            ${pChips ? `<span class="leg-sep">|</span><span class="strip-label">PDA :</span>${pChips}` : ''}
            ${relChips ? `<span class="leg-sep">|</span><span class="strip-label">Codes apparentés :</span>${relChips}` : ''}
            ${fChips ? `<span class="leg-sep">|</span><span class="strip-label">Études UQAM (${m.fiches.length}) :</span>${fChips}` : ''}
          </div>

          <div class="card-actions">
            <div class="card-meta">
              <strong>Réf. :</strong> ${esc(m.ref || '—')}
              ${firstUrl.startsWith('http') ? ` · <a class="btn-text-sm" href="${esc(firstUrl)}" target="_blank" rel="noopener noreferrer">Source ↗</a>` : ''}
            </div>
            <button type="button" class="btn-outline" data-action="copy-krec" data-code="${esc(m.code)}">Copier fiche didactique</button>
          </div>
        </article>
      `;
    }).join('');

    renderPagination(document.getElementById('mcPagination'), state.mcPage, res.length, 'page-mc');
  }

  // ==================== ONGLET 3 : RENDU ANCRAGE PDA (810) ====================
  function filterAndRenderPda() {
    const qTokens = norm(state.pdaq).split(/\s+/).filter(Boolean);
    const res = DATA.pda.filter((p) => {
      if (state.pdaProg) {
        const entry = p.prog.find((x) => x.p === state.pdaProg);
        if (!entry) return false;
        if (state.pdaStatut && entry.s !== state.pdaStatut) return false;
      } else if (state.pdaStatut) {
        if (!p.prog.some((x) => x.s === state.pdaStatut)) return false;
      }
      if (state.pdaUniv && p.univ !== state.pdaUniv) return false;
      if (state.pdaType && p.type !== state.pdaType) return false;
      if (state.pdaBloom && p.bloom !== state.pdaBloom) return false;
      if (state.pdaMode === 'mc' && p.mcs.length === 0) return false;
      if (state.pdaMode === 'qc-only' && !p.mcs.some((c) => c.startsWith('QC'))) return false;
      if (state.pdaMode === 'uqam' && p.fiches.length === 0) return false;
      if (state.pdaMode === 'hard' && p.diffQc !== 'Très difficile') return false;
      if (qTokens.length) {
        for (const tk of qTokens) {
          if (!p._search.includes(tk)) return false;
        }
      }
      return true;
    });

    res.sort((a, b) => b.fiches.length - a.fiches.length || b.mcs.length - a.mcs.length || a.id.localeCompare(b.id));
    state.pdaFiltered = res;

    const hasFilter = Boolean(
      state.pdaq || state.pdaProg || state.pdaStatut || state.pdaUniv ||
      state.pdaType || state.pdaBloom || state.pdaMode !== 'all'
    );
    document.getElementById('resetPdaBtn').hidden = !hasFilter;
    document.getElementById('clearPdaSearch').hidden = !state.pdaq;

    const withMc = res.filter((x) => x.mcs.length > 0).length;
    const withQc = res.filter((x) => x.mcs.some((c) => c.startsWith('QC'))).length;
    const withUqam = res.filter((x) => x.fiches.length > 0).length;
    document.getElementById('pdaKpis').innerHTML = `
      <div class="kpi-item"><span class="kpi-val">${res.length} / ${DATA.pda.length}</span><span class="kpi-lbl">Manifestations PDA</span></div>
      <div class="kpi-item"><span class="kpi-val">${withMc}</span><span class="kpi-lbl">Couvertes par BSCS + QC</span></div>
      <div class="kpi-item"><span class="kpi-val">${withQc}</span><span class="kpi-lbl">Enrichies par Extension QC</span></div>
      <div class="kpi-item"><span class="kpi-val">${withUqam}</span><span class="kpi-lbl">Reliées aux études UQAM</span></div>
    `;

    const listEl = document.getElementById('pdaList');
    if (!res.length) {
      listEl.innerHTML = '<div class="empty-state">Aucune manifestation PDA ne correspond aux filtres actifs.</div>';
      document.getElementById('pdaPagination').innerHTML = '';
      return;
    }

    const start = (state.pdaPage - 1) * PAGE_SIZE;
    const slice = res.slice(start, start + PAGE_SIZE);

    listEl.innerHTML = slice.map((p) => {
      const progRibbon = p.prog.map((pr) => {
        const sym = pr.s.startsWith('Planifié') ? '→' : pr.s.startsWith('Maîtrisé') ? '★' : '■';
        const cls = pr.s.startsWith('Planifié') ? 'pda-s-plan' : pr.s.startsWith('Maîtrisé') ? 'pda-s-mait' : 'pda-s-reut';
        return `<span class="pda-prog-badge ${cls}" title="${esc(pr.num)} — ${esc(pr.s)} (${esc(pr.src)})">${esc(pr.p)} ${sym}</span>`;
      }).join('');

      const mcChips = p.mcs.slice(0, 6).map((code) => {
        const cls = code.startsWith('QC') ? 'code-pill--qc' : 'code-pill--bscs';
        const m = mcByCode.get(code);
        return `<button type="button" class="link-chip" data-action="jump-to-mc" data-code="${esc(code)}" title="${esc(m ? m.text : code)}"><span class="code-pill ${cls}">${esc(code)}</span></button>`;
      }).join('');

      const fChips = p.fiches.map((fid) =>
        `<button type="button" class="link-chip" data-action="open-fiche" data-id="${esc(fid)}"><span class="code-pill">${esc(fid)}</span></button>`
      ).join('');

      return `
        <article class="obs-card">
          <div class="card-top">
            <div class="badge-row">
              <span class="code-pill">${esc(p.id)}</span>
              <span class="badge ${univBadgeCls(p.univ)}">${esc(p.univ)}</span>
              <span class="badge badge--univ-nos">${esc(p.sec)} &rsaquo; ${esc(p.concept)}</span>
              <span class="badge badge--univ-nos">${esc(p.type)} · Bloom : ${esc(p.bloom)}</span>
            </div>
            <div class="badge-row">
              ${p.diffQc ? `<span class="badge ${p.diffQc === 'Très difficile' ? 'badge--diff-high' : 'badge--diff-med'}">Épreuves QC : ${esc(p.diffQc)}</span>` : ''}
            </div>
          </div>

          <p class="card-resume"><strong>${highlight(p.text, qTokens)}</strong></p>

          <div class="badge-row">${progRibbon}</div>

          ${(p.mcs.length || p.fiches.length) ? `
            <div class="linked-strip">
              ${p.mcs.length ? `<span class="strip-label">Conceptions (${p.mcs.length}) :</span>${mcChips}` : ''}
              ${p.fiches.length ? `<span class="leg-sep">|</span><span class="strip-label">Études UQAM (${p.fiches.length}) :</span>${fChips}` : ''}
            </div>
          ` : ''}
        </article>
      `;
    }).join('');

    renderPagination(document.getElementById('pdaPagination'), state.pdaPage, res.length, 'page-pda');
  }

  // ==================== ONGLET 4 : MATRICE & AUDIT ====================
  function renderStatsDashboard() {
    const el = document.getElementById('statsDashboard');
    if (el.dataset.rendered === '1') return;
    el.dataset.rendered = '1';

    // 1. Matrice Stratégie × Persistance
    const stratRows = Object.entries(STRAT_LABELS).map(([key, label]) => {
      const sub = DATA.fiches.filter((f) => f.smise.includes(key));
      const red = sub.filter((f) => f.persistance === 'REDUCTION_OBSERVEE').length;
      const res = sub.filter((f) => f.persistance === 'FORTE_RESISTANCE').length;
      const mix = sub.length - red - res;
      return `<tr>
        <td><strong>${esc(label)}</strong></td>
        <td>${sub.length}</td>
        <td><span class="badge badge--persist-red">${red}</span></td>
        <td><span class="badge badge--persist-res">${res}</span></td>
        <td>${mix}</td>
      </tr>`;
    }).join('');

    // 2. Couverture PDA par univers avant/après
    const univs = ['Univers matériel', 'Univers technologique', 'Univers vivant', 'Terre et espace'];
    const covRows = univs.map((u) => {
      const sub = DATA.pda.filter((p) => p.univ === u);
      const bscsOnly = sub.filter((p) => p.mcs.some((c) => !c.startsWith('QC'))).length;
      const withQc = sub.filter((p) => p.mcs.length > 0).length;
      const gain = withQc - bscsOnly;
      return `<tr>
        <td><strong>${esc(u)}</strong></td>
        <td>${sub.length}</td>
        <td>${bscsOnly}</td>
        <td><strong>${withQc}</strong></td>
        <td><span class="badge badge--fiab-ok">+${gain} manifestations</span></td>
      </tr>`;
    }).join('');

    // 3. Répertoire des 7 Bases de données et inventaires internationaux
    const basesRows = (DATA.basesRef || []).map((b) => {
      const extraLinks = (b.urls_complementaires || '').split('|').filter(Boolean)
        .map((u, idx) => `<a class="btn-text-sm" href="${esc(u)}" target="_blank" rel="noopener noreferrer">Lien ${idx + 2} ↗</a>`).join(' · ');
      return `<tr>
        <td><span class="code-pill">${esc(b.id_ressource)}</span> <strong>${esc(b.nom_base_inventaire)}</strong></td>
        <td>${esc(b.domaines_couverts)}</td>
        <td>${esc(b.niveaux_cibles)}</td>
        <td>${esc(b.interet_principal)}</td>
        <td><span class="badge badge--prog">${esc(b.statut_entrepot)}</span></td>
        <td><a class="btn-text-sm" href="${esc(b.url_principale)}" target="_blank" rel="noopener noreferrer">Portail ↗</a>${extraLinks ? ' · ' + extraLinks : ''}</td>
      </tr>`;
    }).join('');

    // 4. Exclusions journalisées
    const exclRows = (DATA.excludedRecit || []).map((r) => `<tr>
      <td><span class="code-pill">${esc(r.recit_id)}</span></td>
      <td>${esc(r.enonce_origine)}</td>
      <td><span class="badge badge--fiab-warn">${esc(r.categorie_exclusion)}</span></td>
      <td>${esc(r.justification_didactique)}</td>
    </tr>`).join('');

    el.innerHTML = `
      <section class="stat-card">
        <h3>Répertoire de référence — Bases de données et inventaires internationaux de conceptions (${(DATA.basesRef || []).length})</h3>
        <p class="card-meta" style="margin-bottom:0.65rem;">Conservé dans <code>data/repertoire_bases_inventaires_conceptions.csv</code> pour l'exploration scientifique et le développement d'instruments diagnostiques.</p>
        <table class="data-table">
          <thead><tr><th>Base / Ressource</th><th>Domaines couverts</th><th>Niveaux</th><th>Intérêt principal</th><th>Statut local</th><th>Liens</th></tr></thead>
          <tbody>${basesRows}</tbody>
        </table>
      </section>

      <div class="stats-grid-2">
        <section class="stat-card">
          <h3>Gain de couverture PDA (Fusion BSCS + Extension QC + P-prims/CI)</h3>
          <table class="data-table">
            <thead><tr><th>Univers PFEQ</th><th>Total PDA</th><th>BSCS seul</th><th>Fichier maître unifié</th><th>Gain net</th></tr></thead>
            <tbody>${covRows}</tbody>
          </table>
        </section>

        <section class="stat-card">
          <h3>Stratégies mises en œuvre × Évolution post-test (102 études UQAM)</h3>
          <table class="data-table">
            <thead><tr><th>Stratégie didactique</th><th>Études</th><th>Réduction</th><th>Résistance</th><th>Autre / Mixte</th></tr></thead>
            <tbody>${stratRows}</tbody>
          </table>
        </section>
      </div>

      <section class="stat-card">
        <h3>Journal d'audit épistémologique — Énoncés non-conceptuels exclus (${(DATA.excludedRecit || []).length})</h3>
        <p class="card-meta" style="margin-bottom:0.65rem;">Conformément à la grille diagnostique en 5 critères, ces énoncés ont été retirés du référentiel des conceptions et journalisés dans <code>data/conceptions_exclues_audit.csv</code>.</p>
        <table class="data-table">
          <thead><tr><th>ID d'origine</th><th>Énoncé d'origine</th><th>Catégorie d'exclusion</th><th>Justification didactique</th></tr></thead>
          <tbody>${exclRows}</tbody>
        </table>
      </section>
    `;
  }

  // ==================== MODALE DOSSIER D'ÉTUDE (LAZY RENDER) ====================
  function openFicheModal(fid) {
    const f = ficheById.get(fid);
    if (!f) return;
    state.activeFicheId = fid;
    state.modalTab = 'synthese';
    renderFicheModalContent();
    const dlg = document.getElementById('ficheModal');
    if (!dlg.open) dlg.showModal();
  }

  function renderFicheModalContent() {
    const f = ficheById.get(state.activeFicheId);
    if (!f) return;

    document.querySelectorAll('.subtab-btn').forEach((b) => {
      b.classList.toggle('is-active', b.dataset.mtab === state.modalTab);
    });

    document.getElementById('ficheModalBadges').innerHTML = `
      <span class="code-pill">${esc(f.id)}</span>
      <span class="badge badge--univ-nos">${esc(f.annee)}</span>
      ${f.progs.map((p) => `<span class="badge badge--prog">${esc(p)}</span>`).join('')}
      <span class="badge ${fiabBadgeCls(f.fiabilite)}">${esc(f.fiabilite)}</span>
    `;
    document.getElementById('ficheModalTitle').textContent = f.titre;
    document.getElementById('ficheModalMeta').textContent = `${f.auteurs} · ${f.milieu} · Devis : ${f.devis}`;

    const body = document.getElementById('ficheModalBody');
    if (state.modalTab === 'synthese') {
      const secs = f.sections || {};
      const secHtml = Object.entries(secs)
        .filter(([k]) => !['Repères de la fiche', 'Écarts et points à vérifier', 'Citation APA'].includes(k))
        .map(([k, v]) => `<h4>${esc(k)}</h4><p>${esc(v).replace(/\n/g, '<br>')}</p>`)
        .join('');

      body.innerHTML = `
        <dl class="meta-grid">
          <dt>Programmes MEQ</dt><dd>${esc(f.progs.join(', '))} (Compatibles PDA : ${esc(f.progsPda.join(', '))})</dd>
          <dt>Items PFEQ liés</dt><dd><code>${esc(f.pfeqNums.join(' · ') || '—')}</code> (${esc(f.pdas.join(', '))})</dd>
          <dt>Conceptions liées</dt><dd>${f.mcs.map((c) => {
            const m = mcByCode.get(c);
            return `<div><strong>${esc(c)}</strong> : ${esc(m ? m.text : '')}</div>`;
          }).join('')}</dd>
          <dt>Effectif</dt><dd>${esc(f.effBrut || 'Non rapporté')}</dd>
          <dt>Instruments</dt><dd>${esc(f.instruments)}</dd>
          <dt>Analyses déclarées</dt><dd>${esc(f.analyses)}</dd>
          <dt>Résultat clé</dt><dd><strong>${esc(f.resultat)}</strong></dd>
        </dl>
        ${secHtml}
      `;
    } else if (state.modalTab === 'transcrit') {
      body.innerHTML = f.transcrit
        ? `<div class="prose-block"><p>${esc(f.transcrit).replace(/\n/g, '</p><p>')}</p></div>`
        : '<p class="card-meta">Aucun transcrit détaillé disponible pour cette fiche.</p>';
    } else {
      body.innerHTML = `
        <h4>Sources utilisées lors de l'extraction</h4>
        <p>${esc(f.srcBrutes)}</p>
        <h4>Écarts et points de vigilance méthodologique</h4>
        <p>${esc(f.ecarts || 'Aucun écart particulier signalé.').replace(/\n/g, '<br>')}</p>
        <h4>Citation APA</h4>
        <p>${esc(f.apa)}</p>
      `;
    }

    document.getElementById('ficheModalLinks').innerHTML = [
      f.urlProjet ? `<a class="btn-text-sm" href="${esc(f.urlProjet)}" target="_blank" rel="noopener noreferrer">Page officielle du projet ↗</a>` : '',
      f.urlVideo ? `<a class="btn-text-sm" href="${esc(f.urlVideo)}" target="_blank" rel="noopener noreferrer">Enregistrement Panopto ↗</a>` : '',
      f.urlRapport ? `<a class="btn-text-sm" href="${esc(f.urlRapport)}" target="_blank" rel="noopener noreferrer">Rapport PDF ↗</a>` : ''
    ].filter(Boolean).join('');
  }

  // ==================== BASCULE D'ONGLETS ====================
  function switchTab(tab) {
    state.tab = tab;
    document.querySelectorAll('.tab-btn').forEach((b) => {
      const active = b.dataset.tab === tab;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-selected', String(active));
    });
    document.getElementById('tab-fiches').hidden = tab !== 'fiches';
    document.getElementById('tab-conceptions').hidden = tab !== 'conceptions';
    document.getElementById('tab-pda').hidden = tab !== 'pda';
    document.getElementById('tab-stats').hidden = tab !== 'stats';

    if (tab === 'fiches') filterAndRenderFiches();
    else if (tab === 'conceptions') filterAndRenderMc();
    else if (tab === 'pda') filterAndRenderPda();
    else renderStatsDashboard();
  }

  // ==================== DÉLÉGATION D'ÉVÉNEMENTS (AbortSignal) ====================
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-action]');
    if (!el) return;
    const act = el.dataset.action;

    if (act === 'switch-tab') {
      switchTab(el.dataset.tab);
    } else if (act === 'toggle-f-prog') {
      const p = el.dataset.prog;
      state.fProg = state.fProg === p ? '' : p;
      document.querySelectorAll('#fProgChips .prog-chip').forEach((c) => {
        c.classList.toggle('is-active', c.dataset.prog === state.fProg);
      });
      state.fPage = 1;
      filterAndRenderFiches();
    } else if (act === 'clear-f-search') {
      state.fq = '';
      document.getElementById('fSearch').value = '';
      state.fPage = 1;
      filterAndRenderFiches();
    } else if (act === 'reset-fiches') {
      Object.assign(state, {
        fq: '', fFull: false, fProg: '', fProgCompat: false, fUniv: '', fDevis: '',
        fFiab: '', fStrat: '', fStratMode: 'mise', fPersist: '', fAnnee: '', fMilieu: '',
        fCrossMc: '', fCrossPda: '', fPage: 1
      });
      document.getElementById('fSearch').value = '';
      document.getElementById('fFullTextChk').checked = false;
      document.getElementById('fProgCompatChk').checked = false;
      ['fUnivSelect', 'fDevisSelect', 'fFiabSelect', 'fStratSelect', 'fPersistSelect', 'fAnneeSelect', 'fMilieuSelect']
        .forEach((id) => { document.getElementById(id).value = ''; });
      document.querySelectorAll('#fProgChips .prog-chip').forEach((c) => c.classList.remove('is-active'));
      filterAndRenderFiches();
    } else if (act === 'clear-cross-filter') {
      state.fCrossMc = '';
      state.fCrossPda = '';
      state.fPage = 1;
      filterAndRenderFiches();
    } else if (act === 'open-fiche') {
      openFicheModal(el.dataset.id);
    } else if (act === 'close-fiche-modal') {
      document.getElementById('ficheModal').close();
    } else if (act === 'switch-modal-tab') {
      state.modalTab = el.dataset.mtab;
      renderFicheModalContent();
    } else if (act === 'open-about') {
      document.getElementById('aboutModal').showModal();
    } else if (act === 'close-about') {
      document.getElementById('aboutModal').close();
    } else if (act === 'jump-to-mc') {
      const code = el.dataset.code;
      state.mcq = code;
      document.getElementById('mcSearch').value = code;
      state.mcPage = 1;
      switchTab('conceptions');
    } else if (act === 'jump-to-pda') {
      const pid = el.dataset.pda;
      state.pdaq = pid;
      document.getElementById('pdaSearch').value = pid;
      state.pdaPage = 1;
      switchTab('pda');
    } else if (act === 'filter-fiches-by-mc') {
      state.fCrossMc = el.dataset.code;
      state.fCrossPda = '';
      state.fPage = 1;
      switchTab('fiches');
    } else if (act === 'clear-mc-search') {
      state.mcq = '';
      document.getElementById('mcSearch').value = '';
      state.mcPage = 1;
      filterAndRenderMc();
    } else if (act === 'reset-mc') {
      Object.assign(state, { mcq: '', mcSrc: '', mcStatutPfeq: '', mcDom: '', mcTopic: '', mcProg: '', mcDiff: '', mcPrev: 0, mcPage: 1 });
      document.getElementById('mcSearch').value = '';
      ['mcSourceSelect', 'mcStatutPfeqSelect', 'mcDomainSelect', 'mcProgSelect', 'mcDiffSelect'].forEach((id) => { document.getElementById(id).value = ''; });
      document.getElementById('mcPrevSelect').value = '0';
      updateMcTopicOptions();
      filterAndRenderMc();
    } else if (act === 'clear-pda-search') {
      state.pdaq = '';
      document.getElementById('pdaSearch').value = '';
      state.pdaPage = 1;
      filterAndRenderPda();
    } else if (act === 'reset-pda') {
      Object.assign(state, { pdaq: '', pdaProg: '', pdaStatut: '', pdaUniv: '', pdaType: '', pdaBloom: '', pdaMode: 'all', pdaPage: 1 });
      document.getElementById('pdaSearch').value = '';
      ['pdaProgSelect', 'pdaStatutSelect', 'pdaUnivSelect', 'pdaTypeSelect', 'pdaBloomSelect'].forEach((id) => { document.getElementById(id).value = ''; });
      document.getElementById('pdaLinkMode').value = 'all';
      filterAndRenderPda();
    } else if (act === 'page-fiches') {
      state.fPage = Number(el.dataset.page);
      filterAndRenderFiches();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } else if (act === 'page-mc') {
      state.mcPage = Number(el.dataset.page);
      filterAndRenderMc();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } else if (act === 'page-pda') {
      state.pdaPage = Number(el.dataset.page);
      filterAndRenderPda();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } else if (act === 'copy-krec') {
      const m = mcByCode.get(el.dataset.code);
      if (!m) return;
      const snippet = [
        `[${m.code}] ${m.name ? m.name + ' — ' : ''}${m.domain} (${m.topic})`,
        `• Type : ${m.cogType || m.src} | Ancrage PFEQ : ${m.statutPfeq}`,
        m.mech ? `• Mécanisme cognitif : ${m.mech}` : null,
        `• Manifestation / Conception élève : ${m.text}`,
        m.idea ? `• Modèle scientifique visé (PFEQ) : ${m.idea}` : null,
        m.lever ? `• Levier didactique (recherche) : ${m.lever}` : null,
        `• Programmes PFEQ : ${m.progs.join(', ') || 'Aucun (laissé vide)'} | PDA : ${m.pdas.join(', ') || 'Aucune (laissée vide)'}`,
        `• Référence : ${m.ref || '—'}${m.url ? ' (' + m.url.split('|')[0].trim() + ')' : ''}`
      ].filter(Boolean).join('\n');
      navigator.clipboard?.writeText(snippet).then(() => showToast(`Fiche ${m.code} copiée dans le presse-papiers`));
    } else if (act === 'export-fiches-csv') {
      downloadCsv(
        'partenariat_uqam_selection.csv',
        ['id_fiche', 'annee', 'titre', 'auteurs', 'milieu', 'programmes_pfeq', 'devis_corrige', 'n_eleves', 'fiabilite_source', 'conceptions_codes', 'pda_ids', 'resultat_cle'],
        state.fFiltered.map((f) => [f.id, f.annee, f.titre, f.auteurs, f.milieu, f.progs.join('|'), f.devis, f.n ?? '', f.fiabilite, f.mcs.join('|'), f.pdas.join('|'), f.resultat])
      );
    } else if (act === 'export-mc-csv') {
      downloadCsv(
        'conceptions_unifiees_selection.csv',
        ['misconception_code', 'source', 'type_ressource_cognitive', 'nom_concept_ou_p_prim', 'domain', 'topic', 'mecanisme_cognitif', 'misconception_text', 'scientific_idea', 'piste_didactique_productive', 'statut_ancrage_pfeq', 'grade_bands', 'difficulte_qc', 'programmes_pfeq', 'pda_ids', 'uqam_fiches', 'reference_bibliographique', 'source_url'],
        state.mcFiltered.map((m) => [m.code, m.src, m.cogType, m.name, m.domain, m.topic, m.mech, m.text, m.idea, m.lever, m.statutPfeq, m.gb, m.diffQc, m.progs.join('|'), m.pdas.join('|'), m.fiches.join('|'), m.ref, m.url])
      );
    } else if (act === 'export-pda-csv') {
      downloadCsv(
        'pda_manifestations_selection.csv',
        ['id_manifestation', 'univers', 'section', 'concept_prescrit', 'manifestation', 'type_de_savoir', 'bloom', 'difficulte_qc', 'programmes', 'conceptions_codes', 'uqam_fiches'],
        state.pdaFiltered.map((p) => [p.id, p.univ, p.sec, p.concept, p.text, p.type, p.bloom, p.diffQc, p.prog.map((x) => `${x.p}:${x.s}`).join('|'), p.mcs.join('|'), p.fiches.join('|')])
      );
    }
  }, { signal });

  // Écouteurs de formulaires
  const bindInput = (id, fn) => document.getElementById(id).addEventListener('input', fn, { signal });
  const bindChange = (id, fn) => document.getElementById(id).addEventListener('change', fn, { signal });

  bindInput('fSearch', (e) => { state.fq = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fFullTextChk', (e) => { state.fFull = e.target.checked; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fProgCompatChk', (e) => { state.fProgCompat = e.target.checked; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fUnivSelect', (e) => { state.fUniv = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fDevisSelect', (e) => { state.fDevis = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fFiabSelect', (e) => { state.fFiab = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fStratSelect', (e) => { state.fStrat = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fStratMode', (e) => { state.fStratMode = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fPersistSelect', (e) => { state.fPersist = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fAnneeSelect', (e) => { state.fAnnee = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fMilieuSelect', (e) => { state.fMilieu = e.target.value; state.fPage = 1; filterAndRenderFiches(); });
  bindChange('fSortSelect', (e) => { state.fSort = e.target.value; state.fPage = 1; filterAndRenderFiches(); });

  bindInput('mcSearch', (e) => { state.mcq = e.target.value; state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcSourceSelect', (e) => { state.mcSrc = e.target.value; state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcStatutPfeqSelect', (e) => { state.mcStatutPfeq = e.target.value; state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcDomainSelect', (e) => { state.mcDom = e.target.value; updateMcTopicOptions(); state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcTopicSelect', (e) => { state.mcTopic = e.target.value; state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcProgSelect', (e) => { state.mcProg = e.target.value; state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcDiffSelect', (e) => { state.mcDiff = e.target.value; state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcPrevSelect', (e) => { state.mcPrev = Number(e.target.value); state.mcPage = 1; filterAndRenderMc(); });
  bindChange('mcSortSelect', (e) => { state.mcSort = e.target.value; state.mcPage = 1; filterAndRenderMc(); });

  bindInput('pdaSearch', (e) => { state.pdaq = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });
  bindChange('pdaProgSelect', (e) => { state.pdaProg = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });
  bindChange('pdaStatutSelect', (e) => { state.pdaStatut = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });
  bindChange('pdaUnivSelect', (e) => { state.pdaUniv = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });
  bindChange('pdaTypeSelect', (e) => { state.pdaType = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });
  bindChange('pdaBloomSelect', (e) => { state.pdaBloom = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });
  bindChange('pdaLinkMode', (e) => { state.pdaMode = e.target.value; state.pdaPage = 1; filterAndRenderPda(); });

  window.addEventListener('pagehide', () => controller.abort(), { once: true });

  initControls();
  filterAndRenderFiches();
})();
