// ITM Profiler v3 - Occupation-first + task-level readiness + ARE integration
(function () {
  'use strict';

  // ---------------------------------------------------------------------------
  // Data setup
  // ---------------------------------------------------------------------------

  const DATA = window.ITM_V3_DATA || {};
  const DOMAINS = DATA.domains || {};
  const TASK_BANK = DATA.tasks || {};
  const ADJACENCY = DATA.adjacency || {};
  const OCCUPATIONS = Array.isArray(DATA.occupations) ? DATA.occupations : [];
  const ARCHETYPE_CODES = new Set(Array.isArray(DATA.occupation_archetypes) ? DATA.occupation_archetypes : []);
  const Q_BANK = DATA.question_bank || {};

  const DOMAIN_NAMES = Object.keys(DOMAINS).sort((a, b) => {
    const ta = Number(DOMAINS[a]?.tier || 2);
    const tb = Number(DOMAINS[b]?.tier || 2);
    if (ta !== tb) return ta - tb;
    return a.localeCompare(b);
  });

  const OCC_BY_CODE = new Map(OCCUPATIONS.map(o => [o.code, o]));
  const OCC_ARCHETYPES = OCCUPATIONS.filter(o => ARCHETYPE_CODES.has(o.code));

  const ARE_ITEMS = Array.isArray(Q_BANK.are_items) ? Q_BANK.are_items : [];
  const SKILL_ITEMS = Array.isArray(Q_BANK.skill_items) ? Q_BANK.skill_items : [];
  const READINESS_LABELS = Array.isArray(Q_BANK.readiness_scale_labels) && Q_BANK.readiness_scale_labels.length === 5
    ? Q_BANK.readiness_scale_labels
    : ['None', 'Aware', 'Do it', 'Own it', 'Expert'];
  const AGREEMENT_LABELS = Array.isArray(Q_BANK.agreement_scale_labels) && Q_BANK.agreement_scale_labels.length === 5
    ? Q_BANK.agreement_scale_labels
    : ['Disagree', 'Slightly', 'Neutral', 'Agree', 'Strongly'];

  const GOALS = [
    {
      key: 'goal_depth',
      title: 'Deepen my core',
      desc: 'Strengthen trusted judgment and role-defining depth.'
    },
    {
      key: 'goal_breadth',
      title: 'Broaden around core',
      desc: 'Add adjacent range while keeping one defensible anchor.'
    },
    {
      key: 'goal_second_spike',
      title: 'Build second spike',
      desc: 'Develop another domain to real ownership level.'
    },
    {
      key: 'goal_integrator',
      title: 'Become integrator',
      desc: 'Own seams across domains, teams, and AI workflows.'
    }
  ];

  const RELEVANCE_LEVELS = [
    { value: 0, short: 'None' },
    { value: 1, short: 'Familiar' },
    { value: 2, short: 'Regular' },
    { value: 3, short: 'Core' }
  ];

  // ---------------------------------------------------------------------------
  // Config / state
  // ---------------------------------------------------------------------------

  const STORAGE_KEY = 'itm_v3_profile';
  const PROBE_BUDGET = 14;
  const MIN_DOMAIN_ANSWERS = 6;
  const MIN_PROBE_ANSWERS = 10;
  const PROBE_COMPLETION_RATIO = 0.8;

  let state = {
    occupationCode: null,
    aiMix: 3, // 1..5
    domainRelevance: {}, // domain -> 0..3
    selectedProbes: [],
    taskProbes: {}, // probe key -> 1..5
    areItems: {}, // are key -> 1..5
    skills: {}, // skill key -> 1..5
    goal: null,
    showAllDomains: false
  };

  const occView = {
    mode: 'archetype', // archetype | full
    filter: 'all', // all | heavy | light
    search: ''
  };

  // ---------------------------------------------------------------------------
  // Helpers
  // ---------------------------------------------------------------------------

  function qs(sel, parent) { return (parent || document).querySelector(sel); }
  function qsa(sel, parent) { return Array.from((parent || document).querySelectorAll(sel)); }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
  function avg(arr) {
    const vals = arr.filter(v => typeof v === 'number' && !Number.isNaN(v));
    return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0;
  }
  function pct01(v) { return Math.round(clamp(v, 0, 1) * 100); }
  function normLikert(v) { return clamp((Number(v) - 1) / 4, 0, 1); }
  function normMix(v) { return clamp((Number(v) - 1) / 4, 0, 1); }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', '\'': '&#39;' }[c]
    ));
  }
  function hashProbe(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h += (h << 1) + (h << 4) + (h << 7) + (h << 8) + (h << 24);
    }
    return Math.abs(h >>> 0).toString(36);
  }
  function getDomainTier(name) {
    return Number(DOMAINS[name]?.tier || 2);
  }
  function getDomainUsage(name) {
    return Number(DOMAINS[name]?.usage_pct || 0);
  }
  function getHeavyTargetShare() {
    return clamp(0.7 + (Number(state.aiMix || 3) - 3) * 0.05, 0.5, 0.85);
  }

  function saveLocal() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (err) {
      // Ignore quota or privacy mode failures.
    }
  }

  function loadLocal() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      state = {
        ...state,
        ...parsed,
        domainRelevance: { ...(parsed.domainRelevance || {}) },
        taskProbes: { ...(parsed.taskProbes || {}) },
        areItems: { ...(parsed.areItems || {}) },
        skills: { ...(parsed.skills || {}) },
        selectedProbes: Array.isArray(parsed.selectedProbes) ? parsed.selectedProbes : [],
        showAllDomains: !!parsed.showAllDomains
      };
    } catch (err) {
      // Ignore parse errors.
    }
  }

  // ---------------------------------------------------------------------------
  // Occupation anchor
  // ---------------------------------------------------------------------------

  function getOccupationPool() {
    let pool = occView.mode === 'full' ? OCCUPATIONS : OCC_ARCHETYPES;
    if (occView.filter !== 'all') {
      pool = pool.filter(o => o.bucket === occView.filter);
    }
    const q = occView.search.trim().toLowerCase();
    if (q) {
      pool = pool.filter(o => (
        o.title.toLowerCase().includes(q) ||
        String(o.code || '').toLowerCase().includes(q) ||
        String(o.dominant_domain || '').toLowerCase().includes(q)
      ));
    }
    return pool;
  }

  function renderOccupationList() {
    const list = qs('#occupationList');
    const count = qs('#occCount');
    const toggleBtn = qs('#toggleOccModeBtn');
    if (!list || !count || !toggleBtn) return;

    const pool = getOccupationPool();
    toggleBtn.textContent = occView.mode === 'archetype' ? 'Show Full List' : 'Show 70/30 Curated List';

    const countLabel = occView.mode === 'archetype'
      ? `${pool.length} occupations shown (70/30 AI-heavy/light curated set)`
      : `${pool.length} occupations shown (full compact list)`;
    count.textContent = countLabel;

    if (!pool.length) {
      list.innerHTML = '<div class="status warn">No occupations match this filter.</div>';
      return;
    }

    list.innerHTML = pool.map(o => {
      const selected = state.occupationCode === o.code ? 'selected' : '';
      const bucketClass = o.bucket === 'heavy' ? 'tag-heavy' : 'tag-light';
      return `<button type="button" class="occ-card ${selected}" data-occ-code="${escapeHtml(o.code)}">
        <div class="occ-title">${escapeHtml(o.title)}</div>
        <div class="occ-meta">
          <span>${escapeHtml(o.code)}</span>
          <span>${escapeHtml(o.dominant_domain || '')}</span>
        </div>
        <div class="occ-meta" style="margin-top:6px;">
          <span class="tag ${bucketClass}">${escapeHtml(o.bucket || 'unknown')}</span>
          <span>Readiness ${escapeHtml(o.readiness)}</span>
        </div>
      </button>`;
    }).join('');
  }

  function getRecommendedDomains(code) {
    const targetCode = code || state.occupationCode;
    const rec = [];
    const seen = new Set();
    const pushDomain = (name) => {
      if (!name || seen.has(name) || !DOMAINS[name]) return;
      seen.add(name);
      rec.push(name);
    };

    if (targetCode && OCC_BY_CODE.has(targetCode)) {
      const occ = OCC_BY_CODE.get(targetCode);
      (occ.top_domains || []).forEach(d => pushDomain(d.name));
      const dom = occ.dominant_domain;
      const adj = ADJACENCY[dom] || {};
      (adj.similar || []).slice(0, 3).forEach(pushDomain);
      (adj.contrasting || []).slice(0, 2).forEach(pushDomain);
    }

    if (!rec.length) {
      DOMAIN_NAMES
        .slice()
        .sort((a, b) => getDomainTier(a) - getDomainTier(b) || getDomainUsage(b) - getDomainUsage(a))
        .slice(0, 10)
        .forEach(pushDomain);
    }

    if (rec.length < 10) {
      DOMAIN_NAMES
        .slice()
        .sort((a, b) => getDomainUsage(b) - getDomainUsage(a))
        .forEach(pushDomain);
    }

    return rec.slice(0, 10);
  }

  function seedDomainsFromOccupation(code) {
    if (!code || !OCC_BY_CODE.has(code)) return;
    const rec = getRecommendedDomains(code);
    rec.forEach((name, idx) => {
      if (state.domainRelevance[name] !== undefined) return;
      if (idx === 0) state.domainRelevance[name] = 3;
      else if (idx <= 2) state.domainRelevance[name] = 2;
      else if (idx <= 6) state.domainRelevance[name] = 1;
    });
  }

  // ---------------------------------------------------------------------------
  // Domain + task probe selection
  // ---------------------------------------------------------------------------

  function domainSort(a, b) {
    if (a.level !== b.level) return b.level - a.level;
    if (a.tier !== b.tier) return a.tier - b.tier;
    return getDomainUsage(b.name) - getDomainUsage(a.name);
  }

  function pickTaskForDomain(domainName, usedTaskSig, areCounts) {
    const tasks = Array.isArray(TASK_BANK[domainName]) ? TASK_BANK[domainName] : [];
    const available = tasks.filter(t => !usedTaskSig.has(`${domainName}::${t.task}`));
    if (!available.length) return null;

    available.sort((a, b) => {
      const areA = String(a.are || '').toLowerCase();
      const areB = String(b.are || '').toLowerCase();
      const countA = Number(areCounts[areA] || 0);
      const countB = Number(areCounts[areB] || 0);
      if (countA !== countB) return countA - countB;
      const autoA = Number.isFinite(Number(a.ai_autonomy)) ? Number(a.ai_autonomy) : 3;
      const autoB = Number.isFinite(Number(b.ai_autonomy)) ? Number(b.ai_autonomy) : 3;
      return Math.abs(autoA - 3) - Math.abs(autoB - 3);
    });
    return available[0];
  }

  function selectFromDomainBucket(domainRows, target, usedTaskSig, areCounts, probes) {
    if (!domainRows.length || target <= 0) return;

    const perDomainCap = {};
    const perDomainCount = {};
    domainRows.forEach(d => {
      perDomainCap[d.name] = d.level >= 3 ? 3 : 2;
      perDomainCount[d.name] = 0;
    });

    let cursor = 0;
    let safety = 0;
    while (probes.length < target && safety < 1000) {
      safety += 1;
      const row = domainRows[cursor % domainRows.length];
      cursor += 1;
      if (!row) continue;

      if (perDomainCount[row.name] >= perDomainCap[row.name]) {
        const allCapped = domainRows.every(d => perDomainCount[d.name] >= perDomainCap[d.name]);
        if (allCapped) break;
        continue;
      }

      const task = pickTaskForDomain(row.name, usedTaskSig, areCounts);
      if (!task) {
        perDomainCount[row.name] = perDomainCap[row.name];
        continue;
      }

      const sig = `${row.name}::${task.task}`;
      usedTaskSig.add(sig);
      perDomainCount[row.name] += 1;

      const are = String(task.are || '').toLowerCase();
      areCounts[are] = Number(areCounts[are] || 0) + 1;
      probes.push({
        key: `probe_${hashProbe(sig)}`,
        domain: row.name,
        task: task.task,
        are: task.are || 'Enable',
        ai_autonomy: Number.isFinite(Number(task.ai_autonomy)) ? Number(task.ai_autonomy) : null,
        domainTier: row.tier
      });
    }
  }

  function selectProbes() {
    const claimed = Object.entries(state.domainRelevance)
      .filter(([, level]) => Number(level) >= 1)
      .map(([name, level]) => ({
        name,
        level: Number(level),
        tier: getDomainTier(name)
      }))
      .sort(domainSort);

    if (!claimed.length) return [];

    const heavy = claimed.filter(d => d.tier === 1);
    const light = claimed.filter(d => d.tier !== 1);

    const heavyTarget = clamp(Math.round(PROBE_BUDGET * getHeavyTargetShare()), 4, PROBE_BUDGET - 3);
    const lightTarget = PROBE_BUDGET - heavyTarget;

    const usedTaskSig = new Set();
    const areCounts = { avoid: 0, enable: 0, rebound: 0 };
    const probes = [];

    selectFromDomainBucket(heavy, heavyTarget, usedTaskSig, areCounts, probes);
    selectFromDomainBucket(light, heavyTarget + lightTarget, usedTaskSig, areCounts, probes);

    if (probes.length < PROBE_BUDGET) {
      selectFromDomainBucket(claimed, PROBE_BUDGET, usedTaskSig, areCounts, probes);
    }

    return probes.slice(0, PROBE_BUDGET);
  }

  // ---------------------------------------------------------------------------
  // Rendering helpers
  // ---------------------------------------------------------------------------

  function makeScale(name, value, labels) {
    const safeName = escapeHtml(name);
    return `<div class="scale" role="radiogroup" aria-label="${safeName}">
      ${[1, 2, 3, 4, 5].map(n => `
        <label>
          <input type="radio" name="${safeName}" value="${n}" ${Number(value) === n ? 'checked' : ''} />
          <span class="scale-num">${n}</span>
          <span class="scale-word">${escapeHtml(labels[n - 1])}</span>
        </label>
      `).join('')}
    </div>`;
  }

  function renderDomainList() {
    const container = qs('#domainList');
    const showAllBtn = qs('#showAllDomainsBtn');
    if (!container || !showAllBtn) return;

    const recommended = getRecommendedDomains();
    const allOrder = state.showAllDomains
      ? [...recommended, ...DOMAIN_NAMES.filter(n => !recommended.includes(n))]
      : recommended;

    showAllBtn.textContent = state.showAllDomains ? 'Show Recommended Domains Only' : 'Show All 29 Domains';

    container.innerHTML = allOrder.map(name => {
      const profile = DOMAINS[name] || {};
      const val = Number(state.domainRelevance[name] ?? 0);
      return `<div class="domain-card">
        <div style="min-width:0; flex:1;">
          <div class="domain-name">${escapeHtml(name)}</div>
          <div class="domain-desc">${escapeHtml(profile.description || '')}</div>
        </div>
        <div class="relevance-select">
          ${RELEVANCE_LEVELS.map(l => `
            <label class="rel-option ${val === l.value ? 'selected' : ''}">
              <input type="radio" name="rel_${escapeHtml(name)}" value="${l.value}" ${val === l.value ? 'checked' : ''} />
              <span>${escapeHtml(l.short)}</span>
            </label>
          `).join('')}
        </div>
      </div>`;
    }).join('');
  }

  function renderTaskProbes() {
    const container = qs('#taskProbeList');
    const summary = qs('#probeSummary');
    if (!container || !summary) return;

    const probes = selectProbes();
    state.selectedProbes = probes;

    const validKeys = new Set(probes.map(p => p.key));
    Object.keys(state.taskProbes).forEach(key => {
      if (!validKeys.has(key)) delete state.taskProbes[key];
    });

    if (!probes.length) {
      summary.classList.add('hidden');
      container.innerHTML = '<div class="status warn">Mark at least one domain as Familiar, Regular, or Core to generate task probes.</div>';
      return;
    }

    const heavyCount = probes.filter(p => p.domainTier === 1).length;
    const lightCount = probes.length - heavyCount;
    const targetHeavyPct = pct01(getHeavyTargetShare());
    const actualHeavyPct = pct01(heavyCount / probes.length);
    summary.classList.remove('hidden');
    summary.textContent = `Generated ${probes.length} probes. Heavy/Light: ${heavyCount}/${lightCount} (actual ${actualHeavyPct}% heavy, target ${targetHeavyPct}% heavy).`;

    const byDomain = {};
    probes.forEach(p => {
      if (!byDomain[p.domain]) byDomain[p.domain] = [];
      byDomain[p.domain].push(p);
    });

    const blocks = [];
    Object.entries(byDomain).forEach(([domain, items]) => {
      blocks.push(`<div class="status info" style="margin-top:6px;">${escapeHtml(domain)}</div>`);
      items.forEach(p => {
        const val = state.taskProbes[p.key];
        const areClass = String(p.are || '').toLowerCase();
        const autoLabel = p.ai_autonomy === null ? 'n/a' : p.ai_autonomy.toFixed(1);
        blocks.push(`<div class="question">
          <div class="question-head">
            <div class="question-name">${escapeHtml(p.task)}</div>
            <span class="tag tag-${escapeHtml(areClass)}">${escapeHtml(p.are)}</span>
          </div>
          <div class="question-desc">Ownership + judgment level for this task type. (AI autonomy reference: ${escapeHtml(autoLabel)}/5)</div>
          ${makeScale(p.key, val, READINESS_LABELS)}
        </div>`);
      });
    });

    container.innerHTML = blocks.join('');
  }

  function renderAREItems() {
    const container = qs('#areItemsList');
    if (!container) return;
    container.innerHTML = ARE_ITEMS.map(item => {
      const key = `are_${item.key}`;
      const val = state.areItems[key];
      const dim = String(item.dimension || '').toLowerCase();
      return `<div class="question">
        <div class="question-head">
          <div class="question-name">${escapeHtml(item.name)}</div>
          <span class="tag tag-${escapeHtml(dim)}">${escapeHtml(item.dimension)}</span>
        </div>
        <div class="question-desc">${escapeHtml(item.desc || '')}</div>
        ${makeScale(key, val, AGREEMENT_LABELS)}
      </div>`;
    }).join('');
  }

  function renderSkills() {
    const container = qs('#skillsList');
    if (!container) return;
    container.innerHTML = SKILL_ITEMS.map(item => {
      const val = state.skills[item.key];
      return `<div class="question">
        <div class="question-head">
          <div class="question-name">${escapeHtml(item.name)}</div>
          <span class="tag">${escapeHtml(item.signal)}</span>
        </div>
        <div class="question-desc">${escapeHtml(item.desc || '')}</div>
        ${makeScale(item.key, val, READINESS_LABELS)}
      </div>`;
    }).join('');
  }

  function renderGoals() {
    const container = qs('#goalOptions');
    if (!container) return;
    container.innerHTML = GOALS.map(g => `
      <label class="goal-card">
        <input type="radio" name="goal" value="${escapeHtml(g.key)}" ${state.goal === g.key ? 'checked' : ''} />
        <strong>${escapeHtml(g.title)}</strong>
        <span>${escapeHtml(g.desc)}</span>
      </label>
    `).join('');
  }

  function syncUiSelections() {
    qsa('.pill-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.filter === occView.filter);
    });
    qsa('#aiMixScale input[type="radio"]').forEach(input => {
      input.checked = Number(input.value) === Number(state.aiMix || 3);
    });
    const search = qs('#occSearch');
    if (search && search.value !== occView.search) search.value = occView.search;
  }

  function renderAll() {
    syncUiSelections();
    renderOccupationList();
    renderDomainList();
    renderTaskProbes();
    renderAREItems();
    renderSkills();
    renderGoals();
    updateProgress();
  }

  // ---------------------------------------------------------------------------
  // Progress + validation
  // ---------------------------------------------------------------------------

  function countProgress() {
    const domainDone = Object.keys(state.domainRelevance).length;
    const probeTotal = Math.max(MIN_PROBE_ANSWERS, state.selectedProbes.length);
    const validProbeKeys = new Set(state.selectedProbes.map(p => p.key));
    const probeDone = Object.entries(state.taskProbes).filter(([k, v]) => validProbeKeys.has(k) && Number(v) >= 1).length;
    const areDone = ARE_ITEMS.filter(item => Number(state.areItems[`are_${item.key}`]) >= 1).length;
    const skillsDone = SKILL_ITEMS.filter(item => Number(state.skills[item.key]) >= 1).length;

    const total = 1 + 1 + MIN_DOMAIN_ANSWERS + probeTotal + ARE_ITEMS.length + SKILL_ITEMS.length + 1;
    const done = (state.occupationCode ? 1 : 0)
      + (Number(state.aiMix) >= 1 ? 1 : 0)
      + Math.min(domainDone, MIN_DOMAIN_ANSWERS)
      + Math.min(probeDone, probeTotal)
      + areDone
      + skillsDone
      + (state.goal ? 1 : 0);

    return { total, done, probeDone, probeTotal, domainDone, areDone, skillsDone };
  }

  function updateProgress() {
    const { total, done } = countProgress();
    const pct = Math.round((done / Math.max(1, total)) * 100);
    const fill = qs('#progressFill');
    const text = qs('#progressText');
    if (fill) fill.style.width = `${pct}%`;
    if (text) text.textContent = `${pct}% done`;
  }

  function showValidation(msg) {
    const box = qs('#validationMessage');
    if (!box) return;
    box.textContent = msg;
    box.classList.remove('hidden');
  }

  function hideValidation() {
    const box = qs('#validationMessage');
    if (!box) return;
    box.textContent = '';
    box.classList.add('hidden');
  }

  function validateForAnalyze() {
    if (!state.occupationCode) {
      return 'Select an occupation anchor first.';
    }
    if (!Number(state.aiMix)) {
      return 'Set your AI-heavy vs AI-light work mix.';
    }

    const domainDone = Object.keys(state.domainRelevance).length;
    if (domainDone < MIN_DOMAIN_ANSWERS) {
      return `Rate at least ${MIN_DOMAIN_ANSWERS} domains (${domainDone} done).`;
    }
    const coreCount = Object.values(state.domainRelevance).filter(v => Number(v) >= 2).length;
    if (coreCount < 1) {
      return 'Mark at least one domain as Regular or Core.';
    }

    const validProbeKeys = new Set(state.selectedProbes.map(p => p.key));
    const probeDone = Object.entries(state.taskProbes).filter(([k, v]) => validProbeKeys.has(k) && Number(v) >= 1).length;
    const required = Math.max(MIN_PROBE_ANSWERS, Math.ceil(state.selectedProbes.length * PROBE_COMPLETION_RATIO));
    if (probeDone < required) {
      return `Answer at least ${required} task probes (${probeDone} done).`;
    }

    const areDone = ARE_ITEMS.filter(item => Number(state.areItems[`are_${item.key}`]) >= 1).length;
    if (areDone < ARE_ITEMS.length) {
      return `Complete all ARE dynamics items (${areDone}/${ARE_ITEMS.length}).`;
    }

    const skillsDone = SKILL_ITEMS.filter(item => Number(state.skills[item.key]) >= 1).length;
    if (skillsDone < SKILL_ITEMS.length) {
      return `Complete all skill signal items (${skillsDone}/${SKILL_ITEMS.length}).`;
    }

    if (!state.goal) {
      return 'Select a growth direction.';
    }
    return null;
  }

  // ---------------------------------------------------------------------------
  // Scoring
  // ---------------------------------------------------------------------------

  function computeDomainScores() {
    const probeMap = {};
    state.selectedProbes.forEach(p => {
      const v = Number(state.taskProbes[p.key]);
      if (!Number.isFinite(v)) return;
      if (!probeMap[p.domain]) probeMap[p.domain] = [];
      probeMap[p.domain].push(normLikert(v));
    });

    const rows = DOMAIN_NAMES.map(name => {
      const level = Number(state.domainRelevance[name] || 0);
      const rel = level / 3;
      const taskVals = probeMap[name] || [];
      const taskDepth = avg(taskVals);
      const score = taskVals.length ? (0.45 * rel + 0.55 * taskDepth) : rel;
      const profile = DOMAINS[name] || {};
      return {
        name,
        level,
        score,
        tier: Number(profile.tier || 2),
        usage_pct: Number(profile.usage_pct || 0),
        weighted_readiness: Number(profile.weighted_readiness || 0),
        pct_avoid: Number(profile.pct_avoid || 0),
        pct_enable: Number(profile.pct_enable || 0),
        pct_rebound: Number(profile.pct_rebound || 0)
      };
    }).sort((a, b) => b.score - a.score);

    return rows;
  }

  function getSignalScore(signal) {
    const vals = SKILL_ITEMS
      .filter(s => s.signal === signal)
      .map(s => Number(state.skills[s.key]))
      .filter(v => Number.isFinite(v))
      .map(normLikert);
    return avg(vals);
  }

  function computeMetrics() {
    const domains = computeDomainScores();
    const domainMap = new Map(domains.map(d => [d.name, d.score]));

    const values = domains.map(d => d.score);
    const total = values.reduce((s, v) => s + v, 0) || 1;
    const shares = values.map(v => v / total);
    const hhi = shares.reduce((s, v) => s + v * v, 0);
    const hMin = 1 / Math.max(1, values.length);
    const concentration = clamp((hhi - hMin) / Math.max(1e-9, (1 - hMin)), 0, 1);

    const peak1 = domains[0]?.score || 0;
    const peak2 = domains[1]?.score || 0;
    const peak3 = domains[2]?.score || 0;

    const breadthCount = values.filter(v => v >= 0.4).length;
    const breadth = clamp(breadthCount / 5, 0, 1);

    const primary = domains[0]?.name;
    const adj = (ADJACENCY[primary] || {}).similar || [];
    const adjacentBreadth = avg(adj.map(name => domainMap.get(name) || 0));

    const judgment = getSignalScore('judgment');
    const translation = getSignalScore('translation');
    const integration = getSignalScore('integration');
    const breadthSignal = getSignalScore('breadth');

    const taskReadinessByAre = { avoid: [], enable: [], rebound: [] };
    const allProbeReadiness = [];
    state.selectedProbes.forEach(p => {
      const ans = Number(state.taskProbes[p.key]);
      if (!Number.isFinite(ans)) return;
      const user = normLikert(ans);
      const d = DOMAINS[p.domain] || {};
      const base = clamp(Number(d.weighted_readiness || 0) / 100, 0, 1);
      const auto = p.ai_autonomy === null ? base : clamp((Number(p.ai_autonomy) - 1) / 4, 0, 1);
      const readiness = clamp(0.5 * user + 0.3 * base + 0.2 * auto, 0, 1);
      const dim = String(p.are || '').toLowerCase();
      if (taskReadinessByAre[dim]) taskReadinessByAre[dim].push(readiness);
      allProbeReadiness.push(readiness);
    });

    const depthEvidence = (() => {
      const high = allProbeReadiness.filter(v => v >= 0.6);
      return high.length ? avg(high) : avg(allProbeReadiness);
    })();

    const claimed = domains.filter(d => d.score > 0);
    const claimedWeight = claimed.reduce((s, d) => s + d.score, 0) || 1;
    const domainMix = { avoid: 0, enable: 0, rebound: 0, readiness: 0 };
    claimed.forEach(d => {
      const w = d.score / claimedWeight;
      domainMix.avoid += w * (d.pct_avoid / 100);
      domainMix.enable += w * (d.pct_enable / 100);
      domainMix.rebound += w * (d.pct_rebound / 100);
      domainMix.readiness += w * (d.weighted_readiness / 100);
    });

    const areSelf = { avoid: [], enable: [], rebound: [] };
    ARE_ITEMS.forEach(item => {
      const key = `are_${item.key}`;
      const val = Number(state.areItems[key]);
      if (!Number.isFinite(val)) return;
      const dim = String(item.dimension || '').toLowerCase();
      if (areSelf[dim]) areSelf[dim].push(normLikert(val));
    });

    const rawAvoid = 0.5 * avg(taskReadinessByAre.avoid) + 0.3 * avg(areSelf.avoid) + 0.2 * domainMix.avoid;
    const rawEnable = 0.5 * avg(taskReadinessByAre.enable) + 0.3 * avg(areSelf.enable) + 0.2 * domainMix.enable;
    const rawRebound = 0.5 * avg(taskReadinessByAre.rebound) + 0.3 * avg(areSelf.rebound) + 0.2 * domainMix.rebound;

    let avoidShare = rawAvoid;
    let enableShare = rawEnable;
    let reboundShare = rawRebound;
    const rawSum = avoidShare + enableShare + reboundShare;
    if (rawSum <= 0.01) {
      avoidShare = domainMix.avoid;
      enableShare = domainMix.enable;
      reboundShare = domainMix.rebound;
    } else {
      avoidShare /= rawSum;
      enableShare /= rawSum;
      reboundShare /= rawSum;
    }

    const areVals = [avoidShare, enableShare, reboundShare].filter(v => v > 0);
    const areEntropy = -areVals.reduce((s, v) => s + v * Math.log2(v), 0);
    const areSpan = clamp(areEntropy / Math.log2(3), 0, 1);

    const aiReadinessRaw = allProbeReadiness.length ? avg(allProbeReadiness) : domainMix.readiness;
    const aiLeverage = clamp(
      0.5 * aiReadinessRaw + 0.25 * enableShare + 0.25 * normMix(state.aiMix),
      0, 1
    );
    const aiReadiness = clamp(
      0.65 * aiReadinessRaw + 0.2 * enableShare + 0.15 * integration,
      0, 1
    );

    const automationExposure = clamp(avoidShare * (0.55 + 0.45 * aiReadinessRaw), 0, 1);
    const creativityUpside = clamp(enableShare * (0.5 + 0.5 * aiReadinessRaw), 0, 1);

    let iScore = 0.34 * peak1
      + 0.19 * concentration
      + 0.19 * depthEvidence
      + 0.14 * judgment
      + 0.14 * (1 - automationExposure);

    let tScore = 0.24 * peak1
      + 0.17 * breadth
      + 0.14 * adjacentBreadth
      + 0.14 * translation
      + 0.12 * enableShare
      + 0.10 * aiLeverage
      + 0.09 * depthEvidence;

    let mScore = 0.16 * peak1
      + 0.16 * peak2
      + 0.10 * peak3
      + 0.22 * integration
      + 0.13 * areSpan
      + 0.11 * enableShare
      + 0.07 * breadth
      + 0.05 * translation;

    if (peak2 < 0.35) mScore *= 0.84;
    if (peak3 < 0.25) mScore *= 0.90;
    if (peak1 < 0.42) tScore *= 0.90;

    const I = pct01(iScore);
    const T = pct01(tScore);
    const M = pct01(mScore);
    const topShapes = [
      { key: 'I', value: I },
      { key: 'T', value: T },
      { key: 'M', value: M }
    ].sort((a, b) => b.value - a.value);

    let stage = 'Explorer';
    if (peak1 >= 0.32) {
      if (topShapes[0].key === 'I') {
        stage = depthEvidence >= 0.58 ? 'Strong I' : 'Emerging I';
      } else if (topShapes[0].key === 'T') {
        stage = breadth >= 0.45 && translation >= 0.5 ? 'Strong T' : 'Emerging T';
      } else if (topShapes[0].key === 'M') {
        stage = peak2 >= 0.42 && integration >= 0.5 ? 'Strong M' : 'Emerging M';
      }
    }

    const lean = topShapes[1].value >= topShapes[0].value - 8 ? topShapes[1].key : null;

    return {
      I, T, M, stage,
      leadShape: topShapes[0].key,
      lean,
      domains,
      peak1, peak2, peak3,
      concentration,
      breadth,
      adjacentBreadth,
      judgment,
      translation,
      integration,
      breadthSignal,
      depthEvidence,
      aiLeverage,
      aiReadiness: pct01(aiReadiness),
      avoidShare: pct01(avoidShare),
      enableShare: pct01(enableShare),
      reboundShare: pct01(reboundShare),
      areSpan: pct01(areSpan),
      automationExposure: pct01(automationExposure),
      creativityUpside: pct01(creativityUpside)
    };
  }

  function buildRecommendations(metrics) {
    const goal = state.goal;
    const core = metrics.domains[0]?.name || 'your core domain';
    const second = metrics.domains[1]?.name || 'an adjacent domain';
    const cards = [];

    if (goal === 'goal_depth') {
      cards.push({
        title: `Deepen ${core} where judgment stays scarce`,
        body: 'Prioritize decisions with downside risk and ambiguous evidence. Keep a short audit trail of AI misses you catch.'
      });
      cards.push({
        title: 'Harden the quality-control loop',
        body: metrics.automationExposure > 40
          ? 'Your Avoid exposure is high. Move from execution tasks toward sign-off and exception handling.'
          : 'Your automation exposure is moderate. Keep validating outputs on edge cases to preserve depth advantage.'
      });
      cards.push({
        title: 'Build role-defining artifacts',
        body: 'Publish playbooks, checklists, and review standards that only a deep practitioner can write.'
      });
    } else if (goal === 'goal_breadth') {
      cards.push({
        title: `Use ${core} as anchor, expand into ${second}`,
        body: 'Take one cross-domain project where your core skill remains critical but adjacent fluency is required.'
      });
      cards.push({
        title: 'Translate across audiences',
        body: metrics.translation < 50
          ? 'Translation is your bottleneck. Practice concise briefs for non-specialists each week.'
          : 'Translation is a strength. Use it to bridge technical and operational stakeholders.'
      });
      cards.push({
        title: 'Bias toward Enable work',
        body: 'Prioritize assignments where AI expands capability, not just speed. That compounds breadth with less substitution risk.'
      });
    } else if (goal === 'goal_second_spike') {
      cards.push({
        title: 'Pick one second domain and commit',
        body: 'A second spike requires repeated ownership, not occasional support. Choose one domain and stay with it for a full cycle.'
      });
      cards.push({
        title: 'Earn independent outcomes',
        body: 'Set a milestone where you can own delivery in the second domain without hand-holding from the primary specialist.'
      });
      cards.push({
        title: 'Use AI for ramp-up, not authority',
        body: 'Let AI shorten onboarding, but verify with direct task performance and external feedback.'
      });
    } else if (goal === 'goal_integrator') {
      cards.push({
        title: `Own the seam between ${core} and ${second}`,
        body: 'Pick workflows where misalignment between domains causes delays, and become the person who resolves those constraints.'
      });
      cards.push({
        title: 'Increase ARE span by design',
        body: metrics.areSpan < 45
          ? 'Your ARE span is narrow. Intentionally combine efficiency workflows with creative-enable workflows.'
          : 'Your ARE span is already broad. Convert that into explicit operating models for mixed teams.'
      });
      cards.push({
        title: 'Codify cross-domain decision rules',
        body: 'Document trade-off rules, escalation triggers, and quality bars that remain stable across tools and model changes.'
      });
    } else {
      cards.push({
        title: 'Start with one defensible domain',
        body: 'Build enough depth that your judgment is trusted before chasing broad range.'
      });
      cards.push({
        title: 'Answer more task probes over time',
        body: 'Task-level evidence stabilizes shape interpretation more than self-description alone.'
      });
      cards.push({
        title: 'Track Avoid/Enable/Rebound shifts',
        body: 'Repeat the assessment quarterly and compare whether your work is becoming more substitutable or more enabling.'
      });
    }

    return cards.slice(0, 3);
  }

  function occupationMatches(metrics) {
    const scoredDomains = metrics.domains.filter(d => d.score > 0);
    const total = scoredDomains.reduce((s, d) => s + d.score, 0) || 1;
    const userShare = {};
    scoredDomains.forEach(d => {
      userShare[d.name] = d.score / total;
    });

    const userTop = scoredDomains.slice(0, 8).map(d => d.name);
    const aiReadinessNorm = metrics.aiReadiness / 100;

    const matches = OCCUPATIONS.map(occ => {
      const occMap = {};
      (occ.top_domains || []).forEach(d => { occMap[d.name] = Number(d.share || 0); });
      const keys = new Set([...Object.keys(occMap), ...userTop]);
      if (!keys.size) return null;

      let diff = 0;
      keys.forEach(k => {
        diff += Math.abs((userShare[k] || 0) - (occMap[k] || 0));
      });
      diff /= keys.size;

      const readinessDiff = Math.abs(aiReadinessNorm - (Number(occ.readiness || 0) / 100));
      const score = Math.round(clamp(0.8 * (1 - diff) + 0.2 * (1 - readinessDiff), 0, 1) * 100);
      return {
        code: occ.code,
        title: occ.title,
        bucket: occ.bucket,
        dominant_domain: occ.dominant_domain,
        score
      };
    }).filter(Boolean);

    matches.sort((a, b) => b.score - a.score);
    return matches.slice(0, 8);
  }

  function renderResults(metrics) {
    qs('#resultsEmpty')?.classList.add('hidden');
    qs('#resultsContent')?.classList.remove('hidden');

    qs('#scoreI').textContent = metrics.I;
    qs('#scoreT').textContent = metrics.T;
    qs('#scoreM').textContent = metrics.M;
    qs('#meterI').style.width = `${metrics.I}%`;
    qs('#meterT').style.width = `${metrics.T}%`;
    qs('#meterM').style.width = `${metrics.M}%`;

    qs('#judgmentValue').textContent = pct01(metrics.judgment);
    qs('#breadthValue').textContent = pct01(metrics.breadth);
    qs('#integrationValue').textContent = pct01(metrics.integration);
    qs('#aiValue').textContent = metrics.aiReadiness;
    qs('#areSpanValue').textContent = metrics.areSpan;

    const shapeLine = metrics.lean ? `${metrics.leadShape} leaning ${metrics.lean}` : metrics.leadShape;
    qs('#summaryBox').innerHTML = `<strong>${escapeHtml(metrics.stage)} profile.</strong>
      Current shape: <strong>${escapeHtml(shapeLine)}</strong>.
      Top domains: <strong>${escapeHtml(metrics.domains[0]?.name || '?')}</strong>,
      <strong>${escapeHtml(metrics.domains[1]?.name || '?')}</strong>,
      <strong>${escapeHtml(metrics.domains[2]?.name || '?')}</strong>.`;

    qs('#areBarAvoid').style.width = `${metrics.avoidShare}%`;
    qs('#areBarEnable').style.width = `${metrics.enableShare}%`;
    qs('#areBarRebound').style.width = `${metrics.reboundShare}%`;
    qs('#areLegend').innerHTML = `
      Avoid <strong>${metrics.avoidShare}%</strong> |
      Enable <strong>${metrics.enableShare}%</strong> |
      Rebound <strong>${metrics.reboundShare}%</strong> |
      Automation Exposure <strong>${metrics.automationExposure}%</strong> |
      Creativity Upside <strong>${metrics.creativityUpside}%</strong>
    `;

    const heavyProbes = state.selectedProbes.filter(p => p.domainTier === 1).length;
    const lightProbes = state.selectedProbes.length - heavyProbes;
    const heavyActual = state.selectedProbes.length ? pct01(heavyProbes / state.selectedProbes.length) : 0;
    const heavyTarget = pct01(getHeavyTargetShare());
    qs('#coverageBox').textContent = `Probe coverage mix: ${heavyProbes} heavy / ${lightProbes} light (${heavyActual}% heavy, target ${heavyTarget}% heavy).`;

    qs('#domainResults').innerHTML = metrics.domains
      .filter(d => d.score > 0)
      .slice(0, 10)
      .map(d => {
        const pct = pct01(d.score);
        return `<div class="domain-row">
          <div>${escapeHtml(d.name)}</div>
          <div class="domain-bar"><div style="width:${pct}%"></div></div>
          <div style="text-align:right; font-weight:650;">${pct}</div>
        </div>`;
      }).join('');

    qs('#occupationMatches').innerHTML = occupationMatches(metrics).map(m => {
      const bucketClass = m.bucket === 'heavy' ? 'tag-heavy' : 'tag-light';
      return `<div class="occ-row">
        <div>
          <div style="font-weight:650; font-size:0.9rem;">${escapeHtml(m.title)}</div>
          <div class="inline-meta" style="margin:2px 0 0;">
            ${escapeHtml(m.code)} | ${escapeHtml(m.dominant_domain)} |
            <span class="tag ${bucketClass}">${escapeHtml(m.bucket)}</span>
          </div>
        </div>
        <div class="occ-score">${m.score}%</div>
      </div>`;
    }).join('');

    qs('#recommendationGrid').innerHTML = buildRecommendations(metrics).map(card => `
      <div class="rec-card">
        <div style="font-weight:680; margin-bottom:4px;">${escapeHtml(card.title)}</div>
        <div style="color:var(--muted); font-size:0.84rem;">${escapeHtml(card.body)}</div>
      </div>
    `).join('');

    qs('#results')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ---------------------------------------------------------------------------
  // Interaction
  // ---------------------------------------------------------------------------

  function handleRadioChange(target) {
    const name = target.name;
    const value = Number(target.value);
    if (!name) return;

    if (name.startsWith('rel_')) {
      const domain = name.slice(4);
      state.domainRelevance[domain] = value;
      renderDomainList();
      renderTaskProbes();
    } else if (name === 'ai_mix') {
      state.aiMix = value;
      renderTaskProbes();
    } else if (name.startsWith('probe_')) {
      state.taskProbes[name] = value;
    } else if (name.startsWith('are_')) {
      state.areItems[name] = value;
    } else if (name.startsWith('s_') || name.startsWith('wa_')) {
      state.skills[name] = value;
    } else if (name === 'goal') {
      state.goal = target.value;
    }

    saveLocal();
    updateProgress();
  }

  function handleClick(target) {
    const occCard = target.closest('[data-occ-code]');
    if (occCard) {
      const code = occCard.getAttribute('data-occ-code');
      if (code) {
        const hadFewDomains = Object.keys(state.domainRelevance).length < MIN_DOMAIN_ANSWERS;
        state.occupationCode = code;
        if (hadFewDomains) seedDomainsFromOccupation(code);
        renderOccupationList();
        renderDomainList();
        renderTaskProbes();
        saveLocal();
        updateProgress();
      }
      return;
    }

    const filterBtn = target.closest('.pill-btn[data-filter]');
    if (filterBtn) {
      occView.filter = filterBtn.dataset.filter || 'all';
      renderOccupationList();
      syncUiSelections();
      return;
    }

    if (target.id === 'toggleOccModeBtn') {
      occView.mode = occView.mode === 'archetype' ? 'full' : 'archetype';
      renderOccupationList();
      return;
    }

    if (target.id === 'showAllDomainsBtn') {
      state.showAllDomains = !state.showAllDomains;
      renderDomainList();
      saveLocal();
      return;
    }
  }

  function fillDemo() {
    const demoOcc = OCC_ARCHETYPES.find(o => o.bucket === 'heavy') || OCCUPATIONS[0] || null;
    state = {
      occupationCode: demoOcc ? demoOcc.code : null,
      aiMix: 4,
      domainRelevance: {},
      selectedProbes: [],
      taskProbes: {},
      areItems: {},
      skills: {},
      goal: 'goal_breadth',
      showAllDomains: false
    };

    if (state.occupationCode) seedDomainsFromOccupation(state.occupationCode);
    renderAll();

    state.selectedProbes.forEach(p => {
      const dim = String(p.are || '').toLowerCase();
      if (dim === 'avoid') state.taskProbes[p.key] = 3;
      else if (dim === 'rebound') state.taskProbes[p.key] = 4;
      else state.taskProbes[p.key] = 4;
    });

    ARE_ITEMS.forEach(item => {
      const key = `are_${item.key}`;
      const dim = String(item.dimension || '').toLowerCase();
      if (dim === 'avoid') state.areItems[key] = 3;
      else if (dim === 'rebound') state.areItems[key] = 4;
      else state.areItems[key] = 4;
    });

    SKILL_ITEMS.forEach(item => {
      if (item.signal === 'integration') state.skills[item.key] = 4;
      else if (item.signal === 'judgment') state.skills[item.key] = 4;
      else if (item.signal === 'translation') state.skills[item.key] = 3;
      else state.skills[item.key] = 4;
    });

    renderAll();
    saveLocal();
    updateProgress();
  }

  function resetAll() {
    state = {
      occupationCode: null,
      aiMix: 3,
      domainRelevance: {},
      selectedProbes: [],
      taskProbes: {},
      areItems: {},
      skills: {},
      goal: null,
      showAllDomains: false
    };
    localStorage.removeItem(STORAGE_KEY);
    hideValidation();
    renderAll();
    qs('#resultsEmpty')?.classList.remove('hidden');
    qs('#resultsContent')?.classList.add('hidden');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  // ---------------------------------------------------------------------------
  // Init
  // ---------------------------------------------------------------------------

  function init() {
    loadLocal();
    if (state.occupationCode && Object.keys(state.domainRelevance).length < MIN_DOMAIN_ANSWERS) {
      seedDomainsFromOccupation(state.occupationCode);
    }

    const search = qs('#occSearch');
    if (search) {
      search.value = occView.search;
      search.addEventListener('input', () => {
        occView.search = search.value || '';
        renderOccupationList();
      });
    }

    document.body.addEventListener('change', (e) => {
      const target = e.target;
      if (!(target instanceof HTMLInputElement) || target.type !== 'radio') return;
      handleRadioChange(target);
    });

    document.body.addEventListener('click', (e) => {
      handleClick(e.target);
    });

    qs('#analyzeBtn')?.addEventListener('click', () => {
      const error = validateForAnalyze();
      if (error) {
        showValidation(error);
        return;
      }
      hideValidation();
      const metrics = computeMetrics();
      renderResults(metrics);
      saveLocal();
    });

    qs('#fillDemoBtn')?.addEventListener('click', fillDemo);
    qs('#resetBtn')?.addEventListener('click', resetAll);

    renderAll();
  }

  window.ITM_V3 = {
    computeMetrics,
    selectProbes,
    getRecommendedDomains,
    state
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
