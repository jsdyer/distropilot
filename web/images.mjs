import {images,examples,speeds,gb,duration,difference,supportText,downloadLink} from './images-model.mjs';
import {cell,safeLink} from './model.mjs';

const $ = id=>document.getElementById(id);
const node = (tag,text,cls)=>{
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
};
const link=(text,href)=>Object.assign(node('a',text),{href});
const action=(text,fn)=>Object.assign(node('button',text),{type:'button',onclick:fn});
async function read(url) {
  const response=await fetch(url);
  if(!response.ok)throw Error('Unavailable catalogue');
  return response.json();
}
function packageText(project,row) {
  if(!row.repo)return 'No matching release';
  const versions=[...new Set(cell(project,row.repo.id).map(r=>r.version))];
  return versions.length?versions.join(' · '):'No captured package';
}
function meter(value,max) {
  const track=node('div',undefined,'track');
  track.setAttribute('aria-hidden','true');
  if(value) {
    const bar=node('span');
    bar.style.width=(100*value/max)+'%';
    track.append(bar);
  } else track.classList.add('unknown');
  return track;
}
async function init() {
  const [capture,seed]=await Promise.all([
    read(new URL('./data/catalogue.json',import.meta.url)),read('/openseed/data/catalogue.json')
  ]);
  const rows=images(seed.items,capture.repositories);
  if(!rows.length)throw Error('Empty selection');
  const byId=new Map(rows.map(r=>[r.id,r]));
  const pairs=examples(rows);
  const projects=Object.keys(capture.projects).sort();
  const params=new URLSearchParams(location.search);
  const pair=pairs.find(p=>p.id===params.get('pair')) || pairs[0];
  const missing=[];
  for(const id of ['a','b']) {
    for(const row of rows)$(id).add(new Option(row.title,row.id));
    const requested=params.get(id);
    if(requested&&!byId.has(requested))missing.push('The linked image '+id.toUpperCase()+' is no longer listed.');
    const family=params.get(id==='a'?'release':'other');
    const primary=pairs.flatMap(p=>[p.a,p.b]);
    const fromRelease=family&&[...primary,...rows].find(r=>r.repo?.id===family);
    if(family&&!fromRelease)missing.push('No current image matches '+family+'.');
    $(id).value=(byId.get(requested)||fromRelease||pair?.[id]||rows[id==='a'?0:rows.length-1]).id;
  }
  if($('a').value===$('b').value&&!params.has('b')&&rows.length>1)
    $('b').value=rows.find(r=>r.id!==$('a').value).id;
  if(params.has('pair')&&!pairs.some(p=>p.id===params.get('pair')))missing.push('That pair is no longer available.');
  $('notice').textContent=missing.length?missing.join(' ')+' Showing available choices instead.':'';
  for(const [v,label] of speeds)$('speed').add(new Option(label,v));
  $('speed').value=speeds.some(([v])=>v===params.get('speed'))?params.get('speed'):'100';
  for(const id of projects)$('project').add(new Option(capture.projects[id].label||id,id));
  function project(id){$('project').value=projects.includes(id)?id:projects[0];}
  project(params.get('project')||pair?.project);
  for(const p of pairs)$('presets').append(action(p.label,()=>{
    $('a').value=p.a.id;$('b').value=p.b.id;project(p.project);render();
  }));
  $('stamp').textContent=rows.length+' Linux images · Open Seed checked '+seed.checked_at.slice(0,10)+' UTC · Distro Pilot checked '+capture.checked_at.slice(0,10)+' UTC';
  const sorted=[...rows].sort((a,b)=>(a.bytes??Infinity)-(b.bytes??Infinity));
  const largest=Math.max(...rows.map(r=>r.bytes||0));
  for(const row of sorted) {
    const tr=node('li');
    const pick=id=>action('Set '+id.toUpperCase(),()=>{
      $(id).value=row.id;render();$(id).focus();
    });
    const controls=node('div');
    controls.setAttribute('role','group');
    controls.setAttribute('aria-label',row.title);
    controls.append(pick('a'),pick('b'));
    const label=node('div',row.title);
    label.append(meter(row.bytes,largest));
    tr.append(label,node('strong',gb(row.bytes)),controls);
    $('ranked').append(tr);
  }
  function render(initial=false) {
    if(!initial)$('notice').textContent='';
    const a=byId.get($('a').value),b=byId.get($('b').value),speed=$('speed').value;
    const key=$('project').value,p=capture.projects[key];
    const max=Math.max(a.bytes||0,b.bytes||0);
    $('difference').textContent=difference(a.bytes,b.bytes);
    $('pair-chart').replaceChildren();
    for(const [letter,row] of [['A',a],['B',b]]) {
      const card=node('article');
      const label=node('h3',letter+' · '+row.title);
      const figure=node('div',gb(row.bytes),'size');
      figure.append(node('small',duration(row.bytes,speed)+' at '+$('speed').selectedOptions[0].text));
      const match=row.repo?row.repo.label+(row.match.flavour?' · '+row.match.note:''):'Release unmatched';
      const pkg=node('p',p.label||key,'package');
      pkg.append(node('strong',packageText(p,row)));
      const state={available:'Torrent link responded',unavailable:'Torrent link unavailable',unverified:'Torrent check inconclusive'}[row.availability]||'No link check';
      card.append(label,figure,meter(row.bytes,max),node('small',row.bytes?row.bytes.toLocaleString('en-CA')+' bytes':'No reported size'),
        node('h4',match),pkg,node('p',supportText(row)),link('Open image and checks in Open Seed →',downloadLink(row,speed)),node('small',state+' · '+row.checked_at.slice(0,10)));
      if(row.repo&&safeLink(row.repo.source))card.append(link(row.match.flavour?'Base release policy':'Release policy',safeLink(row.repo.source)));
      $('pair-chart').append(card);
    }
    const ids=[...new Set([a.repo?.id,b.repo?.id].filter(Boolean))];
    $('packages').hidden=!ids.length;
    $('packages').href='../../?'+new URLSearchParams({releases:ids.join(','),project:key})+'#comparison-heading';
    $('packages').textContent=ids.length===1?'Inspect this release in Distro Pilot':'Compare these releases in Distro Pilot';
    $('context').textContent=(a.repo&&a.repo===b.repo?'Both images use the same base repository, so they show the same package records. ':'')+
      'Package records checked '+p.checked_at.slice(0,10)+' UTC. They describe the release repository. The installer can contain different versions or omit the project entirely.';
    const url='?'+new URLSearchParams({a:a.id,b:b.id,project:key,speed});
    $('permalink').href=url;
    if(!missing.length||!initial)history.replaceState(null,'',url+location.hash);
  }
  for(const id of ['a','b','speed','project'])$(id).onchange=()=>render();
  render(true);
  $('loading').hidden=true;
  $('compare').hidden=false;
}
init().catch(()=>{
  $('loading').textContent='The two catalogues could not be compared. Try again or open either tool separately below.';
});
