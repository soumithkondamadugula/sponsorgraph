const glyphs = {
  overview:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  prospects:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 9v11M3 14h18"/>',
  graph:'<circle cx="5" cy="17" r="2.5"/><circle cx="18.5" cy="17" r="2.5"/><circle cx="12" cy="5" r="2.5"/><path d="m6.5 14.7 4-7.4m3.1.1 3.8 7.3M7.5 17h8.5"/>',
  uncertainty:'<path d="M5 5h12m-12-2v4m12-4v4m-5 5h9m-9-2v4m9-4v4M3 19h12m-12-2v4m12-4v4"/>',
  planner:'<path d="M4 4v16h16M8 15l4-5 3 2 5-7m-4 0h4v4"/>',
  warning:'<path d="M12 3 2.8 20h18.4L12 3Zm0 6v4m0 3v.5"/>',
  arrow:'<path d="M5 12h13m-5-5 5 5-5 5"/>',
};
export const icon = name => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${glyphs[name]}</svg>`;
const escapes = {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'};
export const html = value => String(value ?? '').replace(/[&<>"']/g, character => escapes[character]);
export const int = value => new Intl.NumberFormat('en-US').format(value);
export const pct = value => `${Math.round(value * 100)}%`;
export const decimal = (value, precision = 3) => Number(value).toFixed(precision);

const labels = {
  geographic_relevance:'Geographic relevance', mission_alignment:'Mission alignment',
  sponsorship_history:'Sponsorship history', sponsorship_capacity:'Sponsorship capacity',
  outreach_accessibility:'Outreach accessibility', cash:'Cash', in_kind:'In-kind',
  organization:'Organization', campaign:'Campaign', participated_in:'Participated in',
  partnered_with:'Partnered with', hosted_by:'Hosted by', sponsored:'Sponsored',
  confirmed_negative:'Confirmed negative', documented_link:'Documented link', partner_connection:'Partner path',
  award_archives:'Award archive review', applicant_facts:'Applicant facts', guidelines:'Guidelines review',
};
export const label = key => labels[key?.replaceAll('-', '_')] ?? (key ? key.replaceAll(/[_-]/g, ' ').replace(/^./, c => c.toUpperCase()) : 'Unclassified');
export const strategies = {
  auto:'Automatic (cost-aware)', density:'Coverage per minute', greedy:'Greedy coverage',
  range:'Largest utility range', endpoint:'Endpoint sensitivity', random:'Random order',
};
export const selected = (a, b) => String(a) === String(b) ? ' selected' : '';
export const opt = (value, text, current) => `<option value="${html(value)}"${selected(value,current)}>${html(text)}</option>`;
export const heading = (title, description, aside = '') => `<div class="page-head"><div><h1 tabindex="-1">${html(title)}</h1><p>${html(description)}</p></div>${aside}</div>`;
export const head = (title, description = '', aside = '') => `<header class="panel-head"><div><h2>${html(title)}</h2>${description ? `<p>${html(description)}</p>` : ''}</div>${aside}</header>`;
export const status = (kind, text = label(kind)) => `<span class="status ${html(kind)}">${html(text)}</span>`;
export const notice = text => `<div class="notice">${icon('warning')}<div>${text}</div></div>`;
export const empty = text => `<p class="empty">${html(text)}</p>`;
export const metric = (title, value, unit, style = '') => `<div class="metric ${style}"><span class="metric-label">${html(title)}</span><strong class="numeric">${html(value)}</strong><small>${html(unit)}</small></div>`;
export const meter = (value, muted = false) => `<span class="meter${muted ? ' subdued-meter' : ''}" aria-hidden="true"><i style="width:${value * 100}%"></i></span>`;
export function interval(low, center, high, maximum = 1, scenario = false, minimum = 0) {
  const relative = value => 100 * (value - minimum) / Math.max(1, maximum - minimum);
  return `<span class="interval${scenario ? ' scenario' : ''}" aria-hidden="true"><i class="band" style="left:${relative(low)}%;width:${relative(high)-relative(low)}%"></i><i class="point" style="left:${relative(center)}%"></i></span>`;
}
export function citations(items) {
  if (!items.length) return '';
  return `<ul class="citations">${items.map(item => {
    const url = new URL(item.source_url);
    const link = ['https:', 'http:'].includes(url.protocol) ? `<a href="${html(url.href)}" target="_blank" rel="noopener noreferrer">${html(url.hostname.replace(/^www\./, ''))} <span aria-hidden="true">↗</span></a>` : '';
    return `<li>${link} <small>· ${html(label(item.source_type))} source · ${html(item.observed_on)}</small><p>${html(item.statement)}</p></li>`;
  }).join('')}</ul>`;
}
export function forecast(score) {
  return `${interval(score.low, score.center, score.high)}<div class="rank-label mono">Low ${decimal(score.low,2)} · Center ${decimal(score.center,2)} · High ${decimal(score.high,2)}</div>`;
}
export async function request(params) {
  const response = await fetch(`/api/analyze?${new URLSearchParams(params)}`);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The analysis request failed.');
  return data;
}
export const errorBlock = message => `<div class="notice error" role="alert">${icon('warning')}<div>${html(message)}</div></div>`;
