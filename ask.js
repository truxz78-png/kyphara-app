// Ask Kyphara: searches ONLY Kyphara's own articles (kb.json) and stores. No AI, no server, no tracking.
// kb.json is downloaded the first time somebody opens Ask Kyphara.
(function(root){
'use strict';
var STOP=('a an and the for to of in on my me i im want need looking some something with what which is are can do does how best good '+
 'un una unos unas el la los las lo de del al para por mi mis me quiero necesito busco algo con que cual como mejor bueno buena es y o en se tengo '+
 'um uma o os as do da dos das para por meu minha eu quero preciso procuro algo com que qual como melhor bom boa e ou no na tenho').split(' ');
function norm(s){return (s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();}
function words(s){return norm(s).split(' ').filter(function(w){return w.length>2&&STOP.indexOf(w)<0;});}
function stem(w){return w.length>4?w.replace(/(es|s)$/,''):w;}
// score every article and store for a question; returns {arts:[...], stores:[...]}
function search(kb,q){
  var nq=' '+norm(q)+' ',ws=words(q).map(stem),arts=[],st={};
  if(!ws.length&&nq.trim().length<2)return {arts:[],stores:[]};
  kb.a.forEach(function(a){
    var sc=0;
    a.k.forEach(function(k){if(nq.indexOf(' '+k+' ')>=0)sc+=3+k.split(' ').length*2;});
    var tw=words(a.t+' '+a.te).map(stem);
    ws.forEach(function(w){if(tw.indexOf(w)>=0)sc+=2;});
    if(sc>0)arts.push({a:a,sc:sc});
  });
  arts.sort(function(x,y){return y.sc-x.sc;});
  arts=arts.filter(function(x){return x.sc>=arts[0].sc*0.4;}).slice(0,3);
  for(var id in kb.s){var s=kb.s[id],tw=words(s.n+' '+s.d).map(stem),sc=0;
    ws.forEach(function(w){if(tw.indexOf(w)>=0)sc+=w.length>4?3:2;});
    if(nq.indexOf(' '+norm(s.n)+' ')>=0)sc+=10;
    if(sc)st[id]=(st[id]||0)+sc;}
  arts.forEach(function(x,i){x.a.st.forEach(function(id,j){st[id]=(st[id]||0)+(6-i*2)-j*0.1;});});
  var stores=Object.keys(st).sort(function(x,y){return st[y]-st[x];});
  return {arts:arts.map(function(x){return x.a;}),stores:stores};
}
if(typeof module!=='undefined')module.exports={search:search,norm:norm};
if(typeof document==='undefined')return;

// ---------- page part ----------
var box=document.getElementById('askbox');if(!box)return;
var inp=document.getElementById('askq'),out=document.getElementById('askout'),kbP=null,isOpen=false;
var lang=(root.KyTr&&KyTr.lang)||'en';
if(lang!=='en'&&root.__tr)root.__tr(box); // the panel comes after the page translation, so translate it now
function T(id){var e=document.getElementById(id);return e?e.textContent:'';}
function kb(){if(!kbP)kbP=fetch('kb.json').then(function(r){return r.json();});return kbP;}
function toEn(q){ // other languages: translate the question to English first (one small request)
  if(lang==='en'||lang==='es'||lang==='pt')return Promise.resolve(q);
  return fetch('https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q='+encodeURIComponent(q))
    .then(function(r){return r.json();}).then(function(j){return j[0].map(function(x){return x[0];}).join(' ')+' '+q;}).catch(function(){return q;});
}
function storeCard(id){ // a copy of the store card already on the page (only exists if the store works in this country)
  var a=document.querySelector('main a.go[data-link="'+id+'"]');if(!a)return null;
  var c=a.closest('.store').cloneNode(true);c.removeAttribute('data-cc');c.classList.add('cc-on');return c;
}
function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
// ---------- read aloud (🔊): phone voice via the app bridge (KyTTS) or the browser voice ----------
var RATES={slow:0.75,normal:1,fast:1.35},speaking=null;
function webVoices(){try{return root.speechSynthesis?speechSynthesis.getVoices():[];}catch(e){return [];}}
function canSpeak(){try{if(root.KyTTS&&KyTTS.available())return true;}catch(e){}return webVoices().length>0;}
function sayStop(){try{if(root.KyTTS)KyTTS.stop();}catch(e){}try{if(root.speechSynthesis)speechSynthesis.cancel();}catch(e){}if(speaking){speaking.classList.remove('on');speaking=null;}}
function say(text,rate,btn){
  sayStop();speaking=btn;btn.classList.add('on');
  var lg=(document.documentElement.lang||lang||'en');
  try{if(root.KyTTS&&KyTTS.available()){KyTTS.speak(text,lg,rate);return;}}catch(e){}
  var vs=webVoices(),base=lg.split('-')[0],v=vs.filter(function(x){return x.lang&&x.lang.toLowerCase().indexOf(base)===0;})[0];
  var parts=text.match(/[^.!?。！？]+[.!?。！？]*\s*/g)||[text];
  parts.forEach(function(t,i){var u=new SpeechSynthesisUtterance(t);u.lang=lg;u.rate=rate;if(v)u.voice=v;
    if(i===parts.length-1)u.onend=function(){if(speaking===btn)sayStop();};speechSynthesis.speak(u);});
}
function listenRow(getText){
  var row=el('div','asklisten');row.appendChild(el('span','asklbl','🔊 '+T('askT-listen')));
  ['slow','normal','fast'].forEach(function(k){var b=el('button','askspd',T('askT-'+k));b.type='button';
    b.onclick=function(){if(speaking===b){sayStop();return;}say(getText(),RATES[k],b);};row.appendChild(b);});
  var st=el('button','askspd askstop','⏹');st.type='button';st.setAttribute('aria-label',T('askT-stop'));st.onclick=sayStop;row.appendChild(st);
  if(!canSpeak()){row.hidden=true;if(root.speechSynthesis)speechSynthesis.addEventListener&&speechSynthesis.addEventListener('voiceschanged',function(){row.hidden=!canSpeak();});}
  return row;
}
function article(a){
  var d=el('div','askart');
  var es=lang==='es',h=el('h3',null,es?a.te:a.t),p=el('p',null,es?a.es:a.en);
  if(es){h.className='notranslate';p.className='notranslate';}
  var more=el('button','askmore',T('askT-more'));more.type='button';
  var body=el('div','askbody');body.hidden=true;
  var first=(es?a.es:a.en).split(/(?<=\.)\s/)[0];var short=el('p','askshort',first);if(es)short.classList.add('notranslate');
  body.appendChild(p);
  var cards=a.st.map(storeCard).filter(Boolean);
  if(cards.length){body.appendChild(el('h4',null,T('askT-where')));cards.forEach(function(c){body.appendChild(c);});}
  var src=el('small','asksrc');src.appendChild(el('b',null,T('askT-sources')+' '));src.appendChild(el('span','notranslate',a.src.replace(/\.$/,'')));body.appendChild(src);
  body.appendChild(el('small','askdisc',T('askT-disc')));
  var lr=listenRow(function(){return h.textContent+'. '+p.textContent;});
  more.onclick=function(){body.hidden=!body.hidden;short.hidden=!body.hidden;more.textContent=T(body.hidden?'askT-more':'askT-less');};
  d.appendChild(h);d.appendChild(lr);d.appendChild(short);d.appendChild(body);d.appendChild(more);
  if(!es&&lang!=='en'&&root.__tr){root.__tr(h);root.__tr(short);root.__tr(p);}
  return d;
}
function run(q){
  q=(q||'').trim();if(!q)return;sayStop();
  out.innerHTML='';out.appendChild(el('p','askwait','…'));
  Promise.all([kb(),toEn(q)]).then(function(r){
    var res=search(r[0],r[1]);out.innerHTML='';out.scrollTop=0;
    if(!res.arts.length&&!res.stores.length){out.appendChild(el('p','asknone',T('askT-none')));return;}
    if(res.arts.length){out.appendChild(el('h4',null,T('askT-arts')));res.arts.forEach(function(a){out.appendChild(article(a));});}
    var shown=0,sec=el('div');
    res.stores.forEach(function(id){if(shown>=6)return;var c=storeCard(id);if(c){sec.appendChild(c);shown++;}});
    if(shown){out.appendChild(el('h4',null,T('askT-stores')));out.appendChild(sec);}
  }).catch(function(){out.innerHTML='';out.appendChild(el('p','asknone',T('askT-none')));});
}
function open(){if(isOpen)return;isOpen=true;box.classList.add('open');document.body.style.overflow='hidden';try{history.pushState({ask:1},'');}catch(e){}kb();setTimeout(function(){inp.focus();},50);}
function hide(){sayStop();isOpen=false;box.classList.remove('open');document.body.style.overflow='';}
root.KyAsk={ttsDone:function(){sayStop();},close:function(){if(!isOpen)return false;hide();return true;},run:run,search:search};
document.getElementById('askBtn').addEventListener('click',open);
document.getElementById('askclose').addEventListener('click',function(){if(history.state&&history.state.ask)history.back();else hide();});
document.getElementById('askform').addEventListener('submit',function(e){e.preventDefault();inp.blur();run(inp.value);});
[].forEach.call(box.querySelectorAll('.askchips button'),function(b){b.addEventListener('click',function(){inp.value=b.textContent;inp.blur();run(b.dataset.q+' '+b.textContent);});});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&isOpen)document.getElementById('askclose').click();});
})(typeof window!=='undefined'?window:this);
