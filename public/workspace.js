import { errorBlock, html, icon, request } from './components.js';
import { planner, renderPlan } from './planner.js';
import { overview, prospectShell, prospectRows, prospectDetail, uncertaintyShell, uncertaintyOutput } from './views.js';
import { graphShell, drawGraph, attachPan, zoomGraph } from './graph.js';

const names = {
  overview:'Overview', prospects:'Prospects', graph:'Evidence graph',
  uncertainty:'Uncertainty', planner:'Research planner',
};
const state = {
  page:'planner',
  plan:{fit:120,eligibility:60,k:5,mode:'cash',strategy:'auto'},
  uncertainty:{k:5,group:-1,setting:'low'},
  prospects:{search:'',category:'all',eligibility:'all',sort:'rank',direction:1,active:'delta-cu'},
  graph:{nodeType:'all',edgeType:'all',isolates:false,activeNode:'innovateatl-2026',activeEdge:'',highlight:false,x:0,y:0,zoom:1},
};
let data;
let generation=0;
const main = document.getElementById('workspace');
const nav = document.getElementById('navigation');
const graph = state.graph;
const qs = id => document.getElementById(id);

function updateProspects() {
  const table=qs('prospect-table');
  const previous=table.querySelector('.prospect-scroll');
  const position=[previous?.scrollTop ?? 0,previous?.scrollLeft ?? 0];
  table.innerHTML=prospectRows(data,state.prospects);
  const next=table.querySelector('.prospect-scroll');
  if (next) [next.scrollTop,next.scrollLeft]=position;
  qs('prospect-detail').innerHTML=prospectDetail(data,state.prospects.active);
}

async function handleResults(form, outputId, statusId, params, render) {
  const epoch=++generation;
  const output=qs(outputId), announces=qs(statusId), button=form.querySelector('button[type=submit]');
  output.setAttribute('aria-busy','true');
  announces.textContent='Calculating…';
  button.disabled=true;
  if (!output.hasChildNodes()) output.innerHTML='<p class="loading muted" aria-hidden="true">Calculating…</p>';
  try {
    const result=await request(params);
    if (epoch!==generation) return;
    output.innerHTML=render(result);
    announces.textContent='Analysis updated.';
  } catch (error) {
    if (epoch!==generation) return;
    output.innerHTML=errorBlock(error.message);
    announces.textContent='';
  } finally {
    if (epoch===generation) {
      button.disabled=false;
      output.removeAttribute('aria-busy');
    }
  }
}

function planResults(form) {
  const {strategy,...params}=state.plan;
  return handleResults(form,'plan-output','plan-state',{view:'plan',...params},result=>renderPlan(data,result,strategy));
}
function uncertaintyResults(form) {
  return handleResults(form,'uncertainty-output','uncertainty-status',{view:'uncertainty',...state.uncertainty},
    result=>uncertaintyOutput(data,result,state.uncertainty.group));
}

function renderPage(focus=false) {
  if (!data) return;
  generation++;
  const hash=window.location.hash.slice(1);
  const key=Object.hasOwn(names,hash)?hash:'planner';
  state.page=key;
  qs('current-page').textContent=names[key];
  nav.innerHTML=Object.entries(names).map(([route,name])=>
    `<a href="#${route}"${route===key?' aria-current="page"':''}>${icon(route)}${html(name)}</a>`).join('');
  if (key==='overview') main.innerHTML=overview(data);
  if (key==='planner') {
    main.innerHTML=planner(data,state.plan);
    planResults(qs('plan-form'));
  }
  if (key==='prospects') {
    main.innerHTML=prospectShell(data,state.prospects);
    updateProspects();
  }
  if (key==='graph') {
    main.innerHTML=graphShell(data,graph);
    drawGraph(data,graph);
    attachPan(qs('graph-stage'),graph);
  }
  if (key==='uncertainty') {
    main.innerHTML=uncertaintyShell(data,state.uncertainty);
    uncertaintyResults(qs('scenario-form'));
  }
  if (focus) {
    window.scrollTo(0,0);
    main.querySelector('h1').focus({preventScroll:true});
  }
}

main.addEventListener('submit',event=>{
  const form=event.target;
  if (!['plan-form','scenario-form'].includes(form.id)) return;
  event.preventDefault();
  const input=Object.fromEntries(new FormData(form));
  if (form.id==='plan-form') {
    state.plan=input;
    planResults(form);
  } else {
    state.uncertainty=input;
    uncertaintyResults(form);
  }
});

main.addEventListener('input',event=>{
  if (event.target.id==='prospect-search') {
    state.prospects.search=event.target.value;
    updateProspects();
  }
});
main.addEventListener('change',event=>{
  const input=event.target;
  if (input.id==='prospect-category' || input.id==='prospect-eligibility') {
    state.prospects[input.id.split('-')[1]]=input.value;
    updateProspects();
  }
  if (['node-filter','edge-filter','graph-isolates'].includes(input.id)) {
    if (input.id==='node-filter') graph.nodeType=input.value;
    if (input.id==='edge-filter') graph.edgeType=input.value;
    if (input.id==='graph-isolates') {
      graph.isolates=input.checked;
      if (input.checked && graph.zoom===1) zoomGraph(graph,'out');
    }
    graph.activeEdge='';
    drawGraph(data,graph);
  }
});

function graphSelection(element) {
  if (element.dataset.graphNode) {
    graph.activeNode=element.dataset.graphNode;
    graph.activeEdge='';
    graph.highlight=false;
  } else {
    graph.activeEdge=element.dataset.graphEdge;
  }
  drawGraph(data,graph);
  const key=element.dataset.graphNode?'graph-node':'graph-edge';
  const value=element.dataset.graphNode??element.dataset.graphEdge;
  const replacement=document.querySelector(`#graph-stage [data-${key}="${CSS.escape(value)}"]`);
  if (replacement) replacement.focus({preventScroll:true});
}

main.addEventListener('click',event=>{
  const target=event.target.closest('button,[data-graph-node],[data-graph-edge]');
  if (!target) return;
  if (target.dataset.sort) {
    const {sort}=target.dataset;
    state.prospects.direction=state.prospects.sort===sort?-state.prospects.direction:1;
    state.prospects.sort=sort;
    updateProspects();
    main.querySelector(`[data-sort="${sort}"]`)?.focus();
  }
  if (target.dataset.prospect) {
    state.prospects.active=target.dataset.prospect;
    updateProspects();
    if (window.matchMedia('(max-width: 1140px)').matches) {
      const detail=qs('prospect-detail');
      detail.tabIndex=-1;
      detail.focus({preventScroll:true});
      detail.scrollIntoView({block:'start'});
    } else {
      main.querySelector(`[data-prospect="${target.dataset.prospect}"]`)?.focus({preventScroll:true});
    }
  }
  if (target.dataset.graphFrom) {
    graph.activeNode=target.dataset.graphFrom;
    graph.activeEdge='';
    graph.nodeType=graph.edgeType='all';
    graph.isolates=!data.graph.edges.some(edge=>[edge.source,edge.target].includes(graph.activeNode));
    graph.highlight=true;
    zoomGraph(graph,'reset');
    window.location.hash='graph';
  }
  if (target.dataset.zoom) zoomGraph(graph,target.dataset.zoom);
  if (target.dataset.graphNode || target.dataset.graphEdge) graphSelection(target);
  if (target.id==='highlight-paths') {
    graph.highlight=!graph.highlight;
    drawGraph(data,graph);
    qs('highlight-paths')?.focus({preventScroll:true});
  }
});
main.addEventListener('keydown',event=>{
  if (!['Enter',' '].includes(event.key)) return;
  const target=event.target;
  if (target.matches('svg [data-graph-node],svg [data-graph-edge]')) {
    event.preventDefault();
    graphSelection(target);
  }
});

document.querySelector('.skip').addEventListener('click',event=>{
  event.preventDefault();
  main.focus();
});
window.addEventListener('hashchange',()=>renderPage(true));
request({view:'workspace'}).then(result=>{
  data=result;
  const formatted=new Intl.DateTimeFormat('en-US',{dateStyle:'medium',timeZone:'UTC'}).format(new Date(`${result.date}T00:00:00Z`));
  qs('snapshot-date').textContent=formatted;
  renderPage();
}).catch(error=>{
  main.innerHTML=errorBlock(`Campaign data could not load. ${error.message} Reload to retry.`);
});
