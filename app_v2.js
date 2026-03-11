// ITM Profiler v2 — Adaptive assessment engine with ARE-informed scoring
// Requires: itm_v2_bundle.js (sets window.ITM_V2_DATA)

(function () {
  'use strict';

  // ---------------------------------------------------------------------------
  // Data access
  // ---------------------------------------------------------------------------

  const DATA = window.ITM_V2_DATA || { domains: {}, tasks: {}, adjacency: {} };
  const DATA_LOADED = !!(window.ITM_V2_DATA && Object.keys(window.ITM_V2_DATA.domains || {}).length > 0);
  const DOMAINS = DATA.domains;
  const TASK_BANK = DATA.tasks;
  const ADJACENCY = DATA.adjacency;

  // O*NET bundled data (for occupation matching, loaded separately)
  const ONET_DATA = window.ONET_DATA || null;

  const DOMAIN_NAMES = Object.keys(DOMAINS).sort((a, b) => {
    // Tier 1 first, then alphabetical
    const ta = DOMAINS[a].tier, tb = DOMAINS[b].tier;
    if (ta !== tb) return ta - tb;
    return a.localeCompare(b);
  });

  const TIER1_DOMAINS = DOMAIN_NAMES.filter(d => DOMAINS[d].tier === 1);
  const TIER2_DOMAINS = DOMAIN_NAMES.filter(d => DOMAINS[d].tier === 2);

  // ---------------------------------------------------------------------------
  // Assessment tiers — question budgets
  // ---------------------------------------------------------------------------

  const TIERS = {
    quick: {
      label: 'Quick Assessment',
      time: '~10 minutes',
      maxProbes: 10,       // max task-level probes
      probesPerT1: 2,      // probes per claimed Tier 1 domain
      probesPerT2: 1,      // probes per claimed Tier 2 domain (only if Core)
      skillItems: 6,       // cross-cutting skill items
      includeAIItems: false,
      includeAREItems: false,
    },
    standard: {
      label: 'Standard Assessment',
      time: '~20 minutes',
      maxProbes: 30,
      probesPerT1: 3,
      probesPerT2: 2,
      skillItems: 14,
      includeAIItems: true,
      includeAREItems: true,
    },
    comprehensive: {
      label: 'Comprehensive Assessment',
      time: '~30 minutes',
      maxProbes: 60,
      probesPerT1: 5,
      probesPerT2: 3,
      skillItems: 14,
      includeAIItems: true,
      includeAREItems: true,
    },
  };

  // ---------------------------------------------------------------------------
  // Cross-cutting skill items (unchanged from v1 concept, reduced for quick)
  // ---------------------------------------------------------------------------

  const SKILL_ITEMS_FULL = [
    { key: 's_critical',     name: 'Critical Thinking',               signal: 'judgment',     desc: 'Questioning claims, comparing options, and testing assumptions.' },
    { key: 's_complex',      name: 'Complex Problem Solving',         signal: 'integration',  desc: 'Working through hard problems with multiple constraints.' },
    { key: 's_active',       name: 'Active Learning',                 signal: 'breadth',      desc: 'Quickly learning new areas, tools, and methods.' },
    { key: 's_systems',      name: 'Systems Analysis',                signal: 'integration',  desc: 'Seeing how parts connect and where trade-offs will land.' },
    { key: 's_judgment',     name: 'Judgment and Decision Making',    signal: 'judgment',     desc: 'Choosing between options when consequences matter.' },
    { key: 's_coordination', name: 'Coordination',                    signal: 'translation',  desc: 'Lining up work across people, teams, and dependencies.' },
    { key: 's_speaking',     name: 'Speaking',                        signal: 'translation',  desc: 'Explaining ideas clearly, especially to people with different backgrounds.' },
    { key: 's_writing',      name: 'Writing',                         signal: 'translation',  desc: 'Turning complexity into precise, useful language.' },
    { key: 'wa_data',        name: 'Analyzing Data or Information',   signal: 'judgment',     desc: 'Working with evidence, metrics, patterns, and signals.' },
    { key: 'wa_decisions',   name: 'Making Decisions and Solving Problems', signal: 'judgment', desc: 'Making real calls instead of only offering first-pass ideas.' },
    { key: 'wa_strategy',    name: 'Developing Objectives and Strategies', signal: 'integration', desc: 'Shaping direction, not just executing tasks.' },
    { key: 'wa_creative',    name: 'Thinking Creatively',             signal: 'breadth',      desc: 'Generating new approaches, combinations, and solutions.' },
    { key: 'wa_external',    name: 'Communicating Outside Org',       signal: 'translation',  desc: 'Operating across boundaries, stakeholders, and outside partners.' },
    { key: 'wa_coach',       name: 'Coaching and Developing Others',  signal: 'translation',  desc: 'Helping others level up and spreading knowledge.' },
  ];

  // Quick tier uses 6 items: 2 judgment, 2 translation, 2 integration
  const SKILL_ITEMS_QUICK = [
    SKILL_ITEMS_FULL[0],  // Critical Thinking (judgment)
    SKILL_ITEMS_FULL[4],  // Judgment and Decision Making (judgment)
    SKILL_ITEMS_FULL[6],  // Speaking (translation)
    SKILL_ITEMS_FULL[7],  // Writing (translation)
    SKILL_ITEMS_FULL[3],  // Systems Analysis (integration)
    SKILL_ITEMS_FULL[1],  // Complex Problem Solving (integration)
  ];

  // AI collaboration items (standard + comprehensive only)
  const AI_ITEMS = [
    { key: 'ai_first',    name: 'I use AI for fast first passes, not final answers.',            desc: 'AI helps with speed, but I keep the judgment layer.' },
    { key: 'ai_adjacent', name: 'I use AI to explore adjacent domains faster.',                   desc: 'This usually strengthens T-shape development.' },
    { key: 'ai_bridge',   name: 'I use AI to connect information across domains or workflows.',   desc: 'This is where AI starts to amplify M-shape behavior.' },
    { key: 'ai_quality',  name: 'When I use AI, I usually make significant changes to the output.', desc: 'Measures whether you maintain judgment over AI-generated work.' },
    { key: 'ai_range',    name: 'AI has expanded the range of domains I can contribute to.',      desc: 'Captures whether AI is broadening your effective skill set.' },
    { key: 'ai_speed',    name: 'I rely on AI primarily for speed, not for doing work I couldn\'t do at all.', desc: 'Discriminates efficiency (Avoid) from capability expansion (Enable) usage.' },
  ];

  // ARE awareness items (standard + comprehensive only)
  const ARE_ITEMS = [
    { key: 'are_replace',  name: 'AI is mostly replacing effort in my core work, not creating new possibilities.', desc: 'High agreement = Avoid pattern.' },
    { key: 'are_expand',   name: 'AI has let me take on work I couldn\'t have done before.',                       desc: 'High agreement = Enable pattern.' },
    { key: 'are_volume',   name: 'AI has increased the volume of work I can handle.',                              desc: 'High agreement = Rebound pattern.' },
    { key: 'are_judgment', name: 'AI outputs in my field still need heavy expert review.',                         desc: 'High agreement = depth still matters, low automation risk.' },
  ];

  // Growth direction options
  const GOALS = [
    { key: 'goal_depth',        title: 'Deepen my core',           desc: 'Strengthen one well so my judgment is more defensible.' },
    { key: 'goal_breadth',      title: 'Broaden around my core',   desc: 'Keep one main well, but add more working range across nearby areas.' },
    { key: 'goal_second_spike', title: 'Build a second deep spike', desc: 'Move toward a real M by building another serious area of competence.' },
    { key: 'goal_integrator',   title: 'Become more of an integrator', desc: 'Own the seams between domains, teams, and systems.' },
  ];

  // ---------------------------------------------------------------------------
  // Domain relevance levels
  // ---------------------------------------------------------------------------

  const RELEVANCE_LEVELS = [
    { value: 0, label: 'Not relevant',   short: 'None' },
    { value: 1, label: 'Some familiarity', short: 'Familiar' },
    { value: 2, label: 'Regular work',    short: 'Regular' },
    { value: 3, label: 'Core expertise',  short: 'Core' },
  ];

  // ---------------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------------

  const STORAGE_KEY = 'itm_v2_profile';
  let currentTier = 'quick';
  let state = {
    domainRelevance: {},  // domain name -> 0-3
    taskProbes: {},       // task key -> 1-5
    skills: {},           // skill key -> 1-5
    aiItems: {},          // ai key -> 1-5
    areItems: {},         // are key -> 1-5
    goal: null,
    selectedProbes: [],   // which tasks were selected for this user
  };

  // ---------------------------------------------------------------------------
  // Utilities
  // ---------------------------------------------------------------------------

  function qs(sel, parent) { return (parent || document).querySelector(sel); }
  function qsa(sel, parent) { return Array.from((parent || document).querySelectorAll(sel)); }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
  function avg(arr) {
    const valid = arr.filter(v => typeof v === 'number' && !Number.isNaN(v));
    return valid.length ? valid.reduce((a, b) => a + b, 0) / valid.length : 0;
  }
  function normalize5(v) { return clamp((Number(v) - 1) / 4, 0, 1); }
  function pct01(v) { return Math.round(clamp(v, 0, 1) * 100); }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  // ---------------------------------------------------------------------------
  // Adaptive probe selection
  // ---------------------------------------------------------------------------

  function selectProbes(domainRelevance, tier) {
    const config = TIERS[tier];
    const probes = [];
    const claimed = [];

    // Sort claimed domains: Tier 1 first, then by relevance desc
    for (const [name, level] of Object.entries(domainRelevance)) {
      if (level >= 2) { // Regular or Core
        claimed.push({ name, level, tier: DOMAINS[name]?.tier || 2 });
      }
    }
    claimed.sort((a, b) => {
      if (a.tier !== b.tier) return a.tier - b.tier;
      return b.level - a.level;
    });

    let budget = config.maxProbes;

    for (const domain of claimed) {
      if (budget <= 0) break;
      const tasks = TASK_BANK[domain.name] || [];
      if (!tasks.length) continue;

      const isTier1 = domain.tier === 1;
      let n = isTier1 ? config.probesPerT1 : config.probesPerT2;

      // Tier 2 only gets probes at Core level in quick mode
      if (tier === 'quick' && !isTier1 && domain.level < 3) continue;

      n = Math.min(n, budget, tasks.length);

      // Select n tasks: prioritize ARE diversity
      const selected = [];
      const aresSeen = new Set();
      // First pass: one per ARE
      for (const t of tasks) {
        if (selected.length >= n) break;
        if (!aresSeen.has(t.are)) {
          aresSeen.add(t.are);
          selected.push(t);
        }
      }
      // Second pass: fill remaining
      for (const t of tasks) {
        if (selected.length >= n) break;
        if (!selected.includes(t)) selected.push(t);
      }

      for (const t of selected) {
        probes.push({
          domain: domain.name,
          task: t.task,
          are: t.are,
          ai_autonomy: t.ai_autonomy,
          key: `probe_${domain.name.replace(/\W+/g, '_').substring(0, 20)}_${selected.indexOf(t)}`,
        });
        budget--;
      }
    }

    return probes;
  }

  // ---------------------------------------------------------------------------
  // Scoring engine
  // ---------------------------------------------------------------------------

  function computeMetrics() {
    const answers = state;

    // 1. Domain scores (0-1 from relevance 0-3)
    const domainScores = [];
    for (const name of DOMAIN_NAMES) {
      const level = answers.domainRelevance[name] || 0;
      const score = level / 3; // 0, 0.33, 0.67, 1.0
      const profile = DOMAINS[name] || {};
      domainScores.push({
        name,
        score,
        level,
        tier: profile.tier || 2,
        is_desk: profile.is_desk || false,
        pct_avoid: profile.pct_avoid || 0,
        pct_enable: profile.pct_enable || 0,
        pct_rebound: profile.pct_rebound || 0,
        weighted_readiness: profile.weighted_readiness || 0,
      });
    }
    domainScores.sort((a, b) => b.score - a.score);

    // Refine domain scores with task probe data
    const probeByDomain = {};
    for (const probe of answers.selectedProbes) {
      if (!probeByDomain[probe.domain]) probeByDomain[probe.domain] = [];
      const val = answers.taskProbes[probe.key];
      if (val !== undefined) probeByDomain[probe.domain].push(normalize5(val));
    }
    for (const ds of domainScores) {
      const probeScores = probeByDomain[ds.name];
      if (probeScores && probeScores.length > 0) {
        // Blend: 40% domain-level relevance + 60% task-level depth
        const taskAvg = avg(probeScores);
        ds.score = 0.4 * ds.score + 0.6 * taskAvg;
      }
    }
    domainScores.sort((a, b) => b.score - a.score);

    const values = domainScores.map(d => d.score);
    const total = values.reduce((s, v) => s + v, 0) || 1;
    const shares = values.map(v => v / total);
    const hhi = shares.reduce((s, v) => s + v * v, 0);
    const hMin = 1 / values.length;
    const concentration = clamp((hhi - hMin) / (1 - hMin), 0, 1);

    const peak1 = domainScores[0]?.score || 0;
    const peak2 = domainScores[1]?.score || 0;
    const peak3 = domainScores[2]?.score || 0;

    const breadthCount = values.filter(v => v >= 0.4).length;
    const breadth = clamp(breadthCount / 5, 0, 1);

    // 2. Skill metrics
    const skillAnswers = answers.skills;
    const getSkillSignal = (signal) => {
      const items = SKILL_ITEMS_FULL.filter(s => s.signal === signal);
      const vals = items.map(s => skillAnswers[s.key]).filter(v => v !== undefined).map(normalize5);
      return vals.length ? avg(vals) : 0.5;
    };

    const judgment = getSkillSignal('judgment');
    const translation = getSkillSignal('translation');
    const integration = getSkillSignal('integration');
    const breadthSignal = getSkillSignal('breadth');

    // 3. Depth evidence from task probes
    const allProbeScores = Object.values(answers.taskProbes).filter(v => v !== undefined).map(normalize5);
    const depthEvidence = allProbeScores.length ? avg(allProbeScores.filter(v => v >= 0.6)) || 0 : 0;

    // 4. AI leverage (from self-report if available and tier includes it, else from domain readiness)
    let aiLeverage;
    const tierConfig = TIERS[currentTier];
    const aiVals = tierConfig.includeAIItems
      ? Object.values(answers.aiItems).filter(v => v !== undefined).map(normalize5)
      : [];
    if (aiVals.length >= 3) {
      aiLeverage = avg(aiVals);
    } else {
      // Infer from domain readiness of claimed domains
      const claimedDomains = domainScores.filter(d => d.level >= 2);
      if (claimedDomains.length) {
        aiLeverage = avg(claimedDomains.map(d => d.weighted_readiness / 100));
      } else {
        aiLeverage = 0.3;
      }
    }

    // 5. ARE portfolio — weighted by user's domain scores
    const claimedWithScore = domainScores.filter(d => d.score > 0);
    const totalWeight = claimedWithScore.reduce((s, d) => s + d.score, 0) || 1;

    let avoidShare = 0, enableShare = 0, reboundShare = 0;
    let aiReadiness = 0;
    for (const d of claimedWithScore) {
      const w = d.score / totalWeight;
      avoidShare += w * (d.pct_avoid / 100);
      enableShare += w * (d.pct_enable / 100);
      reboundShare += w * (d.pct_rebound / 100);
      aiReadiness += w * (d.weighted_readiness / 100);
    }

    // ARE span (entropy) — how diverse is the user's ARE portfolio?
    const areVals = [avoidShare, enableShare, reboundShare].filter(v => v > 0);
    const areEntropy = -areVals.reduce((s, v) => s + v * Math.log2(v), 0);
    const maxEntropy = Math.log2(3);
    const areSpan = areEntropy / maxEntropy; // 0 = pure one category, 1 = perfectly balanced

    // Automation exposure: work in high-readiness + Avoid domains
    const automationExposure = claimedWithScore.reduce((s, d) => {
      if (d.pct_avoid > 50 && d.weighted_readiness > 40) {
        return s + (d.score / totalWeight) * (d.weighted_readiness / 100);
      }
      return s;
    }, 0);

    // Creativity upside: work in high-Enable domains
    const creativityUpside = claimedWithScore.reduce((s, d) => {
      if (d.pct_enable > 40) {
        return s + (d.score / totalWeight) * (d.weighted_readiness / 100);
      }
      return s;
    }, 0);

    // Peak domain ARE profile
    const peakDomain = domainScores[0] || {};
    const peakAvoidRatio = (peakDomain.pct_avoid || 0) / 100;

    // 6. Shape indices

    // I index — depth specialist
    let iScore = 0.35 * peak1
              + 0.20 * concentration
              + 0.15 * depthEvidence
              + 0.15 * judgment
              + 0.15 * (1 - clamp(automationExposure * 2, 0, 1));

    // T index — breadth translator
    let tScore = 0.25 * peak1
              + 0.18 * breadth
              + 0.15 * translation
              + 0.12 * enableShare
              + 0.12 * areSpan
              + 0.10 * depthEvidence
              + 0.08 * aiReadiness;

    // M index — multi-well integrator
    let mScore = 0.15 * peak1
              + 0.15 * peak2
              + 0.10 * peak3
              + 0.20 * integration
              + 0.15 * areSpan
              + 0.10 * enableShare
              + 0.10 * aiReadiness
              + 0.05 * breadth;

    // Penalties
    if (peak2 < 0.35) mScore *= 0.82;
    if (peak3 < 0.25) mScore *= 0.9;
    if (peak1 < 0.45) tScore *= 0.88;

    const I = pct01(iScore);
    const T = pct01(tScore);
    const M = pct01(mScore);

    const scoreArray = [
      { key: 'I', value: I },
      { key: 'T', value: T },
      { key: 'M', value: M },
    ].sort((a, b) => b.value - a.value);

    // Stage labels
    let stage = 'Explorer';
    if (peak1 >= 0.35) {
      if (scoreArray[0].key === 'I') {
        stage = depthEvidence >= 0.55 ? 'Strong I' : 'Emerging I';
      } else if (scoreArray[0].key === 'T') {
        stage = breadth >= 0.4 && translation >= 0.5 ? 'Strong T' : 'Emerging T';
      } else if (scoreArray[0].key === 'M') {
        stage = peak2 >= 0.45 && integration >= 0.5 ? 'Strong M' : 'Emerging M';
      }
    }

    const lean = scoreArray[1].value >= scoreArray[0].value - 8 ? scoreArray[1].key : null;

    return {
      I, T, M,
      stage,
      leadShape: scoreArray[0].key,
      lean,
      topShapes: scoreArray,
      domains: domainScores,
      peak1, peak2, peak3,
      concentration,
      breadth,
      judgment,
      translation,
      integration,
      aiLeverage,
      depthEvidence,
      aiReadiness: pct01(aiReadiness),
      avoidShare: pct01(avoidShare),
      enableShare: pct01(enableShare),
      reboundShare: pct01(reboundShare),
      areSpan: pct01(areSpan),
      automationExposure: pct01(automationExposure),
      creativityUpside: pct01(creativityUpside),
    };
  }

  // ---------------------------------------------------------------------------
  // Recommendations (ARE-informed)
  // ---------------------------------------------------------------------------

  function buildRecommendations(metrics) {
    const goal = state.goal;
    const primary = metrics.domains[0];
    const secondary = metrics.domains[1];
    const adj = ADJACENCY[primary?.name] || {};
    const similar = adj.similar || [];
    const cards = [];

    if (goal === 'goal_depth') {
      cards.push({
        title: `Double down on ${primary?.name || 'your core'}`,
        body: primary && primary.pct_avoid > 50
          ? `Your core domain is ${primary.name}, where ${primary.pct_avoid}% of tasks are in the Avoid zone. Deepening here means building judgment that stays above the automation line — focus on high-consequence decisions, not routine execution.`
          : `Your core domain is ${primary?.name || 'still forming'}. Deepen by owning outcomes where AI can\'t substitute for your judgment.`,
      });
      cards.push({
        title: 'Build your judgment loop',
        body: metrics.judgment < 0.55
          ? 'Your judgment score is lagging. Keep a short error log: what AI got wrong, what you missed, and what clues would have caught it earlier.'
          : 'Your judgment layer is solid. Push it by reviewing edge cases, red-teaming outputs, and teaching others how to catch mistakes.',
      });
      if (metrics.automationExposure > 30) {
        cards.push({
          title: 'Watch your automation exposure',
          body: `${metrics.automationExposure}% of your work is in high-readiness Avoid domains. This means AI is likely to handle more of it over time. Consider whether your depth is in the judgment layer (safe) or the execution layer (at risk).`,
        });
      }
    }

    if (goal === 'goal_breadth') {
      cards.push({
        title: `Keep ${primary?.name || 'your core'} as your anchor`,
        body: 'T-shape works best when one domain is real and defensible. Don\'t abandon your deepest well.',
      });
      const adjNames = similar.slice(0, 2);
      const exploreTitle = adjNames.length ? `Explore ${adjNames.join(' and ')}` : 'Explore adjacent domains';
      cards.push({
        title: exploreTitle,
        body: adjNames.length
          ? `These domains have similar ARE profiles to your core — they'll feel familiar but expand your range. Use AI to learn the vocabulary and decision patterns, then apply them in one real project.`
          : `Look for domains adjacent to ${primary?.name || 'your core'} where you can apply transferable skills. Start with one real project.`,
      });
      if (metrics.enableShare > 30) {
        cards.push({
          title: 'Your Enable zone is an asset',
          body: `${metrics.enableShare}% of your work is in Enable domains where AI creates new possibilities. Lean into this — it\'s where breadth compounds rather than gets automated.`,
        });
      } else {
        cards.push({
          title: 'Practice translation',
          body: metrics.translation < 0.55
            ? 'Your next bottleneck is translation. Write one-page explainers, turn specialist language into plain language.'
            : 'Your translation is already helping. Push into cross-functional work.',
        });
      }
    }

    if (goal === 'goal_second_spike') {
      const contrast = (ADJACENCY[primary?.name] || {}).contrasting || [];
      cards.push({
        title: 'Choose a second well strategically',
        body: `Your top domain is ${primary?.name || '?'}. The best second spike sits at an ARE boundary — consider ${secondary?.name || 'your next strongest'} or ${contrast[0] || 'a contrasting domain'} where the AI dynamics differ from your core.`,
      });
      cards.push({
        title: 'Earn proof, not vocabulary',
        body: 'A second spike becomes real only when you can own outcomes independently in that area. Aim for a project where others would trust you.',
      });
      cards.push({
        title: 'Use AI to bridge the ramp',
        body: 'Use AI to shorten onboarding, but test yourself on real tasks without relying on polished summaries. The danger is synthetic breadth without independent judgment.',
      });
    }

    if (goal === 'goal_integrator') {
      cards.push({
        title: 'Own a seam, not a title',
        body: `The fastest route to M-shape is to own a seam between ${primary?.name || '?'} and ${secondary?.name || '?'}. Pick a workflow where failure usually comes from misalignment between these domains.`,
      });
      if (metrics.areSpan > 50) {
        cards.push({
          title: 'Your ARE span is strong',
          body: `Your work spans Avoid, Enable, and Rebound zones (ARE span: ${metrics.areSpan}%). This is rare — you\'re naturally positioned to integrate across automation regimes. Lean into it.`,
        });
      } else {
        cards.push({
          title: 'Widen your ARE span',
          body: `Your work is concentrated in one ARE zone. To integrate effectively, seek projects that connect efficiency-constrained (Avoid) teams with creativity-unconstrained (Enable) teams.`,
        });
      }
      cards.push({
        title: 'Use AI like a bridge builder',
        body: 'Have AI compare frameworks, summarize what each team cares about, and map conflicts. Then do the last mile: priorities, trade-offs, and commitment.',
      });
    }

    if (!cards.length) {
      cards.push({
        title: 'Start with one real well',
        body: 'Pick one domain where you want to be trusted. Depth first usually makes every later move easier.',
      });
    }

    return cards.slice(0, 3);
  }

  function buildRiskNotices(metrics) {
    const notices = [];
    if (metrics.automationExposure > 40) {
      notices.push(`${metrics.automationExposure}% of your work is in high-readiness Avoid domains. AI is likely to handle more of this over time. Strengthen judgment or pivot toward Enable domains.`);
    }
    if (metrics.leadShape === 'M' && metrics.integration < 0.5) {
      notices.push('Your M score is rising, but integration is still light. Take on work that connects constraints across teams or domains.');
    }
    if (metrics.leadShape === 'I' && metrics.translation < 0.45) {
      notices.push('Your depth looks real, but translation is a bottleneck. Without a working horizontal bar, your expertise stays isolated.');
    }
    if (metrics.enableShare > 60 && metrics.depthEvidence < 0.4) {
      notices.push('You\'re in Enable territory but depth evidence is low. AI may be inflating your apparent range without real judgment underneath.');
    }
    return notices;
  }

  // ---------------------------------------------------------------------------
  // Rendering
  // ---------------------------------------------------------------------------

  function makeScale(name, currentValue, labels) {
    const words = labels || ['Low', 'Light', 'Regular', 'Strong', 'Core'];
    return `<div class="scale" role="radiogroup" aria-label="${name}">
      ${[1,2,3,4,5].map(n => `
        <label>
          <input type="radio" name="${escapeHtml(name)}" value="${n}" ${String(currentValue) === String(n) ? 'checked' : ''} />
          <span class="scale-number">${n}</span>
          <span class="scale-word">${words[n-1]}</span>
        </label>
      `).join('')}
    </div>`;
  }

  function renderDomainScan() {
    const container = qs('#domainScanList');
    if (!container) return;

    // Group by tier
    const html = [];
    html.push('<h3 class="section-label">AI-Active Domains</h3>');
    html.push('<p class="section-hint">These domains show significant AI usage in real-world data.</p>');

    for (const name of TIER1_DOMAINS) {
      html.push(renderDomainCard(name, DOMAINS[name]));
    }

    html.push('<h3 class="section-label" style="margin-top:2rem;">Other Domains</h3>');
    html.push('<p class="section-hint">Full coverage across all work types.</p>');

    for (const name of TIER2_DOMAINS) {
      html.push(renderDomainCard(name, DOMAINS[name]));
    }

    container.innerHTML = html.join('');
  }

  function renderDomainCard(name, profile) {
    const current = state.domainRelevance[name] || 0;
    const exampleTask = (TASK_BANK[name] || [])[0];
    const taskHint = exampleTask ? `<span class="task-hint">e.g. "${escapeHtml(exampleTask.task.substring(0, 80))}${exampleTask.task.length > 80 ? '...' : ''}"</span>` : '';

    return `<div class="domain-card" data-domain="${escapeHtml(name)}">
      <div class="domain-info">
        <div class="domain-name">${escapeHtml(name)}</div>
        <div class="domain-desc">${escapeHtml(profile.description || '')}</div>
        ${taskHint}
      </div>
      <div class="relevance-select">
        ${RELEVANCE_LEVELS.map(l => `
          <label class="rel-option ${current === l.value ? 'selected' : ''}">
            <input type="radio" name="rel_${escapeHtml(name)}" value="${l.value}" ${current === l.value ? 'checked' : ''} />
            <span>${escapeHtml(l.short)}</span>
          </label>
        `).join('')}
      </div>
    </div>`;
  }

  function renderTaskProbes() {
    const container = qs('#taskProbeList');
    if (!container) return;

    // Generate probes based on domain scan answers
    const probes = selectProbes(state.domainRelevance, currentTier);
    state.selectedProbes = probes;

    if (!probes.length) {
      container.innerHTML = '<p class="empty-note">Mark at least one domain as "Regular" or "Core" to see task-level questions.</p>';
      return;
    }

    // Group by domain
    const byDomain = {};
    for (const p of probes) {
      if (!byDomain[p.domain]) byDomain[p.domain] = [];
      byDomain[p.domain].push(p);
    }

    const html = [];
    for (const [domain, tasks] of Object.entries(byDomain)) {
      html.push(`<div class="probe-domain-group">
        <h4 class="probe-domain-label">${escapeHtml(domain)}</h4>`);

      for (const p of tasks) {
        const val = state.taskProbes[p.key] || '';
        const areTag = `<span class="are-tag are-${p.are.toLowerCase()}">${p.are}</span>`;
        html.push(`<div class="question probe-question">
          <div class="question-head">
            <div class="question-name">${escapeHtml(p.task)}</div>
            ${areTag}
          </div>
          <div class="question-desc">How much ownership and judgment do you have in this type of work?</div>
          ${makeScale(p.key, val, ['None', 'Aware', 'Do it', 'Own it', 'Expert'])}
        </div>`);
      }
      html.push('</div>');
    }

    container.innerHTML = html.join('');
  }

  function renderSkills() {
    const container = qs('#skillsList');
    if (!container) return;

    const items = currentTier === 'quick' ? SKILL_ITEMS_QUICK : SKILL_ITEMS_FULL;
    container.innerHTML = items.map(item => {
      const val = state.skills[item.key] || '';
      return `<div class="question">
        <div class="question-head">
          <div class="question-name">${escapeHtml(item.name)}</div>
          <div class="question-source">${escapeHtml(item.signal)}</div>
        </div>
        <div class="question-desc">${escapeHtml(item.desc)}</div>
        ${makeScale(item.key, val)}
      </div>`;
    }).join('');
  }

  function renderAIItems() {
    const container = qs('#aiItemsList');
    if (!container) return;
    const config = TIERS[currentTier];
    if (!config.includeAIItems) {
      container.innerHTML = '';
      return;
    }
    container.innerHTML = AI_ITEMS.map(item => {
      const val = state.aiItems[item.key] || '';
      return `<div class="question">
        <div class="question-head">
          <div class="question-name">${escapeHtml(item.name)}</div>
        </div>
        <div class="question-desc">${escapeHtml(item.desc)}</div>
        ${makeScale(item.key, val, ['Disagree', 'Slightly', 'Neutral', 'Agree', 'Strongly'])}
      </div>`;
    }).join('');
  }

  function renderAREItems() {
    const container = qs('#areItemsList');
    if (!container) return;
    const config = TIERS[currentTier];
    if (!config.includeAREItems) {
      container.innerHTML = '';
      return;
    }
    container.innerHTML = ARE_ITEMS.map(item => {
      const val = state.areItems[item.key] || '';
      return `<div class="question">
        <div class="question-head">
          <div class="question-name">${escapeHtml(item.name)}</div>
        </div>
        <div class="question-desc">${escapeHtml(item.desc)}</div>
        ${makeScale(item.key, val, ['Disagree', 'Slightly', 'Neutral', 'Agree', 'Strongly'])}
      </div>`;
    }).join('');
  }

  function renderGoals() {
    const container = qs('#goalOptions');
    if (!container) return;
    container.innerHTML = GOALS.map(g => `
      <div class="goal-card">
        <label tabindex="0" role="radio" aria-checked="${state.goal === g.key ? 'true' : 'false'}">
          <input type="radio" name="goal" value="${g.key}" ${state.goal === g.key ? 'checked' : ''} />
          <strong>${escapeHtml(g.title)}</strong>
          <span>${escapeHtml(g.desc)}</span>
        </label>
      </div>
    `).join('');
    // Keyboard: Enter/Space selects goal card
    container.querySelectorAll('label[role="radio"]').forEach(label => {
      label.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          const radio = label.querySelector('input[type="radio"]');
          if (radio) { radio.checked = true; radio.dispatchEvent(new Event('change', { bubbles: true })); }
        }
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Occupation matching (uses ONET_DATA if available)
  // ---------------------------------------------------------------------------

  function occupationMatches(metrics) {
    if (!ONET_DATA) return [];
    try {
      // Parse needed TSVs
      function parseTsv(text) {
        const lines = text.split('\n').filter(l => l.trim());
        if (lines.length < 2) return [];
        const headers = lines[0].split('\t');
        return lines.slice(1).map(line => {
          const vals = line.split('\t');
          const obj = {};
          headers.forEach((h, i) => { obj[h] = vals[i] || ''; });
          return obj;
        });
      }

      const occRows = parseTsv(ONET_DATA['Occupation Data.txt'] || '');
      if (!occRows.length) return [];

      const occTitleMap = new Map(occRows.map(r => [r['O*NET-SOC Code'], r['Title'] || r['O*NET-SOC Code']]));

      // Build user feature vector from domain relevance + skills
      const userMap = {};
      // Skills → map to O*NET element names
      const skillMapping = {
        s_critical: 'Critical Thinking', s_complex: 'Complex Problem Solving',
        s_active: 'Active Learning', s_systems: 'Systems Analysis',
        s_judgment: 'Judgment and Decision Making', s_coordination: 'Coordination',
        s_speaking: 'Speaking', s_writing: 'Writing',
      };
      for (const [key, name] of Object.entries(skillMapping)) {
        if (state.skills[key]) {
          userMap[`Skills.txt::${name}::IM`] = Number(state.skills[key]) / 5;
        }
      }
      const waMapping = {
        wa_data: 'Analyzing Data or Information',
        wa_decisions: 'Making Decisions and Solving Problems',
        wa_strategy: 'Developing Objectives and Strategies',
        wa_creative: 'Thinking Creatively',
        wa_external: 'Communicating with People Outside the Organization',
        wa_coach: 'Coaching and Developing Others',
      };
      for (const [key, name] of Object.entries(waMapping)) {
        if (state.skills[key]) {
          userMap[`Work Activities.txt::${name}::IM`] = Number(state.skills[key]) / 5;
        }
      }

      if (Object.keys(userMap).length < 4) return [];

      // Build occupation profiles from O*NET data
      const targetFiles = ['Skills.txt', 'Work Activities.txt'];
      const occProfiles = new Map();

      for (const fileName of targetFiles) {
        const rows = parseTsv(ONET_DATA[fileName] || '');
        for (const row of rows) {
          if (row['Scale ID'] !== 'IM') continue;
          const name = row['Element Name'];
          const code = row['O*NET-SOC Code'];
          const key = `${fileName}::${name}::IM`;
          if (!(key in userMap)) continue;
          const val = parseFloat(row['Data Value']);
          if (isNaN(val)) continue;
          // Standardize IM scale (1-5 → 0-1)
          const normed = clamp((val - 1) / 4, 0, 1);
          if (!occProfiles.has(code)) occProfiles.set(code, {});
          occProfiles.get(code)[key] = normed;
        }
      }

      const matches = [];
      for (const [code, features] of occProfiles.entries()) {
        const overlapKeys = Object.keys(userMap).filter(k => features[k] !== undefined);
        if (overlapKeys.length < 4) continue;
        const diffs = overlapKeys.map(k => (userMap[k] - features[k]) ** 2);
        const rmse = Math.sqrt(diffs.reduce((a, b) => a + b, 0) / diffs.length);
        const coverage = overlapKeys.length / Object.keys(userMap).length;
        const score = Math.round(clamp((1 - rmse) * (0.75 + 0.25 * coverage), 0, 1) * 100);
        matches.push({ code, title: occTitleMap.get(code) || code, score, coverage: Math.round(coverage * 100) });
      }

      matches.sort((a, b) => b.score - a.score);
      return matches.slice(0, 8);
    } catch (e) {
      console.warn('Occupation matching error:', e);
      return [];
    }
  }

  function renderOccupationMatches(metrics) {
    const section = qs('#occMatchSection');
    const list = qs('#occMatchList');
    if (!section || !list) return;

    const matches = occupationMatches(metrics);
    if (!matches.length) {
      section.style.display = 'none';
      return;
    }

    section.style.display = '';
    list.innerHTML = matches.map(m => `
      <div class="occ-match">
        <div class="occ-title">${escapeHtml(m.title)}</div>
        <div class="occ-score">${m.score}%</div>
      </div>
    `).join('');
  }

  function renderResults(metrics) {
    qs('#resultsEmpty').classList.add('hidden');
    qs('#resultsContent').classList.remove('hidden');

    // Shape scores
    qs('#scoreI').textContent = metrics.I;
    qs('#scoreT').textContent = metrics.T;
    qs('#scoreM').textContent = metrics.M;
    qs('#meterI').style.width = `${metrics.I}%`;
    qs('#meterT').style.width = `${metrics.T}%`;
    qs('#meterM').style.width = `${metrics.M}%`;

    // Stage
    const shapeLine = metrics.lean ? `${metrics.leadShape} leaning ${metrics.lean}` : metrics.leadShape;
    qs('#summaryBox').innerHTML = `
      <h3>${escapeHtml(metrics.stage)} profile</h3>
      <p>Your current shape is <strong>${escapeHtml(shapeLine)}</strong>.
        Your strongest domain is <strong>${escapeHtml(metrics.domains[0]?.name || '?')}</strong>,
        followed by <strong>${escapeHtml(metrics.domains[1]?.name || '?')}</strong>
        and <strong>${escapeHtml(metrics.domains[2]?.name || '?')}</strong>.</p>
    `;

    // Sub-metrics
    qs('#judgmentValue').textContent = pct01(metrics.judgment);
    qs('#breadthValue').textContent = pct01(metrics.breadth);
    qs('#integrationValue').textContent = pct01(metrics.integration);
    qs('#aiValue').textContent = metrics.aiReadiness;

    // AI Readiness Dashboard
    qs('#aiReadinessScore').textContent = metrics.aiReadiness;
    qs('#avoidShare').textContent = metrics.avoidShare + '%';
    qs('#enableShare').textContent = metrics.enableShare + '%';
    qs('#reboundShare').textContent = metrics.reboundShare + '%';
    qs('#areSpanValue').textContent = metrics.areSpan;
    qs('#autoExposure').textContent = metrics.automationExposure + '%';
    qs('#creativeUpside').textContent = metrics.creativityUpside + '%';

    // ARE bar
    qs('#areBarAvoid').style.width = metrics.avoidShare + '%';
    qs('#areBarEnable').style.width = metrics.enableShare + '%';
    qs('#areBarRebound').style.width = metrics.reboundShare + '%';

    // Domain list
    qs('#domainList').innerHTML = metrics.domains
      .filter(d => d.score > 0)
      .slice(0, 10)
      .map(d => {
        const pct = pct01(d.score);
        const areClass = d.pct_enable > d.pct_avoid ? 'enable' : (d.pct_rebound > d.pct_avoid ? 'rebound' : 'avoid');
        return `<div class="domain-row">
          <div class="name">${escapeHtml(d.name)}</div>
          <div class="domain-bar"><div class="bar-fill bar-${areClass}" style="width:${pct}%"></div></div>
          <div class="small">${pct}</div>
        </div>`;
      }).join('');

    // Risk notices
    const notices = buildRiskNotices(metrics);
    qs('#riskBox').innerHTML = notices.map(n => `<div class="notice">${escapeHtml(n)}</div>`).join('');

    // Recommendations
    const recs = buildRecommendations(metrics);
    qs('#recommendationGrid').innerHTML = recs.map(c => `
      <div class="rec-card">
        <h4>${escapeHtml(c.title)}</h4>
        <p>${escapeHtml(c.body)}</p>
      </div>
    `).join('');

    // Occupation matching
    renderOccupationMatches(metrics);

    qs('#results').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ---------------------------------------------------------------------------
  // Progress tracking
  // ---------------------------------------------------------------------------

  function countAnswered() {
    let total = 0, done = 0;

    // Domain scan: 29 items (all required)
    total += DOMAIN_NAMES.length;
    done += Object.keys(state.domainRelevance).length;

    // Task probes
    total += state.selectedProbes.length;
    done += Object.keys(state.taskProbes).length;

    // Skills
    const skillItems = currentTier === 'quick' ? SKILL_ITEMS_QUICK : SKILL_ITEMS_FULL;
    total += skillItems.length;
    done += Object.keys(state.skills).length;

    // AI items
    if (TIERS[currentTier].includeAIItems) {
      total += AI_ITEMS.length;
      done += Object.keys(state.aiItems).length;
    }

    // ARE items
    if (TIERS[currentTier].includeAREItems) {
      total += ARE_ITEMS.length;
      done += Object.keys(state.areItems).length;
    }

    // Goal
    total += 1;
    done += state.goal ? 1 : 0;

    return { total, done };
  }

  function updateProgress() {
    const { total, done } = countAnswered();
    const pct = Math.round((done / total) * 100);
    const fill = qs('#progressFill');
    const text = qs('#progressText');
    if (fill) fill.style.width = `${pct}%`;
    if (text) text.textContent = `${pct}% done`;
  }

  // ---------------------------------------------------------------------------
  // Event wiring
  // ---------------------------------------------------------------------------

  let probeRegenTimer = null;

  function collectAnswers(e) {
    const target = e.target;
    if (!target.matches('input[type="radio"]')) return;

    const name = target.name;
    const value = target.value;

    // Domain relevance
    if (name.startsWith('rel_')) {
      const domain = name.substring(4);
      state.domainRelevance[domain] = Number(value);
      // Update visual selection
      const card = target.closest('.domain-card');
      if (card) {
        card.querySelectorAll('.rel-option').forEach(opt => opt.classList.remove('selected'));
        target.closest('.rel-option')?.classList.add('selected');
      }
      // Auto-regenerate probes (debounced)
      clearTimeout(probeRegenTimer);
      probeRegenTimer = setTimeout(() => renderTaskProbes(), 400);
    }
    // Task probes
    else if (name.startsWith('probe_')) {
      state.taskProbes[name] = value;
    }
    // Skills
    else if (name.startsWith('s_') || name.startsWith('wa_')) {
      state.skills[name] = value;
    }
    // AI items
    else if (name.startsWith('ai_')) {
      state.aiItems[name] = value;
    }
    // ARE items
    else if (name.startsWith('are_')) {
      state.areItems[name] = value;
    }
    // Goal
    else if (name === 'goal') {
      state.goal = value;
    }

    saveLocal();
    updateProgress();
  }

  function saveLocal() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) { /* quota exceeded */ }
  }

  function loadLocal() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const saved = JSON.parse(raw);
        state = { ...state, ...saved };
      }
    } catch (e) { /* parse error */ }
  }

  // ---------------------------------------------------------------------------
  // Demo profile
  // ---------------------------------------------------------------------------

  const DEMO_PROFILE = {
    domainRelevance: {
      'Software engineering': 3,
      'Data analysis and BI': 2,
      'Document and presentation creation': 2,
      'Academic research': 2,
      'Back-office automation': 1,
      'Marketing and copywriting': 1,
      'Education and tutoring': 1,
      'Business Operations and Management': 1,
    },
    skills: {
      s_critical: '5', s_complex: '4', s_active: '4', s_systems: '4',
      s_judgment: '4', s_coordination: '3', s_speaking: '3', s_writing: '4',
      wa_data: '5', wa_decisions: '4', wa_strategy: '3', wa_creative: '3',
      wa_external: '2', wa_coach: '2',
    },
    aiItems: {
      ai_first: '5', ai_adjacent: '4', ai_bridge: '3',
      ai_quality: '4', ai_range: '3', ai_speed: '4',
    },
    areItems: {
      are_replace: '2', are_expand: '4', are_volume: '3', are_judgment: '4',
    },
    goal: 'goal_breadth',
  };

  function fillDemo() {
    state.domainRelevance = { ...DEMO_PROFILE.domainRelevance };
    state.skills = { ...DEMO_PROFILE.skills };
    state.aiItems = { ...DEMO_PROFILE.aiItems };
    state.areItems = { ...DEMO_PROFILE.areItems };
    state.goal = DEMO_PROFILE.goal;
    state.taskProbes = {};
    renderAll();
    // Fill task probe answers after probes are generated
    for (const p of state.selectedProbes) {
      state.taskProbes[p.key] = '4';
    }
    saveLocal();
    updateProgress();
  }

  // ---------------------------------------------------------------------------
  // Export / download
  // ---------------------------------------------------------------------------

  function buildReportPayload() {
    const metrics = computeMetrics();
    return {
      timestamp: new Date().toISOString(),
      app: 'ITM Profiler v2',
      tier: currentTier,
      goal: state.goal,
      metrics: {
        I: metrics.I, T: metrics.T, M: metrics.M,
        stage: metrics.stage,
        leadShape: metrics.leadShape,
        lean: metrics.lean,
        judgment: pct01(metrics.judgment),
        breadth: pct01(metrics.breadth),
        integration: pct01(metrics.integration),
        aiReadiness: metrics.aiReadiness,
        avoidShare: metrics.avoidShare,
        enableShare: metrics.enableShare,
        reboundShare: metrics.reboundShare,
        areSpan: metrics.areSpan,
        automationExposure: metrics.automationExposure,
        creativityUpside: metrics.creativityUpside,
        domains: metrics.domains.filter(d => d.score > 0).map(d => ({
          name: d.name, score: pct01(d.score),
          pct_avoid: d.pct_avoid, pct_enable: d.pct_enable,
        })),
      },
      answers: {
        domainRelevance: state.domainRelevance,
        taskProbes: state.taskProbes,
        skills: state.skills,
        aiItems: state.aiItems,
        areItems: state.areItems,
      },
    };
  }

  function downloadFile(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  }

  function downloadJsonReport() {
    const payload = buildReportPayload();
    downloadFile('itm_v2_profile_report.json', JSON.stringify(payload, null, 2), 'application/json');
  }

  function downloadTextReport() {
    const p = buildReportPayload();
    const m = p.metrics;
    const topDomains = m.domains.slice(0, 6).map(d => `  ${d.name}: ${d.score} (Enable ${d.pct_enable}%, Avoid ${d.pct_avoid}%)`).join('\n');
    const text = [
      'ITM PROFILER v2 REPORT',
      '',
      `Generated: ${p.timestamp}`,
      `Assessment tier: ${p.tier}`,
      `Stage: ${m.stage}`,
      `Lead shape: ${m.leadShape}${m.lean ? ` leaning ${m.lean}` : ''}`,
      '',
      '--- Shape Indices ---',
      `I: ${m.I}  T: ${m.T}  M: ${m.M}`,
      '',
      '--- Sub-Metrics ---',
      `Judgment: ${m.judgment}  Breadth: ${m.breadth}  Integration: ${m.integration}`,
      '',
      '--- AI Readiness ---',
      `AI Readiness: ${m.aiReadiness}`,
      `Avoid: ${m.avoidShare}%  Enable: ${m.enableShare}%  Rebound: ${m.reboundShare}%`,
      `ARE Span: ${m.areSpan}`,
      `Automation Exposure: ${m.automationExposure}%  Creativity Upside: ${m.creativityUpside}%`,
      '',
      '--- Top Domains ---',
      topDomains,
      '',
      `Growth goal: ${p.goal}`,
      '',
      'Note: These are profile indices, not validated population percentiles.',
    ].join('\n');
    downloadFile('itm_v2_profile_report.txt', text, 'text/plain');
  }

  // ---------------------------------------------------------------------------
  // Initialization
  // ---------------------------------------------------------------------------

  function init() {
    loadLocal();

    // Show error banner if data bundle failed to load
    if (!DATA_LOADED) {
      const banner = qs('#dataError');
      if (banner) banner.classList.remove('hidden');
    }

    // Tier selector
    qsa('.tier-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        currentTier = btn.dataset.tier;
        qsa('.tier-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        renderAll();
      });
    });

    // Answer collection
    document.body.addEventListener('change', collectAnswers);

    // Generate probes button
    const genBtn = qs('#generateProbesBtn');
    if (genBtn) {
      genBtn.addEventListener('click', () => {
        renderTaskProbes();
        qs('#taskProbeSection')?.scrollIntoView({ behavior: 'smooth' });
      });
    }

    // Analyze button
    const analyzeBtn = qs('#analyzeBtn');
    if (analyzeBtn) {
      analyzeBtn.addEventListener('click', () => {
        const claimed = Object.values(state.domainRelevance).filter(v => v >= 2).length;
        if (claimed < 1) {
          showValidation('Please mark at least one domain as "Regular" or "Core".');
          return;
        }
        const skillItems = currentTier === 'quick' ? SKILL_ITEMS_QUICK : SKILL_ITEMS_FULL;
        const skillsDone = skillItems.filter(s => state.skills[s.key]).length;
        if (skillsDone < skillItems.length) {
          showValidation(`Please answer all ${skillItems.length} skill items (${skillsDone} done).`);
          return;
        }
        if (!state.goal) {
          showValidation('Please select a growth direction.');
          return;
        }
        hideValidation();
        const metrics = computeMetrics();
        renderResults(metrics);
      });
    }

    // Demo fill
    const demoBtn = qs('#fillDemoBtn');
    if (demoBtn) {
      demoBtn.addEventListener('click', fillDemo);
    }

    // Reset
    const resetBtn = qs('#resetBtn');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        state = {
          domainRelevance: {},
          taskProbes: {},
          skills: {},
          aiItems: {},
          areItems: {},
          goal: null,
          selectedProbes: [],
        };
        localStorage.removeItem(STORAGE_KEY);
        renderAll();
        qs('#resultsEmpty')?.classList.remove('hidden');
        qs('#resultsContent')?.classList.add('hidden');
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }

    // Export buttons
    qs('#downloadJsonBtn')?.addEventListener('click', downloadJsonReport);
    qs('#downloadTxtBtn')?.addEventListener('click', downloadTextReport);

    renderAll();
  }

  function renderAll() {
    renderDomainScan();
    renderTaskProbes();
    renderSkills();
    renderAIItems();
    renderAREItems();
    renderGoals();
    updateProgress();

    // Show/hide sections based on tier
    const config = TIERS[currentTier];
    const aiSection = qs('#aiSection');
    const areSection = qs('#areSection');
    if (aiSection) aiSection.style.display = config.includeAIItems ? '' : 'none';
    if (areSection) areSection.style.display = config.includeAREItems ? '' : 'none';

    // Update section numbers dynamically
    let sectionNum = 1;
    const sectionHeaders = [
      { el: qs('#domainScanSection h2'), label: 'Your Work Domains' },
      { el: qs('#taskProbeSection h2'), label: 'Task-Level Depth' },
      { el: qs('#skillsSection h2'), label: 'Cross-Cutting Skills' },
    ];
    for (const s of sectionHeaders) {
      if (s.el) s.el.textContent = `${sectionNum++}. ${s.label}`;
    }
    if (config.includeAIItems) {
      const el = qs('#aiSection h2');
      if (el) el.textContent = `${sectionNum++}. AI Collaboration`;
    }
    if (config.includeAREItems) {
      const el = qs('#areSection h2');
      if (el) el.textContent = `${sectionNum++}. AI Impact on Your Work`;
    }
    const goalH = qs('#goalSection h2');
    if (goalH) goalH.textContent = `${sectionNum++}. Growth Direction`;

    // Progressive section disclosure
    const domainsDone = Object.keys(state.domainRelevance).length >= 3;
    const probesDone = state.selectedProbes.length > 0 &&
      Object.keys(state.taskProbes).length >= Math.floor(state.selectedProbes.length * 0.5);
    const skillItems = currentTier === 'quick' ? SKILL_ITEMS_QUICK : SKILL_ITEMS_FULL;
    const skillsDone = Object.keys(state.skills).length >= Math.floor(skillItems.length * 0.5);

    const sections = [
      { el: qs('#domainScanSection'), unlocked: true },
      { el: qs('#taskProbeSection'),  unlocked: domainsDone },
      { el: qs('#skillsSection'),     unlocked: domainsDone },
      { el: qs('#aiSection'),         unlocked: domainsDone && skillsDone },
      { el: qs('#areSection'),        unlocked: domainsDone && skillsDone },
      { el: qs('#goalSection'),       unlocked: domainsDone && skillsDone },
    ];
    for (const s of sections) {
      if (s.el) s.el.classList.toggle('locked', !s.unlocked);
    }
  }

  function showValidation(msg) {
    const box = qs('#validationMessage');
    if (box) { box.textContent = msg; box.classList.remove('hidden'); }
  }
  function hideValidation() {
    const box = qs('#validationMessage');
    if (box) { box.textContent = ''; box.classList.add('hidden'); }
  }

  // Export for testing
  window.ITM_V2 = { computeMetrics, selectProbes, state, DOMAINS, TASK_BANK };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
