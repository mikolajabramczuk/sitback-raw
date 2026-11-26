import {mountStudio} from '/sitback/recorder/web/montage/studio.mjs';
import {applyTimeline} from '/sitback/recorder/web/timeline-state.mjs';

const cfg=await (await fetch('/api/config')).json();
let review=await (await fetch('/api/review')).json();
document.title='Montaż: '+cfg.name;
document.getElementById('title').textContent=cfg.name+' · surowy montaż (silnik SitBack v2, lokalnie)';
const project=()=>({...review,id:cfg.id,name:cfg.name,export_ready:false});

const video=document.createElement('video');
video.src=cfg.preview;video.preload='auto';video.playsInline=true;
// W SitBack w tym miejscu jest canvas edytora skalowany przez studio; samo wideo trzeba dopasować do ramki, inaczej zostaje 1280×720 i jest przycięte.
Object.assign(video.style,{width:'100%',height:'100%',objectFit:'contain',display:'block',background:'#000'});

let step='decisions',ui=null,exp={busy:false};
const host=document.getElementById('host'),root=host.attachShadow({mode:'open'});
const link=document.createElement('link');link.rel='stylesheet';link.href='/sitback/recorder/web/montage/studio.css';
root.innerHTML='<div class="inner" id="inner"></div><p class="err" id="error" hidden></p>';root.prepend(link);

const status=()=>{document.getElementById('st').textContent='zapis: rewizja '+review.revision+' · wycięte '+review.cards.filter(c=>c.decision==='cut').length+' · do decyzji '+review.cards.filter(c=>c.decision==='pending').length;};
// Nazwa części pod kursorem (kilka nagrań sklejonych w jeden film).
const chap=()=>{const t=video.currentTime,c=(review.parts||[]).filter(p=>p.offset<=t+1e-6).at(-1);document.getElementById('chap').textContent=c&&review.parts.length>1?'nagranie: '+c.name:''};
video.addEventListener('timeupdate',chap);

const editor={edit:{watermark:{show:false}},tab:'uklad',change(fn){fn(this.edit)},commit(){},draw(){},freeze(){},unfreeze(){},async api(){return []}};
const bridge={
  video,editor,id:cfg.id,
  workflow:{api:async p=>p==='/recipe'?{rules:[],proposals:[]}:{} ,review},
  project,step:()=>step,
  goStep(next){step=next==='preview'?'decisions':next;mark();ui.render();},
  mount(slot){slot.append(video);},
  mute(on){video.muted=!!on;},
  changed(){},tools(){},reanalyze(){alert('Ponowna analiza: poproś Claude w czacie.');},
  async api(path,options){
    const body=JSON.parse(options.body);
    const next=applyTimeline(review,body.segments,body.revision,body.confirmed);
    const r=await fetch('/api/review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(next)});
    if(r.status===409)throw Error('Montaż zmienił się poza tą kartą (np. poprawki Claude). Odśwież stronę.');
    if(!r.ok)throw Error('Nie zapisano zmiany na dysku.');
    review=next;status();return project();
  },
  exportState:()=>({busy:!!exp.busy,label:exp.label||'Renderuję…',url:exp.url||null,status:exp.error||exp.label||''}),
  async export(){
    exp=await (await fetch('/api/export',{method:'POST'})).json();ui.refreshExport();
    const tick=async()=>{exp=await (await fetch('/api/export')).json();ui.refreshExport();if(exp.busy)setTimeout(tick,3000);};
    setTimeout(tick,3000);
  },
};
function mark(){document.querySelectorAll('.bar [data-s]').forEach(b=>b.classList.toggle('on',b.dataset.s===step));}
document.querySelectorAll('.bar [data-s]').forEach(b=>b.onclick=()=>bridge.goStep(b.dataset.s));
ui=mountStudio(root,bridge);mark();status();
fetch('/api/export').then(r=>r.json()).then(j=>{exp=j;ui.refreshExport();});
globalThis.__ui=ui;globalThis.__review=()=>review;
