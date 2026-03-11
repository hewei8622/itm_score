
    const KNOWLEDGE_ITEMS = [
      {
        key: 'k_computers',
        name: 'Computers and Electronics',
        source: 'Knowledge.txt',
        desc: 'Software, hardware, digital systems, and programming logic.',
        adjacent: ['Engineering and Technology', 'Mathematics', 'Design', 'Administration and Management']
      },
      {
        key: 'k_engineering',
        name: 'Engineering and Technology',
        source: 'Knowledge.txt',
        desc: 'Applied engineering principles, systems, tools, and technical design.',
        adjacent: ['Computers and Electronics', 'Design', 'Mathematics', 'Administration and Management']
      },
      {
        key: 'k_math',
        name: 'Mathematics',
        source: 'Knowledge.txt',
        desc: 'Quantitative reasoning, modeling, statistics, and formal problem-solving.',
        adjacent: ['Computers and Electronics', 'Economics and Accounting', 'Engineering and Technology', 'Biology']
      },
      {
        key: 'k_admin',
        name: 'Administration and Management',
        source: 'Knowledge.txt',
        desc: 'Planning, managing work, allocating resources, and running operations.',
        adjacent: ['Economics and Accounting', 'Communications and Media', 'Psychology', 'Law and Government']
      },
      {
        key: 'k_econ',
        name: 'Economics and Accounting',
        source: 'Knowledge.txt',
        desc: 'Financial thinking, business metrics, incentives, and trade-offs.',
        adjacent: ['Administration and Management', 'Mathematics', 'Law and Government', 'Communications and Media']
      },
      {
        key: 'k_comms',
        name: 'Communications and Media',
        source: 'Knowledge.txt',
        desc: 'Writing, presentation, messaging, and how ideas reach people.',
        adjacent: ['Design', 'Psychology', 'Administration and Management', 'Education and Training']
      },
      {
        key: 'k_education',
        name: 'Education and Training',
        source: 'Knowledge.txt',
        desc: 'Teaching, coaching, curriculum, and helping others learn.',
        adjacent: ['Psychology', 'Communications and Media', 'Administration and Management', 'Medicine and Dentistry']
      },
      {
        key: 'k_psychology',
        name: 'Psychology',
        source: 'Knowledge.txt',
        desc: 'Human behavior, motivation, individual differences, and behavior change.',
        adjacent: ['Education and Training', 'Communications and Media', 'Administration and Management', 'Medicine and Dentistry']
      },
      {
        key: 'k_design',
        name: 'Design',
        source: 'Knowledge.txt',
        desc: 'Structuring experience, form, and systems so they work well for people.',
        adjacent: ['Engineering and Technology', 'Communications and Media', 'Computers and Electronics', 'Psychology']
      },
      {
        key: 'k_law',
        name: 'Law and Government',
        source: 'Knowledge.txt',
        desc: 'Rules, policy, institutions, governance, and compliance.',
        adjacent: ['Administration and Management', 'Economics and Accounting', 'Communications and Media', 'Psychology']
      },
      {
        key: 'k_biology',
        name: 'Biology',
        source: 'Knowledge.txt',
        desc: 'Living systems, experiments, evidence, and life-science reasoning.',
        adjacent: ['Medicine and Dentistry', 'Mathematics', 'Psychology', 'Engineering and Technology']
      },
      {
        key: 'k_medicine',
        name: 'Medicine and Dentistry',
        source: 'Knowledge.txt',
        desc: 'Clinical judgment, diagnosis, treatment, and health-related practice.',
        adjacent: ['Biology', 'Psychology', 'Education and Training', 'Law and Government']
      }
    ];

    const CAPABILITY_ITEMS = [
      {
        key: 's_critical',
        name: 'Critical Thinking',
        source: 'Skills.txt',
        desc: 'Questioning claims, comparing options, and testing assumptions.',
        weights: { judgment: 0.9, integration: 0.3 }
      },
      {
        key: 's_complex',
        name: 'Complex Problem Solving',
        source: 'Skills.txt',
        desc: 'Working through hard problems with multiple constraints.',
        weights: { judgment: 0.4, integration: 0.8 }
      },
      {
        key: 's_active',
        name: 'Active Learning',
        source: 'Skills.txt',
        desc: 'Quickly learning new areas, tools, and methods.',
        weights: { breadth: 0.7, ai: 0.2 }
      },
      {
        key: 's_systems',
        name: 'Systems Analysis',
        source: 'Skills.txt',
        desc: 'Seeing how parts connect and where trade-offs will land.',
        weights: { integration: 1.0 }
      },
      {
        key: 's_judgment',
        name: 'Judgment and Decision Making',
        source: 'Skills.txt',
        desc: 'Choosing between options when consequences matter.',
        weights: { judgment: 0.9, integration: 0.3 }
      },
      {
        key: 's_coordination',
        name: 'Coordination',
        source: 'Skills.txt',
        desc: 'Lining up work across people, teams, and dependencies.',
        weights: { translation: 0.5, integration: 0.7 }
      },
      {
        key: 's_speaking',
        name: 'Speaking',
        source: 'Skills.txt',
        desc: 'Explaining ideas clearly, especially to people with different backgrounds.',
        weights: { translation: 0.9 }
      },
      {
        key: 's_writing',
        name: 'Writing',
        source: 'Skills.txt',
        desc: 'Turning complexity into precise, useful language.',
        weights: { translation: 0.8 }
      },
      {
        key: 'wa_data',
        name: 'Analyzing Data or Information',
        source: 'Work Activities.txt',
        desc: 'Working with evidence, metrics, patterns, and signals.',
        weights: { judgment: 0.5, integration: 0.2 }
      },
      {
        key: 'wa_decisions',
        name: 'Making Decisions and Solving Problems',
        source: 'Work Activities.txt',
        desc: 'Making real calls instead of only offering first-pass ideas.',
        weights: { judgment: 0.8, depth: 0.2 }
      },
      {
        key: 'wa_strategy',
        name: 'Developing Objectives and Strategies',
        source: 'Work Activities.txt',
        desc: 'Shaping direction, not just executing tasks.',
        weights: { integration: 0.8, breadth: 0.3 }
      },
      {
        key: 'wa_creative',
        name: 'Thinking Creatively',
        source: 'Work Activities.txt',
        desc: 'Generating new approaches, combinations, and solutions.',
        weights: { breadth: 0.2, integration: 0.4 }
      },
      {
        key: 'wa_external',
        name: 'Communicating with Persons Outside Organization',
        source: 'Work Activities.txt',
        desc: 'Operating across boundaries, stakeholders, and outside partners.',
        weights: { translation: 0.8, integration: 0.2 }
      },
      {
        key: 'wa_coach',
        name: 'Coaching and Developing Others',
        source: 'Work Activities.txt',
        desc: 'Helping others level up and spreading knowledge.',
        weights: { translation: 0.5, depth: 0.2 }
      }
    ];

    const DEPTH_AI_ITEMS = [
      {
        key: 'd_error',
        name: 'I can spot weak outputs in my core area quickly.',
        desc: 'This is a practical judgment signal, especially in the AI era.'
      },
      {
        key: 'd_signoff',
        name: 'I am trusted with high-consequence decisions in at least one domain.',
        desc: 'A simple indicator that your depth shows up where stakes are real.'
      },
      {
        key: 'd_goto',
        name: 'People come to me when a problem gets hard in my core area.',
        desc: 'This catches whether your well is deep enough that others rely on it.'
      },
      {
        key: 'd_translate',
        name: 'I can translate between at least two different expert groups.',
        desc: 'A strong T or M signal.'
      },
      {
        key: 'd_connect',
        name: 'I often connect ideas from different domains into one workable solution.',
        desc: 'This is one of the clearest M-shape behaviors.'
      },
      {
        key: 'ai_first',
        name: 'I use AI for fast first passes, not final answers.',
        desc: 'AI helps with speed, but I keep the judgment layer.'
      },
      {
        key: 'ai_adjacent',
        name: 'I use AI to explore adjacent domains faster.',
        desc: 'This usually strengthens T-shape development.'
      },
      {
        key: 'ai_bridge',
        name: 'I use AI to connect information across domains, teams, or workflows.',
        desc: 'This is where AI starts to amplify M-shape behavior.'
      }
    ];

    const GOALS = [
      {
        key: 'goal_depth',
        title: 'Deepen my core',
        desc: 'Strengthen one well so my judgment is more defensible.'
      },
      {
        key: 'goal_breadth',
        title: 'Broaden around my core',
        desc: 'Keep one main well, but add more working range across nearby areas.'
      },
      {
        key: 'goal_second_spike',
        title: 'Build a second deep spike',
        desc: 'Move toward a real M by building another serious area of competence.'
      },
      {
        key: 'goal_integrator',
        title: 'Become more of an integrator',
        desc: 'Own the seams between domains, teams, and systems.'
      }
    ];

    const DEMO_PROFILE = {
      k_computers: 4,
      k_engineering: 3,
      k_math: 4,
      k_admin: 3,
      k_econ: 2,
      k_comms: 3,
      k_education: 2,
      k_psychology: 2,
      k_design: 2,
      k_law: 1,
      k_biology: 1,
      k_medicine: 1,
      s_critical: 5,
      s_complex: 4,
      s_active: 4,
      s_systems: 4,
      s_judgment: 4,
      s_coordination: 3,
      s_speaking: 3,
      s_writing: 3,
      wa_data: 5,
      wa_decisions: 4,
      wa_strategy: 3,
      wa_creative: 3,
      wa_external: 2,
      wa_coach: 2,
      d_error: 4,
      d_signoff: 3,
      d_goto: 4,
      d_translate: 3,
      d_connect: 3,
      ai_first: 5,
      ai_adjacent: 4,
      ai_bridge: 3,
      goal: 'goal_breadth'
    };

    const STORAGE_KEY = 'itm_onet_profile_v1';
    const state = {
      uploaded: {},
      parsed: {},
      lastResults: null
    };

    function qs(sel) { return document.querySelector(sel); }
    function qsa(sel) { return Array.from(document.querySelectorAll(sel)); }
    function clamp(value, min, max) { return Math.min(max, Math.max(min, value)); }
    function avg(arr) {
      const valid = arr.filter(v => typeof v === 'number' && !Number.isNaN(v));
      return valid.length ? valid.reduce((a, b) => a + b, 0) / valid.length : 0;
    }
    function normalize5(value) {
      return clamp((Number(value) - 1) / 4, 0, 1);
    }
    function pct01(value) {
      return Math.round(clamp(value, 0, 1) * 100);
    }
    function humanPct(value) {
      return `${pct01(value)}`;
    }

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, (char) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
      }[char]));
    }

    function makeScale(name, currentValue = '') {
      const words = ['Low', 'Light', 'Regular', 'Strong', 'Core'];
      return `
        <div class="scale" role="radiogroup" aria-label="${name}">
          ${[1,2,3,4,5].map(n => `
            <label>
              <input type="radio" name="${name}" value="${n}" ${String(currentValue) === String(n) ? 'checked' : ''} />
              <span class="scale-number">${n}</span>
              <span class="scale-word">${words[n-1]}</span>
            </label>
          `).join('')}
        </div>
      `;
    }

    function renderQuestion(item, value) {
      return `
        <div class="question">
          <div class="question-head">
            <div class="question-name">${item.name}</div>
            <div class="question-source">${item.source || 'Profile'}</div>
          </div>
          <div class="question-desc">${item.desc}</div>
          ${makeScale(item.key, value)}
        </div>
      `;
    }

    function renderGoal(goal, currentValue) {
      return `
        <div class="goal-card">
          <label>
            <input type="radio" name="goal" value="${goal.key}" ${currentValue === goal.key ? 'checked' : ''} />
            <strong>${goal.title}</strong>
            <span>${goal.desc}</span>
          </label>
        </div>
      `;
    }

    function allQuestionKeys() {
      return [
        ...KNOWLEDGE_ITEMS.map(x => x.key),
        ...CAPABILITY_ITEMS.map(x => x.key),
        ...DEPTH_AI_ITEMS.map(x => x.key),
        'goal'
      ];
    }

    function getAnswers() {
      const answers = {};
      allQuestionKeys().forEach(key => {
        const checked = document.querySelector(`input[name="${key}"]:checked`);
        if (checked) answers[key] = checked.value;
      });
      return answers;
    }

    function setAnswers(data) {
      allQuestionKeys().forEach(key => {
        qsa(`input[name="${key}"]`).forEach(el => {
          el.checked = String(data[key] || '') === String(el.value);
        });
      });
      saveLocal();
      updateProgress();
    }

    function saveLocal() {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(getAnswers()));
    }

    function loadLocal() {
      try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (!raw) return;
        const data = JSON.parse(raw);
        setAnswers(data);
      } catch (err) {
        console.warn('Could not load local data', err);
      }
    }

    function clearLocal() {
      localStorage.removeItem(STORAGE_KEY);
    }

    function updateProgress() {
      const answers = getAnswers();
      const total = allQuestionKeys().length;
      const done = Object.keys(answers).length;
      const progress = Math.round((done / total) * 100);
      qs('#progressFill').style.width = `${progress}%`;
      qs('#progressText').textContent = `${progress}% done`;
    }

    function renderAll() {
      const saved = (() => {
        try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}'); }
        catch { return {}; }
      })();

      qs('#knowledgeQuestions').innerHTML = KNOWLEDGE_ITEMS.map(item => renderQuestion(item, saved[item.key])).join('');
      qs('#capabilityQuestions').innerHTML = CAPABILITY_ITEMS.map(item => renderQuestion(item, saved[item.key])).join('');
      qs('#depthAiQuestions').innerHTML = DEPTH_AI_ITEMS.map(item => renderQuestion(item, saved[item.key])).join('');
      qs('#goalOptions').innerHTML = GOALS.map(goal => renderGoal(goal, saved.goal)).join('');

      document.body.addEventListener('change', (e) => {
        if (e.target.matches('input[type="radio"]')) {
          saveLocal();
          updateProgress();
        }
      });

      updateProgress();
    }

    function validateAnswers(answers) {
      const missing = allQuestionKeys().filter(key => !(key in answers));
      return {
        ok: missing.length === 0,
        missing
      };
    }

    function domainScores(answers) {
      return KNOWLEDGE_ITEMS.map(item => ({
        name: item.name,
        key: item.key,
        score: normalize5(answers[item.key] || 1),
        adjacent: item.adjacent
      })).sort((a, b) => b.score - a.score);
    }

    function computeMetrics(answers) {
      const domains = domainScores(answers);
      const values = domains.map(d => d.score);
      const domainMap = new Map(domains.map(d => [d.name, d.score]));
      const total = values.reduce((sum, v) => sum + v, 0) || 1;
      const shares = values.map(v => v / total);
      const hhi = shares.reduce((sum, s) => sum + s * s, 0);
      const hMin = 1 / values.length;
      const concentration = clamp((hhi - hMin) / (1 - hMin), 0, 1);

      const peak1 = domains[0]?.score || 0;
      const peak2 = domains[1]?.score || 0;
      const peak3 = domains[2]?.score || 0;
      const adjacentBreadth = avg((domains[0]?.adjacent || []).map(name => domainMap.get(name) ?? 0));
      const breadthCount = values.filter(v => v >= 0.5).length;
      const breadth = clamp(breadthCount / 4, 0, 1);

      const judgment = avg([
        normalize5(answers.s_critical),
        normalize5(answers.s_judgment),
        normalize5(answers.wa_decisions),
        normalize5(answers.d_error),
        normalize5(answers.d_signoff)
      ]);

      const translation = avg([
        normalize5(answers.s_speaking),
        normalize5(answers.s_writing),
        normalize5(answers.s_coordination),
        normalize5(answers.wa_external),
        normalize5(answers.d_translate)
      ]);

      const integration = avg([
        normalize5(answers.s_systems),
        normalize5(answers.s_complex),
        normalize5(answers.wa_strategy),
        normalize5(answers.d_connect),
        normalize5(answers.ai_bridge)
      ]);

      const aiLeverage = avg([
        normalize5(answers.ai_first),
        normalize5(answers.ai_adjacent),
        normalize5(answers.ai_bridge)
      ]);

      const depthEvidence = avg([
        normalize5(answers.d_error),
        normalize5(answers.d_signoff),
        normalize5(answers.d_goto)
      ]);

      let iScore = 0.45 * peak1 + 0.25 * concentration + 0.20 * depthEvidence + 0.10 * judgment;
      let tScore = 0.30 * peak1 + 0.20 * breadth + 0.20 * adjacentBreadth + 0.15 * translation + 0.10 * aiLeverage + 0.05 * depthEvidence;
      let mScore = 0.20 * peak1 + 0.20 * peak2 + 0.10 * peak3 + 0.25 * integration + 0.15 * aiLeverage + 0.10 * breadth;

      if (peak2 < 0.45) mScore *= 0.82;
      if (peak3 < 0.35) mScore *= 0.9;
      if (peak1 < 0.55) tScore *= 0.88;

      const I = pct01(iScore);
      const T = pct01(tScore);
      const M = pct01(mScore);

      const scoreArray = [
        { key: 'I', value: I },
        { key: 'T', value: T },
        { key: 'M', value: M }
      ].sort((a, b) => b.value - a.value);

      let stage = 'Explorer';
      if (peak1 >= 0.45) {
        if (scoreArray[0].key === 'I') {
          stage = depthEvidence >= 0.65 ? 'Strong I' : 'Emerging I';
        } else if (scoreArray[0].key === 'T') {
          stage = breadth >= 0.5 && translation >= 0.55 ? 'Strong T' : 'Emerging T';
        } else if (scoreArray[0].key === 'M') {
          stage = peak2 >= 0.55 && integration >= 0.6 ? 'Strong M' : 'Emerging M';
        }
      }

      const lean = scoreArray[1].value >= scoreArray[0].value - 8 ? scoreArray[1].key : null;
      const fakeBreadthRisk = breadth >= 0.6 && depthEvidence < 0.45 && aiLeverage >= 0.6;
      const integrationGap = scoreArray[0].key === 'M' && integration < 0.5;

      return {
        I, T, M,
        stage,
        leadShape: scoreArray[0].key,
        lean,
        domains,
        peak1,
        peak2,
        peak3,
        concentration,
        breadth,
        judgment,
        translation,
        integration,
        aiLeverage,
        depthEvidence,
        fakeBreadthRisk,
        integrationGap,
        topShapes: scoreArray
      };
    }

    function nextDomainSuggestions(primaryDomain, currentDomains) {
      if (!primaryDomain) return [];
      const currentMap = new Map(currentDomains.map(d => [d.name, d.score]));
      const scoredAdj = (primaryDomain.adjacent || []).map(name => ({
        name,
        score: currentMap.get(name) ?? 0
      }));
      return scoredAdj.sort((a, b) => a.score - b.score).slice(0, 2).map(x => x.name);
    }

    function textForSummary(metrics, answers) {
      const top1 = metrics.domains[0];
      const top2 = metrics.domains[1];
      const top3 = metrics.domains[2];
      const goal = GOALS.find(g => g.key === answers.goal)?.title || 'No goal selected';
      const shapeLine = metrics.lean ? `${metrics.leadShape} leaning ${metrics.lean}` : metrics.leadShape;
      return {
        headline: `${metrics.stage} profile`,
        paragraph: `Your current shape is ${shapeLine}. Your strongest well is ${top1.name}, followed by ${top2.name} and ${top3.name}. Judgment is ${humanPct(metrics.judgment)} and integration is ${humanPct(metrics.integration)}. Your selected growth direction is ${goal.toLowerCase()}.`
      };
    }

    function buildRecommendations(metrics, answers) {
      const primary = metrics.domains[0];
      const secondary = metrics.domains[1];
      const nextAdj = nextDomainSuggestions(primary, metrics.domains);
      const goal = answers.goal;
      const cards = [];

      if (goal === 'goal_depth') {
        cards.push({
          title: `Double down on ${primary.name}`,
          body: `Choose one high-consequence workflow in ${primary.name} where you move from first-pass work to review, sign-off, or final decision quality. This is the cleanest way to turn a good well into a deep one.`
        });
        cards.push({
          title: 'Build your judgment loop',
          body: metrics.judgment < 0.55
            ? `Your judgment score is lagging your profile. Keep a short error log: what AI got wrong, what you missed, and what clues would have caught it earlier.`
            : `Your judgment layer is already decent. Push it further by reviewing edge cases, red-teaming outputs, and teaching juniors how to catch mistakes.`
        });
        cards.push({
          title: 'Use AI like a microscope',
          body: `Use AI to generate alternatives, surface patterns, and summarize evidence. Keep the final call with you. In this framework, AI should help you dig faster, not choose where truth lives.`
        });
      }

      if (goal === 'goal_breadth') {
        cards.push({
          title: `Keep ${primary.name} as your anchor`,
          body: `Do not abandon your deepest well. T-shape works best when one domain is real and defensible.`
        });
        cards.push({
          title: `Explore ${nextAdj.join(' and ')}`,
          body: `These are useful adjacent wells around ${primary.name}. Use AI to learn the vocabulary, common tasks, and decision patterns, then apply them in one real project.`
        });
        cards.push({
          title: 'Practice translation',
          body: metrics.translation < 0.55
            ? `Your next bottleneck is translation. Write one-page explainers, turn specialist language into plain language, and present work to non-specialists.`
            : `Your translation layer is already helping. Push into more cross-functional work where you have to connect domain thinking to business or people decisions.`
        });
      }

      if (goal === 'goal_second_spike') {
        cards.push({
          title: `Choose a second serious well`,
          body: `Your current top domain is ${primary.name}. The best second spike is not random breadth. It should sit near a real seam, such as ${secondary.name} or ${nextAdj[0] || secondary.name}.`
        });
        cards.push({
          title: 'Earn proof, not vocabulary',
          body: `A second spike becomes real only when you can own outcomes in it. Aim for a project, output, or responsibility where other people would trust you independently in that second area.`
        });
        cards.push({
          title: 'Use AI to bridge the ramp',
          body: `Use AI to shorten onboarding into the second area, but test yourself on real tasks without relying on polished summaries. The danger is synthetic breadth without independent judgment.`
        });
      }

      if (goal === 'goal_integrator') {
        cards.push({
          title: 'Own a seam, not a title',
          body: `The fastest route to M-shape is to own a seam between domains, such as ${primary.name} and ${secondary.name}. Pick a workflow where failure usually comes from misalignment, not lack of raw effort.`
        });
        cards.push({
          title: 'Raise your integration score',
          body: metrics.integration < 0.6
            ? `Your profile says the opportunity is systems thinking. Practice mapping stakeholders, dependencies, trade-offs, and hidden constraints before solutions are proposed.`
            : `You already show strong integration behavior. Push toward system architecture, strategy, or cross-domain product decisions where multiple constraints collide.`
        });
        cards.push({
          title: 'Use AI like a bridge builder',
          body: `Have AI compare frameworks, summarize what each team cares about, and map conflicts across requirements. Then do the last mile yourself: priorities, trade-offs, and commitment.`
        });
      }

      if (!cards.length) {
        cards.push({ title: 'Start with one real well', body: 'Pick one domain where you want to be trusted. Depth first usually makes every later move easier.' });
      }

      return cards.slice(0, 3);
    }

    function buildRiskNotice(metrics) {
      const notices = [];
      if (metrics.fakeBreadthRisk) {
        notices.push('AI-enabled breadth may be outrunning your core depth. That can create confident sounding but fragile work. Strengthen one pillar before expanding too fast.');
      }
      if (metrics.integrationGap) {
        notices.push('Your M score is rising, but the integration layer is still light. To make M real, take on work where you connect constraints across teams, domains, or systems.');
      }
      if (metrics.leadShape === 'I' && metrics.translation < 0.45) {
        notices.push('Your depth looks real, but translation is a bottleneck. Without a working horizontal bar, your expertise may stay isolated instead of scaling through teams and tools.');
      }
      return notices;
    }

    function renderResults(answers) {
      const metrics = computeMetrics(answers);
      const summary = textForSummary(metrics, answers);
      const recommendations = buildRecommendations(metrics, answers);
      const notices = buildRiskNotice(metrics);

      state.lastResults = {
        timestamp: new Date().toISOString(),
        answers,
        metrics
      };

      qs('#resultsEmpty').classList.add('hidden');
      qs('#resultsContent').classList.remove('hidden');

      qs('#scoreI').textContent = metrics.I;
      qs('#scoreT').textContent = metrics.T;
      qs('#scoreM').textContent = metrics.M;
      qs('#meterI').style.width = `${metrics.I}%`;
      qs('#meterT').style.width = `${metrics.T}%`;
      qs('#meterM').style.width = `${metrics.M}%`;

      qs('#judgmentValue').textContent = humanPct(metrics.judgment);
      qs('#breadthValue').textContent = humanPct(metrics.breadth);
      qs('#integrationValue').textContent = humanPct(metrics.integration);
      qs('#aiValue').textContent = humanPct(metrics.aiLeverage);

      qs('#summaryBox').innerHTML = `
        <h3>${summary.headline}</h3>
        <p>${summary.paragraph}</p>
      `;

      qs('#riskBox').innerHTML = notices.length
        ? notices.map(text => `<div class="notice">${text}</div>`).join('')
        : '';

      qs('#domainList').innerHTML = metrics.domains.slice(0, 8).map(domain => `
        <div class="domain-row">
          <div class="name">${domain.name}</div>
          <div class="domain-bar"><div style="width:${pct01(domain.score)}%"></div></div>
          <div class="small" style="text-align:right;">${pct01(domain.score)}</div>
        </div>
      `).join('');

      qs('#recommendationGrid').innerHTML = recommendations.map(card => `
        <div class="rec-card">
          <h4>${card.title}</h4>
          <p>${card.body}</p>
        </div>
      `).join('');

      renderOccupationMatches(answers);
      qs('#results').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function splitTsvLine(line) {
      return line.split('\t');
    }

    function parseTsv(text) {
      const clean = text.replace(/^\uFEFF/, '');
      const lines = clean.split(/\r?\n/).filter(line => line.trim().length > 0);
      if (!lines.length) return [];
      const header = splitTsvLine(lines[0]).map(h => h.trim());
      return lines.slice(1).map(line => {
        const cols = splitTsvLine(line);
        const row = {};
        header.forEach((key, idx) => row[key] = (cols[idx] ?? '').trim());
        return row;
      });
    }

    function uploadedHas(files) {
      return files.every(name => state.parsed[name]);
    }

    function standardizeScale(value, scaleId) {
      const defaultScales = {
        IM: { min: 1, max: 5 },
        LV: { min: 0, max: 7 },
        WI: { min: -3, max: 3 }
      };
      const scales = state.parsed['Scales Reference.txt'] || [];
      const found = scales.find(row => row['Scale ID'] === scaleId);
      const min = found ? Number(found['Minimum']) : (defaultScales[scaleId]?.min ?? 0);
      const max = found ? Number(found['Maximum']) : (defaultScales[scaleId]?.max ?? 5);
      if (!Number.isFinite(Number(value)) || max === min) return null;
      return clamp((Number(value) - min) / (max - min), 0, 1);
    }

    function makeUserFeatureMap(answers) {
      const map = {};
      KNOWLEDGE_ITEMS.forEach(item => map[`Knowledge.txt::${item.name}::IM`] = normalize5(answers[item.key]));
      CAPABILITY_ITEMS.forEach(item => {
        if (item.source === 'Skills.txt' || item.source === 'Work Activities.txt') {
          map[`${item.source}::${item.name}::IM`] = normalize5(answers[item.key]);
        }
      });
      return map;
    }

    function occupationMatches(answers) {
      if (!uploadedHas(['Occupation Data.txt'])) return [];

      const userMap = makeUserFeatureMap(answers);
      const occupationRows = state.parsed['Occupation Data.txt'] || [];
      const occTitleMap = new Map(occupationRows.map(row => [row['O*NET-SOC Code'], row['Title'] || row['Description'] || row['O*NET-SOC Code']]));

      const targetFiles = ['Knowledge.txt', 'Skills.txt', 'Work Activities.txt'];
      const occProfiles = new Map();

      targetFiles.forEach(fileName => {
        const rows = state.parsed[fileName] || [];
        rows.forEach(row => {
          const scaleId = row['Scale ID'];
          if (scaleId !== 'IM') return;
          const name = row['Element Name'];
          const code = row['O*NET-SOC Code'];
          const key = `${fileName}::${name}::IM`;
          if (!(key in userMap)) return;
          const value = standardizeScale(row['Data Value'], scaleId);
          if (value === null) return;
          if (!occProfiles.has(code)) occProfiles.set(code, {});
          occProfiles.get(code)[key] = value;
        });
      });

      const matches = [];
      for (const [code, features] of occProfiles.entries()) {
        const overlapKeys = Object.keys(userMap).filter(key => features[key] !== undefined);
        if (overlapKeys.length < 8) continue;
        const diffs = overlapKeys.map(key => (userMap[key] - features[key]) ** 2);
        const rmse = Math.sqrt(avg(diffs));
        const coverage = overlapKeys.length / Object.keys(userMap).length;
        const score = Math.round(clamp((1 - rmse) * (0.75 + 0.25 * coverage), 0, 1) * 100);
        matches.push({
          code,
          title: occTitleMap.get(code) || code,
          score,
          coverage: Math.round(coverage * 100)
        });
      }

      matches.sort((a, b) => b.score - a.score);

      const taskRows = state.parsed['Task Statements.txt'] || [];
      const tasksByOcc = new Map();
      if (taskRows.length) {
        taskRows.forEach(row => {
          const code = row['O*NET-SOC Code'];
          if (!tasksByOcc.has(code)) tasksByOcc.set(code, []);
          const isCore = (row['Task Type'] || '').toLowerCase() === 'core';
          tasksByOcc.get(code).push({
            text: row['Task'],
            core: isCore
          });
        });
      }

      return matches.slice(0, 5).map(match => ({
        ...match,
        tasks: (tasksByOcc.get(match.code) || [])
          .sort((a, b) => Number(b.core) - Number(a.core))
          .slice(0, 3)
          .map(t => t.text)
      }));
    }

    function renderOccupationMatches(answers) {
      const matchStatus = qs('#matchStatus');
      const matchList = qs('#matchList');
      const hasMin = uploadedHas(['Occupation Data.txt', 'Knowledge.txt', 'Skills.txt', 'Work Activities.txt']);

      if (!hasMin) {
        matchStatus.className = 'status warn';
        matchStatus.textContent = 'Upload Occupation Data.txt, Knowledge.txt, Skills.txt, and Work Activities.txt to enable official O*NET matching.';
        matchList.innerHTML = '';
        return;
      }

      const matches = occupationMatches(answers);
      if (!matches.length) {
        matchStatus.className = 'status warn';
        matchStatus.textContent = 'I parsed your files, but there was not enough overlap to compute useful matches.';
        matchList.innerHTML = '';
        return;
      }

      matchStatus.className = 'status good';
      matchStatus.textContent = 'Official O*NET matching is on. Scores below are light similarity matches based on the questionnaire items used in this prototype.';
      matchList.innerHTML = matches.map(match => `
        <div class="match-card">
          <div class="match-top">
            <div class="match-title">${escapeHtml(match.title)}</div>
            <div class="match-score">Match ${match.score} | Coverage ${match.coverage}%</div>
          </div>
          <div class="small">O*NET-SOC ${escapeHtml(match.code)}</div>
          ${match.tasks.length ? `
            <div class="task-list">
              ${match.tasks.map(task => `<div>• ${escapeHtml(task)}</div>`).join('')}
            </div>
          ` : ''}
        </div>
      `).join('');
    }

    function updateUploadStatus() {
      const box = qs('#uploadStatus');
      const uploadedNames = Object.keys(state.parsed);
      if (!uploadedNames.length) {
        box.className = 'status warn';
        box.textContent = 'Built-in starter pack ready. Occupation matching is off until you upload official files.';
        return;
      }
      const names = uploadedNames.join(', ');
      const enhanced = uploadedHas(['Occupation Data.txt', 'Knowledge.txt', 'Skills.txt', 'Work Activities.txt']);
      box.className = enhanced ? 'status good' : 'status warn';
      box.textContent = enhanced
        ? `Loaded ${uploadedNames.length} file(s): ${names}. Official O*NET occupation matching is ready.`
        : `Loaded ${uploadedNames.length} file(s): ${names}. Upload Occupation Data.txt, Knowledge.txt, Skills.txt, and Work Activities.txt for official matching.`;
    }

    async function handleFiles(fileList) {
      const files = Array.from(fileList || []);
      for (const file of files) {
        const text = await file.text();
        state.uploaded[file.name] = file;
        state.parsed[file.name] = parseTsv(text);
      }
      updateUploadStatus();
      if (state.lastResults) renderOccupationMatches(state.lastResults.answers);
    }

    function clearFiles() {
      state.uploaded = {};
      state.parsed = {};
      restoreBundledData();
      updateUploadStatus();
      if (state.lastResults) renderOccupationMatches(state.lastResults.answers);
    }

    function reportPayload() {
      if (!state.lastResults) return null;
      const { answers, metrics } = state.lastResults;
      return {
        timestamp: new Date().toISOString(),
        app: 'ITM O*NET Profiler',
        goal: answers.goal,
        answers,
        metrics: {
          I: metrics.I,
          T: metrics.T,
          M: metrics.M,
          stage: metrics.stage,
          leadShape: metrics.leadShape,
          lean: metrics.lean,
          judgment: pct01(metrics.judgment),
          breadth: pct01(metrics.breadth),
          integration: pct01(metrics.integration),
          aiLeverage: pct01(metrics.aiLeverage),
          depthEvidence: pct01(metrics.depthEvidence),
          domains: metrics.domains.map(d => ({ name: d.name, score: pct01(d.score) }))
        },
        uploadedFiles: Object.keys(state.parsed)
      };
    }

    function downloadFile(filename, content, mime) {
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    }

    function downloadJsonReport() {
      const payload = reportPayload();
      if (!payload) return;
      downloadFile('itm_onet_profile_report.json', JSON.stringify(payload, null, 2), 'application/json');
    }

    function downloadTextReport() {
      const payload = reportPayload();
      if (!payload) return;
      const topDomains = payload.metrics.domains.slice(0, 5).map(d => `${d.name}: ${d.score}`).join('\n');
      const text = [
        'ITM O*NET PROFILER REPORT',
        '',
        `Generated: ${payload.timestamp}`,
        `Stage: ${payload.metrics.stage}`,
        `Lead shape: ${payload.metrics.leadShape}${payload.metrics.lean ? ` leaning ${payload.metrics.lean}` : ''}`,
        '',
        `I index: ${payload.metrics.I}`,
        `T index: ${payload.metrics.T}`,
        `M index: ${payload.metrics.M}`,
        '',
        `Judgment: ${payload.metrics.judgment}`,
        `Breadth: ${payload.metrics.breadth}`,
        `Integration: ${payload.metrics.integration}`,
        `AI leverage: ${payload.metrics.aiLeverage}`,
        '',
        'Top wells',
        topDomains,
        '',
        `Growth goal: ${payload.goal}`,
        '',
        `Uploaded files: ${payload.uploadedFiles.join(', ') || 'None'}`,
        '',
        'Note: These are profile indices, not validated population percentiles.'
      ].join('\n');
      downloadFile('itm_onet_profile_report.txt', text, 'text/plain');
    }

    function showValidation(message) {
      const box = qs('#validationMessage');
      box.textContent = message;
      box.classList.remove('hidden');
    }

    function hideValidation() {
      qs('#validationMessage').classList.add('hidden');
      qs('#validationMessage').textContent = '';
    }

    function clearResults() {
      state.lastResults = null;
      qs('#resultsEmpty').classList.remove('hidden');
      qs('#resultsContent').classList.add('hidden');
      ['#scoreI', '#scoreT', '#scoreM', '#judgmentValue', '#breadthValue', '#integrationValue', '#aiValue'].forEach(sel => {
        qs(sel).textContent = '0';
      });
      ['#meterI', '#meterT', '#meterM'].forEach(sel => {
        qs(sel).style.width = '0%';
      });
      qs('#summaryBox').innerHTML = '';
      qs('#riskBox').innerHTML = '';
      qs('#domainList').innerHTML = '';
      qs('#recommendationGrid').innerHTML = '';
      qs('#matchList').innerHTML = '';
      qs('#matchStatus').className = 'status warn';
      qs('#matchStatus').textContent = uploadedHas(['Occupation Data.txt', 'Knowledge.txt', 'Skills.txt', 'Work Activities.txt'])
        ? 'Run the questionnaire to view O*NET occupation matches.'
        : 'Upload official O*NET files to enable occupation matching.';
      qs('#copyNotice').style.display = 'none';
    }

    function wireEvents() {
      qs('#analyzeBtn').addEventListener('click', () => {
        const answers = getAnswers();
        const validation = validateAnswers(answers);
        if (!validation.ok) {
          showValidation(`Please answer all items. ${validation.missing.length} response(s) are still missing.`);
          return;
        }
        hideValidation();
        renderResults(answers);
      });

      qs('#fillDemoBtn').addEventListener('click', () => {
        setAnswers(DEMO_PROFILE);
      });

      qs('#resetBtn').addEventListener('click', () => {
        qsa('input[type="radio"]').forEach(el => { el.checked = false; });
        clearLocal();
        clearResults();
        updateProgress();
        hideValidation();
      });

      qs('#onetFiles').addEventListener('change', async (e) => {
        await handleFiles(e.target.files);
      });

      qs('#clearFilesBtn').addEventListener('click', () => {
        qs('#onetFiles').value = '';
        clearFiles();
      });

      qs('#downloadJsonBtn').addEventListener('click', downloadJsonReport);
      qs('#downloadTxtBtn').addEventListener('click', downloadTextReport);
    }

    renderAll();
    loadLocal();
    wireEvents();

    function restoreBundledData() {
      if (!window.ONET_DATA) return false;
      for (const [filename, text] of Object.entries(window.ONET_DATA)) {
        state.parsed[filename] = parseTsv(text);
      }
      return true;
    }

    async function initBundled() {
      if (window.ONET_DATA) {
        qs('#uploadStatus').className = 'status warn';
        qs('#uploadStatus').textContent = 'Loading bundled O*NET database...';
        await new Promise(r => setTimeout(r, 50));
        restoreBundledData();
        updateUploadStatus();
        if (state.lastResults) renderOccupationMatches(state.lastResults.answers);
      } else {
        updateUploadStatus();
      }
    }
    initBundled();
  
