import { citations, decimal, empty, forecast, head, heading, html, interval, label, meter, metric, notice, opt, pct, status } from './components.js';

export function overview(data) {
  const total = data.prospects.length;
  const shortlist = data.shortlist;
  const eligible = data.eligibility.cash.eligible ?? 0;
  return `<div class="stack">
    ${heading('Campaign overview','Reviewed InnovateATL evidence for sponsorship fit, eligibility and further research.')}
    ${notice('<p><strong>No confirmed eligible prospects.</strong> Cash and in-kind outreach eligibility remains unverified or ineligible for this snapshot.</p>')}
    <div class="stats" aria-label="Campaign metrics">
      ${metric('Prospects',total,'InnovateATL campaign','emphasis')}
      ${metric('Reviewed claims',data.claims,'Accepted ledger claims')}
      ${metric('Source documents',data.documents,'Distinct documents')}
      ${metric('Confirmed eligible',eligible,'Cash and in-kind','warning')}
    </div>
    <div class="columns">
      <section class="panel">${head('Evidence coverage','Prospects with a reviewed assessment, by criterion')}
        <div class="panel-body coverage-grid">
          ${data.criteria.map(row => `<span>${html(label(row.id))}</span>${meter(row.reviewed / total)}<span class="mono">${row.reviewed}/${total}</span>`).join('')}
        </div>
      </section>
      <section class="panel">${head('Eligibility distribution','Applicant-specific, by support mode')}
        <div class="table-scroll"><table aria-label="Eligibility distribution"><thead><tr><th>Mode</th><th>Eligible</th><th>Unknown</th><th>Ineligible</th></tr></thead>
        <tbody>${Object.entries(data.eligibility).map(([mode,x]) => `<tr><th scope="row">${label(mode)}</th><td class="mono">${x.eligible ?? 0}</td>
          <td>${status('unknown',x.unknown ?? 0)}</td><td>${status('ineligible',x.ineligible ?? 0)}</td></tr>`).join('')}</tbody></table></div>
      </section>
      <section class="panel">${head('Top-five membership','Attainable over the full fit uncertainty box')}
        <div class="panel-body stack">
          <div class="tags">${status('possible',`${shortlist.possible.length} possible`)} ${status('guaranteed',`${shortlist.guaranteed.length} guaranteed`)}</div>
          <p class="caption">Each candidate can have a different set of utility values at its rank extrema. Membership includes cutoff ties.</p>
          <a href="#uncertainty">Inspect rank bounds ↗</a>
        </div>
      </section>
      <section class="panel">${head('Snapshot limitations',`Evidence as of ${data.date}`)}
        <div class="panel-body stack"><p class="caption">Assessments use public organizational sources and reviewer judgments. Coverage varies by criterion. Applicant eligibility requires current, applicant-specific evidence.</p>
        <p class="caption">Fit scores summarize the documented campaign policy. No sponsorship outcomes were observed in this snapshot.</p></div>
      </section>
    </div>
  </div>`;
}

const fields = [
  ['name','Organization'],['segment','Category'],['score','Fit score'],['rank','Rank'],
  ['best','Best'],['worst','Worst'],['coverage','Coverage'],['cash','Cash'],['in_kind','In-kind'],['prior','Prior event'],
];
const sortValue = (row, key) => key === 'best' ? row.range[0] : key === 'worst' ? row.range[1]
  : ['cash','in_kind'].includes(key) ? row.modes[key].state : row[key];

export function prospectShell(data, state) {
  const categories = [...new Set(data.prospects.map(row => row.segment))].sort();
  return `<div class="stack">
    ${heading('Prospects','Compare campaign fit, reviewed evidence and applicant eligibility across 25 organizations.')}
    <div class="panel form-panel split-toolbar">
      <label class="wide">Find organization<input id="prospect-search" type="search" value="${html(state.search)}" placeholder="Search organizations"></label>
      <label>Category<select id="prospect-category">${opt('all','All categories',state.category)}${categories.map(key=>opt(key,label(key),state.category)).join('')}</select></label>
      <label>Cash eligibility<select id="prospect-eligibility">${[['all','All states'],['eligible','Eligible'],['unknown','Unknown'],['ineligible','Ineligible']].map(([key,name])=>opt(key,name,state.eligibility)).join('')}</select></label>
    </div>
    <div class="columns prospect-grid"><section id="prospect-table" class="panel"></section><aside id="prospect-detail" class="panel"></aside></div>
  </div>`;
}

export function prospectRows(data, state) {
  const search = state.search.trim().toLocaleLowerCase();
  const rows = data.prospects.filter(row =>
    row.name.toLocaleLowerCase().includes(search) &&
    (state.category === 'all' || row.segment === state.category) &&
    (state.eligibility === 'all' || row.modes.cash.state === state.eligibility)
  );
  rows.sort((a,b)=>{
    const x=sortValue(a,state.sort), y=sortValue(b,state.sort);
    return state.direction * (typeof x === 'string' ? x.localeCompare(y) : Number(x)-Number(y)) || a.name.localeCompare(b.name);
  });
  if (!rows.some(row => row.id === state.active)) state.active = rows[0]?.id ?? '';
  return head('Prospect register',`${rows.length} of ${data.prospects.length} organizations · select a row to inspect evidence`) +
    (rows.length ? `<div class="table-scroll prospect-scroll" tabindex="0" role="region" aria-label="Scrollable prospect table"><table class="prospect-table" aria-label="Prospects">
      <thead><tr>${fields.map(([key,name])=>`<th scope="col"${state.sort === key ? ` aria-sort="${state.direction === 1 ? 'ascending' : 'descending'}"` : ''}>
        <button class="sort" type="button" data-sort="${key}">${name}${state.sort===key ? ` <span aria-hidden="true">${state.direction===1?'↑':'↓'}</span>` : ''}</button></th>`).join('')}</tr></thead>
      <tbody>${rows.map(row=>`<tr data-selected="${row.id===state.active}"><td><button class="table-button" type="button" data-prospect="${row.id}" aria-pressed="${row.id===state.active}">${html(row.name)}</button></td>
      <td>${html(label(row.segment))}</td><td class="mono">${decimal(row.score)}</td><td class="mono">${row.rank}</td>
      <td class="mono">${row.range[0]}</td><td class="mono">${row.range[1]}</td><td class="mono">${pct(row.coverage)}</td>
      <td>${status(row.modes.cash.state)}</td><td>${status(row.modes.in_kind.state)}</td><td>${row.prior ? status('verified','Documented') : '—'}</td></tr>`).join('')}</tbody>
    </table></div>` : `<div class="panel-body">${empty('No prospects match these filters.')}</div>`);
}

export function prospectDetail(data, active) {
  const row = data.prospects.find(person=>person.id===active);
  if (!row) return head('Evidence inspector') + `<div class="panel-body">${empty('Select a prospect to inspect its evidence.')}</div>`;
  const nodes = Object.fromEntries(data.graph.nodes.map(node=>[node.id,node.name]));
  const relationships = data.graph.edges.filter(edge=>edge.source===active || edge.target===active);
  return head(row.name,label(row.segment),status(row.prior?'verified':'neutral',row.prior?'Prior event':'No prior-event record')) +
    `<div class="panel-body details">
      <div class="tags"><span class="tag mono">Fit ${decimal(row.score)}</span><span class="tag mono">Rank ${row.rank}</span><span class="tag mono">${pct(row.coverage)} assessed weight</span></div>
      <p class="caption">Utility intervals and rationales are reviewer judgments. Linked sources support the underlying claims.</p>
      ${Object.entries(row.criteria).map(([key,item])=>`<section class="detail-row">
        <header><h3>${html(label(key))}</h3>${status(item.status==='assessed'?'reviewed':item.status,item.status==='assessed'?'Reviewer assessment':label(item.status))}</header>
        ${forecast(item.utility)}
        <p>${html(item.rationale)}</p>
        ${item.citations.length ? citations(item.citations) : '<p>Missing reviewed source evidence.</p>'}
      </section>`).join('')}
      <section class="detail-row"><h3>Eligibility routes</h3>
        ${Object.entries(row.modes).map(([mode,item])=>`<div class="tags"><strong>${label(mode)}</strong>${status(item.state)}</div>
          ${Object.entries(item.routes).map(([key,route])=>`<div class="caption">${html(label(key))} · ${label(route.state)}${citations(route.citations)}</div>`).join('')}`).join('')}
      </section>
      <section class="detail-row"><header><h3>Documented relationships</h3>
        <button type="button" class="text-button" data-graph-from="${row.id}">Open in graph ↗</button></header>
        ${relationships.length ? relationships.map(edge=>`<div><p>${html(nodes[edge.source])} · ${html(label(edge.type))} · ${html(nodes[edge.target])}</p>${citations(edge.citations)}</div>`).join('') : '<p>No connected relationship is documented for this organization in the snapshot.</p>'}
      </section>
    </div>`;
}

const groupNames = ['ATDC geography and Blank Foundation capacity','ATDC and CEISMC history with Comcast capacity','Delta, Cox and Delta Community capacity'];

export function uncertaintyShell(data,state) {
  return `<div class="stack">
    ${heading('Uncertainty','Explore exact rank intervals and compare them against a hypothetical joint resolution.')}
    ${notice('<p>These are attainable bounds at fixed weights. Different organizations may reach their extrema under different utility realizations. This view has no probability estimates.</p>')}
    <form id="scenario-form" class="panel form-panel scenario-form">
      <label>Top k<input name="k" required type="number" min="1" max="${data.prospects.length}" value="${state.k}"></label>
      <label>Joint scenario<select name="group">${opt(-1,'Full interval baseline',state.group)}${groupNames.map((name,i)=>opt(i,name,state.group)).join('')}</select></label>
      <label>Fix selected cells at<select name="setting">${['low','center','high'].map(key=>opt(key,label(key),state.setting)).join('')}</select></label>
      <button class="primary" type="submit">Compare bounds</button>
    </form>
    <div id="uncertainty-status" class="sr-only" role="status"></div>
    <div id="uncertainty-output" class="stack"></div>
  </div>`;
}

export function uncertaintyOutput(data, response, group) {
  const base = response.baseline, scene = response.scenario, total=data.prospects.length;
  const focus = response.presets.find(row=>row.id===Number(group));
  const orgs = Object.fromEntries(data.prospects.map(row=>[row.id,row.name]));
  const names = ids => ids.map(key=>html(orgs[key])).join(', ');
  const rowPlot = (record, id, scenario) => {
    const row = record.bounds[id], nominal = record.nominal_ranks[id];
    const membership = record.guaranteed.includes(id) ? 'guaranteed' : record.possible.includes(id) ? 'possible' : 'neutral';
    return `${interval(row.rank[0],nominal,row.rank[1],total,scenario,1)}
      <div class="rank-label numeric">${row.rank[0]}–${row.rank[1]} · nominal ${nominal}
      ${status(membership, membership === 'neutral' ? 'Outside top k' : label(membership))}</div>`;
  };
  return `
    <div class="stats" aria-label="Top-k statistics">
      ${metric('Possible · baseline',base.possible.length,`Top ${base.top_k}, ties included`,'emphasis')}
      ${metric('Guaranteed · baseline',base.guaranteed.length,'Under any feasible realization')}
      ${metric('Possible · scenario',scene?.possible.length ?? '—','After fixing selected cells','warning')}
      ${metric('Guaranteed · scenario',scene?.guaranteed.length ?? '—','Under any remaining realization')}
    </div>
    <div class="columns">
     <section class="panel">${head('Attainable rank intervals','Dot = nominal competition rank · line = attainable interval')}
      <div class="table-scroll rank-scroll" tabindex="0" role="region" aria-label="Scrollable rank intervals"><table class="rank-table" aria-label="Attainable rank intervals">
       <thead><tr><th>Organization</th><th>Baseline</th>${scene?'<th>Hypothetical</th>':''}</tr></thead><tbody>
       ${data.prospects.map(row=>`<tr><td class="table-name">${html(row.name)}</td>
        <td>${rowPlot(base,row.id,false)}</td>
        ${scene?`<td>${rowPlot(scene,row.id,true)}</td>`:''}</tr>`).join('')}
       </tbody></table></div></section>
      <div class="stack">
       <section class="panel">${head('Scenario evidence',scene?'Selected utilities fixed for comparison only':'Select a joint scenario to fix multiple utilities.',scene?status('hypothetical','Hypothetical'):'')}
        <div class="panel-body details">${scene ? scene.fixed.map(target=>`<div class="detail-row"><header><h3>${html(orgs[target.organization])}</h3><span class="tag mono">${decimal(target.utility,2)}</span></header>
           <p>${html(label(target.criterion))}</p>${forecast(data.prospects.find(row=>row.id===target.organization).criteria[target.criterion].utility)}</div>`).join('')
          : '<p class="caption">The baseline uses the original reviewed utility intervals. Prospect details show each interval and its sources.</p>'}
        </div>
       </section>
       <section class="panel">${head('Collective-only changes','Membership changes that no proper subset of a group can produce.')}
        <div class="panel-body details">${(focus?[focus]:response.presets).map(row=>`<div class="detail-row"><h3>${html(groupNames[row.id])}</h3>
          <p>${row.collective_only.length ? `Collective-only at top ${base.top_k}: ${names(row.collective_only)}.` : `No collective-only witness at top ${base.top_k} for this group.`}</p>
          ${Object.entries(row.witnesses).map(([org,settings])=>`<p>${html(orgs[org])} · ${settings.map(label).join(' / ')} in source target order.</p>`).join('')}</div>`).join('')}
        </div>
       </section>
      </div>
    </div>`;
}
