import { execFileSync } from 'node:child_process';
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const pilot='examples/innovateatl-phase2.json';
const catalog='examples/phase3/pilot-tasks.json';
function python(...args) {
  return JSON.parse(execFileSync(process.env.PYTHON || 'python',['-m','sponsorgraph.cli',...args],{encoding:'utf8'}));
}
async function go(page, route, heading) {
  await page.getByRole('navigation',{name:'Workspace'}).getByRole('link',{name:route,exact:true}).click();
  await expect(page.getByRole('heading',{level:1,name:heading ?? route,exact:true})).toBeVisible();
}

test('the overview reflects the reviewed snapshot and explains the eligibility gap',async({page})=>{
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Fit research',exact:true})).toBeVisible();
  await go(page,'Overview','Campaign overview');
  const stats=page.getByLabel('Campaign metrics');
  for (const count of ['25','176','60','0']) await expect(stats.getByText(count,{exact:true})).toBeVisible();
  await expect(page.getByText('No confirmed eligible prospects.')).toBeVisible();
  await expect(page.getByRole('table',{name:'Eligibility distribution'}).getByRole('row').nth(1)).toContainText('22');
  await expect(page.getByText('25 possible',{exact:true})).toBeVisible();
  await expect(page.getByText('0 guaranteed',{exact:true})).toBeVisible();
  await expect(page.getByText('Evidence as of 2026-11-30')).toBeVisible();
});

test('prospect filtering, sorting and original citations',async({page})=>{
  await page.goto('/#prospects');
  const table=page.getByRole('table',{name:'Prospects',exact:true});
  await expect(table.getByRole('row')).toHaveCount(26);
  await table.getByRole('button',{name:'Rank',exact:true}).click();
  await expect(table.getByRole('row').nth(1)).toContainText('PNC');
  await page.getByLabel('Find organization').fill('Cox');
  await expect(table.getByRole('row')).toHaveCount(2);
  await expect(page.getByRole('heading',{name:'Cox Enterprises'})).toBeVisible();
  const detail=page.locator('#prospect-detail');
  await expect(detail.getByText('Missing reviewed source evidence.').first()).toBeVisible();
  const source=detail.getByRole('link',{name:'coxenterprises.com'}).first();
  await expect(source).toHaveAttribute('href',/^https:\/\/www\.coxenterprises\.com\//);
  await expect(source).toHaveAttribute('rel','noopener noreferrer');
  await page.getByLabel('Cash eligibility').selectOption('eligible');
  await expect(page.getByText('No prospects match these filters.')).toBeVisible();
});

test('select graph nodes and edges, highlight cited paths, filter, zoom and reset',async({page})=>{
  await page.goto('/#graph');
  const stage=page.locator('#graph-stage');
  const map=stage.locator('svg');
  await expect(map).toHaveAttribute('data-edge-count','18');
  await stage.locator('[data-graph-node="ceismc"]').focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading',{name:'Georgia Tech CEISMC'})).toBeVisible();
  await page.getByRole('button',{name:'Highlight documented paths'}).click();
  await expect(stage.locator('.graph-edge.highlighted')).not.toHaveCount(0);
  await stage.locator('[data-graph-edge="ceismc-prior-campaign"]').focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading',{name:'Relationship evidence'})).toBeVisible();
  await expect(page.locator('#graph-detail a')).toHaveAttribute('href',/ceismc\.gatech\.edu/);
  await page.getByLabel('Relationship type').selectOption('participated_in');
  await expect(map).toHaveAttribute('data-edge-count','6');
  await page.getByRole('button',{name:'Zoom in'}).click();
  await expect(map).not.toHaveAttribute('viewBox','0 0 1100 625');
  await stage.focus();
  const before=await map.getAttribute('viewBox');
  await page.keyboard.press('ArrowLeft');
  await expect(map).not.toHaveAttribute('viewBox',before);
  await page.getByRole('button',{name:'Reset view'}).click();
  await expect(map).toHaveAttribute('viewBox','0 0 1100 625');
  await page.getByLabel('Node type').selectOption('campaign');
  await expect(map).toHaveAttribute('data-edge-count','0');
});

test('hypothetical utility scenarios keep Python bounds and the original snapshot isolated',async({page,request})=>{
  const reference=python('joint',pilot,'innovateatl','--ledger','--top-k','15');
  const response=await request.get('/api/analyze?view=uncertainty&k=15&group=-1');
  const baseline=(await response.json()).baseline;
  for (const key of ['bounds','possible','guaranteed','nominal','nominal_ranks']) expect(baseline[key]).toEqual(reference[key]);
  expect(baseline.nominal_ranks.bofa).toBe(baseline.nominal_ranks.mailchimp);
  expect(baseline.nominal).toEqual(expect.arrayContaining(['bofa','mailchimp']));
  await page.goto('/#uncertainty');
  await expect(page.getByRole('heading',{name:'Attainable rank intervals'})).toBeVisible();
  await page.getByLabel('Joint scenario').selectOption('1');
  await page.getByRole('button',{name:'Compare bounds'}).click();
  await expect(page.getByRole('columnheader',{name:'Hypothetical'})).toBeVisible();
  await expect(page.getByText(/Collective-only at top 5:.*CREATE-X/)).toBeVisible();
  await expect(page.getByLabel('Top-k statistics').getByText('25',{exact:true}).first()).toBeVisible();
  const again=await request.get('/api/analyze?view=uncertainty&k=15');
  expect((await again.json()).baseline).toEqual(baseline);
  await page.getByLabel('Joint scenario').selectOption('-1');
  await page.getByRole('button',{name:'Compare bounds'}).click();
  await expect(page.getByRole('columnheader',{name:'Hypothetical'})).toHaveCount(0);
});

test('budget, task selection, overlap, setup and eligibility agree with the Python CLI',async({page,request})=>{
  const expected=python('plan',pilot,'innovateatl','--ledger','--mode','cash','--catalog',catalog,'--top-k','5','--fit-budget','120','--eligibility-budget','60');
  const response=await request.get('/api/analyze?view=plan&mode=cash&k=5&fit=120&eligibility=60');
  const result=await response.json();
  const plan=result.strategies.auto;
  expect(plan).toEqual(expected.fit_research.plan);
  expect(result.eligibility_summary.tasks).toEqual(expected.eligibility_research.tasks);
  expect(result.excluded).toEqual(expected.fit_pool_exclusions);
  for (const row of [plan,result.eligibility_summary,...Object.values(result.strategies)]) {
    expect(row.used_minutes).toBeLessThanOrEqual(row.budget_minutes);
    const baseTime=row.tasks.reduce((sum,id)=>sum+result.tasks[id].minutes,0);
    const setup=new Set(row.tasks.flatMap(id=>result.tasks[id].dependencies));
    expect(row.used_minutes).toBe(baseTime+[...setup].reduce((sum,key)=>sum+result.setup_minutes[key],0));
    expect(new Set(row.covered_targets.map(x=>JSON.stringify(x))).size).toBe(row.covered_targets.length);
  }
  const protectedRequest=await request.get('/api/analyze?view=plan&fit=601');
  expect(protectedRequest.status()).toBe(400);

  await page.goto('/');
  await expect(page.getByLabel('Plan summary').getByText('114 / 120',{exact:true})).toBeVisible();
  await expect(page.getByRole('table',{name:'Fit research tasks'}).getByRole('row')).toHaveCount(plan.tasks.length+1);
  await page.getByLabel('Fit budget (min)').fill('0');
  await page.getByLabel('Eligibility budget (min)').fill('0');
  await page.getByLabel('Support mode').selectOption('in_kind');
  await page.getByLabel('Fit research strategy').selectOption('range');
  await page.getByRole('button',{name:'Calculate plan'}).click();
  await expect(page.getByLabel('Plan summary').getByText('0 / 0',{exact:true})).toHaveCount(2);
  await expect(page.getByLabel('Plan summary').getByText('In-kind · 25 prospects')).toBeVisible();
  await expect(page.getByText('No tasks fit the current budget and selection criteria.')).toHaveCount(2);
});

test('mobile controls are reachable without page overflow and core views meet axe checks',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Fit research',exact:true})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  for (const [route,heading] of [['Research planner','Research planner'],['Prospects','Prospects'],['Evidence graph','Evidence graph'],['Uncertainty','Uncertainty'],['Overview','Campaign overview']]) {
    await go(page,route,heading);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
    expect(audit.violations.map(rule=>({id:rule.id,targets:rule.nodes.map(node=>node.target)}))).toEqual([]);
  }
});
