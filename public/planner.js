import { decimal, empty, head, heading, html, int, label, meter, metric, notice, opt, status, strategies } from './components.js';

export function planner(data, state) {
  return `<div class="stack">
    ${heading('Research planner','Allocate investigation time across evidence gaps and applicant eligibility checks.')}
    ${notice('<p><strong>Hypothetical task costs.</strong> Planned work estimates coverage. An eligibility check stays pending until applicant evidence verifies it.</p>')}
    <form id="plan-form" class="panel form-panel form-grid">
      <label>Fit budget (min)<input name="fit" type="number" min="0" max="600" required value="${html(state.fit)}"></label>
      <label>Eligibility budget (min)<input name="eligibility" type="number" min="0" max="600" required value="${html(state.eligibility)}"></label>
      <label>Support mode<select name="mode">${opt('cash','Cash',state.mode)}${opt('in_kind','In-kind',state.mode)}</select></label>
      <label>Top k<input name="k" type="number" min="1" max="${data.prospects.length}" required value="${html(state.k)}"></label>
      <label>Fit research strategy<select name="strategy">${Object.entries(strategies).map(([key, name]) => opt(key,name,state.strategy)).join('')}</select></label>
      <button class="primary" type="submit">Calculate plan</button>
    </form>
    <div id="plan-state" role="status" aria-live="polite" class="sr-only"></div>
    <div id="plan-output" class="stack"></div>
  </div>`;
}

function tasks(plan, catalog, orgs, kind) {
  if (!plan.tasks.length) return `<div class="panel-body">${empty('No tasks fit the current budget and selection criteria.')}</div>`;
  return `<div class="table-scroll"><table aria-label="${kind} research tasks"><thead><tr><th>Investigation</th><th class="right">Base time</th></tr></thead>
    <tbody>${plan.tasks.map(id => {
      const task = catalog[id];
      const targetNames = [...new Set((kind === 'Fit' ? task.fit.map(target => target.organization) : task.eligibility))]
        .map(org => orgs[org]?.name ?? org).join(', ');
      return `<tr><td><div class="task-title">${html(targetNames)}</div><div class="task-meta">${html(task.description)}</div>
       <div class="task-meta">${task.dependencies.map(label).map(html).join(' · ')}</div></td>
       <td class="task-time mono">${task.minutes} min</td></tr>`;
    }).join('')}</tbody></table></div>`;
}

function setup(plan, minutes) {
  const deps = plan.setup_dependencies;
  const time = deps.reduce((sum, name) => sum + minutes[name], 0);
  return `<div class="panel-foot duration"><span><strong>${time} min</strong> shared setup</span>
    ${deps.length ? `<span>${deps.map(dep => `${html(label(dep))} (${minutes[dep]} min)`).join(' · ')}</span>` : ''}</div>`;
}

function coverage(plan, orgs) {
  if (!plan.covered_targets.length) return '';
  return `<details class="panel-foot caption"><summary>Inspect ${plan.covered_targets.length} distinct evidence targets</summary>
    <ul>${plan.covered_targets.map(target => `<li>${html(orgs[target.organization]?.name ?? target.organization)} · ${html(label(target.criterion))}</li>`).join('')}</ul></details>`;
}

function experiment(data) {
  const run = data.experiments.find(row => row.budget === 120);
  const methods = [['density','Coverage per minute'],['greedy','Greedy coverage'],['endpoint','Endpoint sensitivity'],
    ['range','Largest range'],['random_10_seeds','Random (10 seeds)']];
  const max = Math.max(...methods.map(([name]) => run.strategies[name].rank_span_reduction.mean));
  return `<section class="panel experiment">${head('Phase 3 experiment','120-minute fit budget · 12 hypothetical resolution worlds')}
    <div class="panel-body stack">
      <p class="caption">Mean reduction in summed rank spans</p>
      <div class="experiment-grid" role="list" aria-label="Simulated strategy comparison">${methods.map(([key, name]) => {
        const value = run.strategies[key].rank_span_reduction.mean;
        return `<div class="experiment-row" role="listitem"><span>${name}</span>${meter(value / max, key !== 'density')}<strong class="bar-value mono">${decimal(value,2)}</strong></div>`;
      }).join('')}</div>
      <p class="caption">The experiment assumes each completed task fully resolves its targets. The cost-aware plan resolved a mean of ${decimal(run.strategies.density.membership_ambiguity_reduction.mean,2)} top-five memberships.</p>
    </div>
  </section>`;
}

export function renderPlan(data, result, strategy) {
  const orgs = Object.fromEntries(data.prospects.map(row => [row.id, row]));
  const plan = result.strategies[strategy] ?? result.strategies.auto;
  const elig = result.eligibility_summary;
  const zeroEligible = data.eligibility[result.mode].eligible ?? 0;
  const options = Object.entries(strategies).filter(([key]) => (key !== 'auto' || plan.strategy === 'exact') && result.strategies[key]);
  const comparison = options.map(([key, name]) => {
    const row = result.strategies[key];
    return `<tr data-strategy="${key}" data-selected="${plan.strategy === result.strategies[key].strategy}"><td>${name}</td><td class="right mono">${row.used_minutes}</td><td class="right mono">${int(row.coverage_points)}</td></tr>`;
  }).join('');
  return `<div class="stats" aria-label="Plan summary">
      ${metric('Fit time planned', `${plan.used_minutes} / ${plan.budget_minutes}`, `${plan.unused_minutes} min remaining`, 'emphasis')}
      ${metric('Distinct fit targets',plan.covered_targets.length,`${plan.tasks.length} selected investigations`)}
      ${metric('Eligibility time planned',`${elig.used_minutes} / ${elig.budget_minutes}`,`${elig.unused_minutes} min remaining`)}
      ${metric('Confirmed eligible',zeroEligible,`${label(result.mode)} · ${data.prospects.length} prospects`,'warning')}
    </div>
    <div class="columns">
      <div class="stack">
        <section class="panel">
          ${head('Fit research', `Top ${result.k} · ${strategies[plan.strategy] ?? 'Exact coverage'}`,`<span class="tag mono">${int(plan.coverage_points)} pts</span>`)}
          ${tasks(plan,result.tasks,orgs,'Fit')}${setup(plan,result.setup_minutes)}${coverage(plan,orgs)}
        </section>
        <section class="panel">
          ${head('Eligibility research', 'Applicant-specific checks for prospects with unknown status.', status('unknown',`${elig.covered_targets.length} checks`))}
          ${tasks(elig,result.tasks,orgs,'Eligibility')}${setup(elig,result.setup_minutes)}
        </section>
      </div>
      <div class="stack">
        <section class="panel">
          ${head('Strategy comparison',`Same ${plan.budget_minutes}-minute fit budget and task catalog`)}
          <div class="table-scroll"><table aria-label="Strategy comparison"><thead><tr><th>Strategy</th><th class="right">Min</th><th class="right">Points</th></tr></thead><tbody>${comparison}</tbody></table></div>
          <p class="panel-foot caption"><strong>Objective:</strong> cover distinct utility ranges that could affect the top-k cutoff, weighted by their width and potential rivals. Eligibility coverage is counted in checks.</p>
          ${result.excluded.length ? `<p class="panel-foot caption">${result.excluded.length} confirmed ineligible for ${html(label(result.mode).toLowerCase())} and excluded from fit planning.</p>` : ''}
        </section>
        ${experiment(data)}
      </div>
    </div>`;
}
