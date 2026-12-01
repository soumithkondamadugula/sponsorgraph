import { citations, empty, head, heading, html, label, opt, status } from './components.js';

const edgeKinds = {
  partnered_with:'Solid · partnership', participated_in:'Dashed · prior participation',
  hosted_by:'Dotted · host', sponsored:'Amber · sponsorship',
};
const width = 1100;
const height = 625;

export function graphShell(data, state) {
  const types = [...new Set(data.graph.nodes.map(node=>node.kind))].sort();
  const relations = [...new Set(data.graph.edges.map(edge=>edge.type))].sort();
  return `<div class="stack">
    ${heading('Evidence graph','Explore cited organizational relationships and paths to the prior InnovateATL event.')}
    <div class="panel form-panel split-toolbar graph-toolbar">
      <label>Node type<select id="node-filter">${opt('all','All node types',state.nodeType)}${types.map(t=>opt(t,label(t),state.nodeType)).join('')}</select></label>
      <label>Relationship type<select id="edge-filter">${opt('all','All relationships',state.edgeType)}${relations.map(t=>opt(t,label(t),state.edgeType)).join('')}</select></label>
      <label class="toggle"><input id="graph-isolates" type="checkbox"${state.isolates?' checked':''}> Include nodes without edges</label>
      <div class="control-group">
        <button type="button" data-zoom="in" aria-label="Zoom in">+</button><button type="button" data-zoom="out" aria-label="Zoom out">−</button><button type="button" data-zoom="reset">Reset view</button>
      </div>
    </div>
    <div class="columns graph-layout">
      <section class="panel">
        ${head('Documented relationship map','Select a node or line. Drag the background to pan.')}
        <div class="graph-stage" id="graph-stage" tabindex="0" aria-label="Relationship map. Use the arrow keys to pan."></div>
        <div class="panel-body stack">
          <div class="tags">${relations.map(type=>`<span class="tag">${html(edgeKinds[type] ?? label(type))}</span>`).join('')}</div>
          <details><summary>Browse visible relationships</summary><div id="graph-edge-list" class="edge-list"></div></details>
        </div>
      </section>
      <aside class="panel" id="graph-detail"></aside>
    </div>
  </div>`;
}

function layout(graph) {
  const neighbors = new Map(graph.nodes.map(node=>[node.id,new Set()]));
  for (const edge of graph.edges) {
    neighbors.get(edge.source).add(edge.target);
    neighbors.get(edge.target).add(edge.source);
  }
  const remaining = new Set(neighbors.keys());
  const components = [];
  while (remaining.size) {
    const component = [], queue = [remaining.values().next().value];
    remaining.delete(queue[0]);
    for (const id of queue) {
      component.push(id);
      for (const next of neighbors.get(id)) if (remaining.delete(next)) queue.push(next);
    }
    components.push(component);
  }
  components.sort((a,b)=>b.length-a.length);
  const positions = {};
  let compact = 0, isolated = 0, hub = 0;
  for (const cluster of components) {
    if (cluster.length === 1) {
      const row = Math.floor(isolated / 5), col = isolated++ % 5;
      positions[cluster[0]] = [110+col*210, 675+row*70];
    } else if (cluster.length === 2) {
      const col = compact % 3, row = Math.floor(compact++ / 3);
      const x = 75 + col*345, y = 470+row*100;
      positions[cluster[0]] = [x,y];
      positions[cluster[1]] = [x+188,y];
    } else {
      const first = hub++ === 0;
      const x = first ? 290 : 815, y = 192;
      const root = [...cluster].sort((a,b)=>neighbors.get(b).size-neighbors.get(a).size)[0];
      positions[root] = [x,y];
      const spokes = cluster.filter(id=>id!==root);
      spokes.forEach((id,index) => {
        const angle = Math.PI * (2*index / spokes.length - .44);
        positions[id] = [x+(first?215:160)*Math.cos(angle), y+130*Math.sin(angle)];
      });
    }
  }
  return positions;
}

function edgeName(edge,nodes) {
  return `${nodes[edge.source].name} · ${label(edge.type)} · ${nodes[edge.target].name}`;
}
function edgeButton(edge,nodes) {
  return `<button class="text-button" type="button" data-graph-edge="${edge.id}">${html(edgeName(edge,nodes))}</button>`;
}

export function drawGraph(data, state) {
  const graph = data.graph;
  const nodes = Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
  const edges = graph.edges.filter(edge=>(state.edgeType==='all'||edge.type===state.edgeType) &&
    (state.nodeType==='all'||(nodes[edge.source].kind===state.nodeType&&nodes[edge.target].kind===state.nodeType)));
  const connected = new Set(edges.flatMap(edge=>[edge.source,edge.target]));
  const visible = graph.nodes.filter(node=> (state.isolates || connected.has(node.id) || node.id===state.activeNode) &&
    (state.nodeType==='all'||node.kind===state.nodeType));
  const positions = layout(graph);
  const prospect = data.prospects.find(row=>row.id===state.activeNode);
  const highlighted = new Set(state.highlight ? prospect?.paths.flatMap(path=>path.edges) ?? [] : []);
  const stage = document.getElementById('graph-stage');
  stage.innerHTML = `<svg viewBox="0 0 ${width} ${height}" aria-label="Organizations and cited relationships" data-edge-count="${edges.length}">
    ${edges.map(edge=>{
      const [sx,sy]=positions[edge.source], [tx,ty]=positions[edge.target];
      return `<g class="graph-edge ${edge.type}${highlighted.has(edge.id)||state.activeEdge===edge.id?' highlighted':''}"
        role="button" tabindex="0" aria-label="${html(edgeName(edge,nodes))}" data-graph-edge="${edge.id}">
        <line class="stroke" x1="${sx}" y1="${sy}" x2="${tx}" y2="${ty}"/><line class="hit" x1="${sx}" y1="${sy}" x2="${tx}" y2="${ty}"/></g>`;
    }).join('')}
    ${visible.map(node=>{
      const [x,y]=positions[node.id];
      const shortened=node.name.length>28 ? `${node.name.slice(0,26)}…` : node.name;
      return `<g transform="translate(${x} ${y})" class="graph-node ${node.kind}${state.activeNode===node.id?' selected':''}"
       role="button" tabindex="0" aria-label="${html(node.name)}" data-graph-node="${node.id}">
       <title>${html(node.name)}</title>${node.kind==='campaign'?'<rect x="-10" y="-8" width="20" height="16" rx="3"/>':'<circle r="7"/>'}
       <text class="graph-label" text-anchor="middle" y="25">${html(shortened)}</text></g>`;
    }).join('')}
    ${visible.length ? '' : '<text class="graph-label" x="550" y="310" text-anchor="middle">No nodes match these filters.</text>'}
  </svg>`;
  document.getElementById('graph-edge-list').innerHTML = edges.map(edge=>edgeButton(edge,nodes)).join('') || empty('No visible relationships.');
  const detail = document.getElementById('graph-detail');
  const edge = edges.find(item=>item.id===state.activeEdge);
  const node = visible.find(item=>item.id===state.activeNode);
  if (edge) {
    detail.innerHTML = head('Relationship evidence',label(edge.type),status('verified','Documented')) +
      `<div class="panel-body details"><h3>${html(nodes[edge.source].name)} → ${html(nodes[edge.target].name)}</h3>${citations(edge.citations)}</div>`;
  } else if (node) {
    const attached=edges.filter(edge=>edge.source===node.id||edge.target===node.id);
    detail.innerHTML = head(node.name,label(node.kind)) + `<div class="panel-body details">
      ${prospect?.paths.length ? `<button type="button" id="highlight-paths" aria-pressed="${state.highlight}">${state.highlight?'Clear path highlight':'Highlight documented paths'}</button>` : ''}
      ${attached.length ? `<div class="edge-list">${attached.map(edge=>edgeButton(edge,nodes)).join('')}</div>`
        : empty('No relationships are visible for this node under the current filters.')}
      ${node.kind==='campaign' ? '<p class="caption">Historical participation is a documented relationship without a verified funding commitment.</p>' : ''}
    </div>`;
  } else {
    detail.innerHTML = head('Evidence inspector')+`<div class="panel-body">${empty('Select a node or relationship to inspect it.')}</div>`;
  }
  viewBox(state);
}

export function viewBox(state) {
  const svg=document.querySelector('#graph-stage svg');
  if (svg) {
    svg.setAttribute('viewBox',`${state.x} ${state.y} ${width/state.zoom} ${height/state.zoom}`);
  }
}
export function zoomGraph(state, action) {
  const old = state.zoom;
  state.zoom = action === 'reset' ? 1 : Math.max(.58, Math.min(3.5,old*(action==='in'?1.22:1/1.22)));
  if (action === 'reset') state.x=state.y=0;
  else {
    state.x += (width/old-width/state.zoom)/2;
    state.y += (height/old-height/state.zoom)/2;
  }
  viewBox(state);
}
export function attachPan(stage,state) {
  let drag = null;
  stage.addEventListener('pointerdown',event=>{
    if (event.button!==0 || event.target.closest('[data-graph-node],[data-graph-edge]')) return;
    const rect=stage.getBoundingClientRect();
    const scale=Math.min(rect.width/(width/state.zoom),rect.height/(height/state.zoom));
    drag={id:event.pointerId,x:event.clientX,y:event.clientY,left:state.x,top:state.y,scale};
    stage.setPointerCapture(event.pointerId);
    stage.classList.add('dragging');
  });
  stage.addEventListener('pointermove',event=>{
    if (!drag || event.pointerId!==drag.id) return;
    state.x=drag.left-(event.clientX-drag.x)/drag.scale;
    state.y=drag.top-(event.clientY-drag.y)/drag.scale;
    viewBox(state);
  });
  for (const end of ['pointerup','pointercancel','lostpointercapture']) stage.addEventListener(end,()=>{
    drag=null;
    stage.classList.remove('dragging');
  });
  stage.addEventListener('keydown',event=>{
    const delta={ArrowUp:[0,-40],ArrowDown:[0,40],ArrowLeft:[-40,0],ArrowRight:[40,0]}[event.key];
    if (!delta || event.target!==stage) return;
    event.preventDefault();
    state.x+=delta[0]/state.zoom;
    state.y+=delta[1]/state.zoom;
    viewBox(state);
  });
}
