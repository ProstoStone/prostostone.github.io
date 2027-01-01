const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const {test} = require('node:test');
const source = fs.readFileSync(path.join(__dirname, '../assets/ecosystem-analytics.js'), 'utf8');
const KEY = 'mf-analytics-consent-v1';
const ID = 116776326;
function harness({enabled=false, choice, url='https://prostostone.github.io/objections/en/cr-001.html', referrer='https://example.org/referrer?private=SECRET', text=false, gpc=false, dnt='0', old=false, iframe=false, privateReady=false, storageFails=false, ui=false, lang='en'}={}) {
  const current=new URL(url), stored=new Map(), tags=[], replies=[];
  if(choice) stored.set(KEY,JSON.stringify({choice, at:Date.now()-(old?181*86400000:0)}));
  let reloads=0;
  const location={...current,href:current.href,origin:current.origin,pathname:current.pathname,search:current.search,hash:current.hash,reload(){reloads++;}};
  const listeners=new Map(), docListeners=new Map(), nodes=[], bodies=[];
  function make(tagName) {
    const attrs=new Map(), handlers=new Map();
    const el={tagName,children:[],dataset:{},hidden:false,checked:false,textContent:'',remove(){},setAttribute(k,v){attrs.set(k,v)},getAttribute(k){return attrs.get(k)},append(...children){this.children.push(...children)},appendChild(c){this.append(c);return c},replaceChildren(...children){this.children=children},attachShadow(){return this.shadowRoot=make('shadow')},addEventListener(k,f){handlers.set(k,f)},click(){handlers.get('click')?.()},focus(){}};
    nodes.push(el);return el;
  }
  const document={readyState:'complete',referrer,documentElement:{lang,dataset:privateReady?{mfSearchPrivacy:'history-v1'}:{}},addEventListener(k,f){docListeners.set(k,f)},querySelector(selector){return selector.startsWith('footer')?null:text?{}:null;},getElementById(id){return nodes.find(n=>n.id===id)||null},createTextNode(text){return {textContent:text}},createElement:make,head:{appendChild(tag){tags.push(tag);}}};
  if(ui) document.body=make('body');
  const window={addEventListener(k,f){if(!listeners.has(k))listeners.set(k,[]);listeners.get(k).push(f)},ym(...args){replies.push(args);}};
  window.top=iframe?{}:window;
  const context={window,document,location,navigator:{globalPrivacyControl:gpc,doNotTrack:dnt},localStorage:{getItem:k=>stored.get(k),setItem:(k,v)=>{if(storageFails)throw Error('storage');stored.set(k,v)},removeItem:k=>stored.delete(k)},URL, Date, Set, JSON, Number};
  vm.runInNewContext(source.replace(/const COLLECTION_ENABLED = (?:true|false);/, 'const COLLECTION_ENABLED = '+enabled+';'),context);
  return {api:window.ecosystemAnalytics,window,tags,replies,stored,reloads:()=>reloads,nodes,docListeners,emit:(k,e)=>listeners.get(k)?.forEach(f=>f(e))};
}
test('staging never loads the provider, even with a stored choice',()=>{let h=harness({choice:'visits-and-replay'});assert.equal(h.api.collectionEnabled,false);assert.equal(h.tags.length,0);assert.equal(h.window['disableYaCounter'+ID],true);h.api.setConsent('visits');assert.equal(h.tags.length,0);});
test('no consent and decline are fail-closed',()=>{for(const choice of [undefined,'decline','invalid']){let h=harness({enabled:true,choice});assert.equal(h.tags.length,0);assert.equal(h.replies.length,0);}});
test('explicit visits consent uses sanitized URLs, no replay or automatic outgoing links',()=>{let h=harness({enabled:true});assert.equal(h.api.setConsent('visits'),true);assert.equal(h.tags.length,1);const [id,method,options]=h.replies[0];assert.equal(id,ID);assert.equal(method,'init');assert.equal(options.webvisor,false);assert.equal(options.trackLinks,false);assert.equal(options.referrer,'https://example.org/');assert.equal(options.url,'https://prostostone.github.io/objections/en/cr-001.html');assert.equal(h.tags[0].referrerPolicy,'no-referrer');});
test('replay requires separate choice and a public article',()=>{for(const [url,allowed] of [['https://prostostone.github.io/objections/en/cr-001.html',true],['https://prostostone.github.io/map/',false],['https://prostostone.github.io/objections/en/cr-001.html#section-2',false]]){const h=harness({enabled:true,choice:'visits-and-replay',url});assert.equal(h.tags.length,1);assert.equal(h.replies[0][2].webvisor,allowed);}});
test('arbitrary questions, input surfaces, global privacy signals and expired consent never load tag',()=>{for(const opts of [{url:'https://prostostone.github.io/?q=SECRET'},{url:'https://prostostone.github.io/'},{url:'https://prostostone.github.io/search/'},{url:'https://prostostone.github.io/workspace/'},{url:'https://prostostone.github.io/Monophenomenalism/index.html'},{url:'https://prostostone.github.io/objections/en/cr-001.html?token=SECRET'},{text:true},{gpc:true},{dnt:'1'},{old:true},{iframe:true},{url:'https://other.example/'}]){let h=harness({enabled:true,choice:'visits-and-replay',...opts});assert.equal(h.tags.length,0,JSON.stringify(opts));}});
test('opt-out stops the tag, stores decline and reloads active pages',()=>{let h=harness({enabled:true,choice:'visits-and-replay'});assert.equal(h.api.setConsent('decline'),true);assert.equal(h.api.readConsent(),'decline');assert.equal(h.window['disableYaCounter'+ID],true);assert.equal(h.replies.at(-1)[1],'destruct');assert.equal(h.reloads(),1);});
test('only fixed, allowlisted event names are emitted without arbitrary data',()=>{const h=harness({enabled:true,choice:'visits'});assert.equal(h.api.event('SECRET QUESTION'),false);assert.equal(h.api.event('pdf_download'),true);assert.equal(h.replies.at(-1).join(','),`${ID},reachGoal,pdf_download`);});

test('protected search pages count a visit but never enable click heatmap or replay',()=>{for(const url of ['https://prostostone.github.io/','https://prostostone.github.io/en/','https://prostostone.github.io/search/','https://prostostone.github.io/Monophenomenalism/index.html']){let h=harness({enabled:true,choice:'visits-and-replay',url,text:true,privateReady:true});assert.equal(h.tags.length,1,url);assert.equal(h.replies[0][2].clickmap,false);assert.equal(h.replies[0][2].webvisor,false);assert.equal(h.api.event('search_used'),true);}});
test('even a ready search client with a raw q URL fails closed',()=>{const h=harness({enabled:true,choice:'visits',url:'https://prostostone.github.io/?q=SECRET',privateReady:true});assert.equal(h.tags.length,0);});


test('production is paused: no consent interface, provider request or stored choice required',()=>{assert.match(source,/const COLLECTION_ENABLED = false;/);const h=harness({enabled:false,ui:true,choice:'visits-and-replay'});assert.equal(h.api.collectionEnabled,false);assert.equal(h.tags.length,0);assert.equal(h.nodes.some(n=>n.id==='mf-analytics-consent'||n.id==='mf-analytics-settings'),false);});
test('bilingual UI initially has no vendor request; details, opt-in and withdrawal work',()=>{
  for(const [lang,labels] of [['ru',['Отказаться','Разрешить']],['en',['Decline','Allow']]]) {
    const h=harness({enabled:true,ui:true,lang});
    const find=c=>h.nodes.find(n=>n.className===c);
    assert.equal(h.tags.length,0); assert.equal(find('panel').hidden,false);
    assert.equal(find('decline').textContent,labels[0]);assert.equal(find('allow').textContent,labels[1]);
    assert.equal(find('details').hidden,true);find('link').click();assert.equal(find('details').hidden,false);
    const checkbox=h.nodes.find(n=>n.type==='checkbox');assert.equal(checkbox.checked,false);
    find('allow').click();assert.equal(h.api.readConsent(),'visits');assert.equal(h.tags.length,1);
    assert.equal(find('panel').hidden,true);assert.equal(h.replies[0][2].webvisor,false);
    find('reopen').click();find('decline').click();assert.equal(h.api.readConsent(),'decline');
    assert.equal(h.replies.at(-1)[1],'destruct');assert.equal(h.reloads(),1);
  }
});
test('only explicit replay opt-in enables replay; declining from the first banner never loads the provider',()=>{
  let h=harness({enabled:true,ui:true});h.nodes.find(n=>n.className==='decline').click();assert.equal(h.tags.length,0);assert.equal(h.api.readConsent(),'decline');
  h.nodes.find(n=>n.className==='reopen').click();h.nodes.find(n=>n.className==='link').click();
  h.nodes.find(n=>n.type==='checkbox').checked=true;h.nodes.find(n=>n.className==='allow').click();
  assert.equal(h.tags.length,1);assert.equal(h.replies[0][2].webvisor,true);
});
test('cannot opt in when storage fails; the panel explains failure and no vendor loads',()=>{
  const h=harness({enabled:true,ui:true,storageFails:true});
  h.nodes.find(n=>n.className==='allow').click();assert.equal(h.tags.length,0);
  assert.equal(h.nodes.find(n=>n.className==='panel').hidden,false);
  assert.equal(h.nodes.find(n=>n.className==='status').hidden,false);
});
test('restoring an older page after consent was revoked stops the active tracker',()=>{
  const h=harness({enabled:true,choice:'visits'});
  h.stored.set(KEY,JSON.stringify({choice:'decline',at:Date.now()}));h.emit('pageshow',{persisted:true});
  assert.equal(h.window['disableYaCounter'+ID],true);assert.equal(h.reloads(),1);
});
test('settings are shared across project tabs; privacy signal never permits analytics',()=>{
  const h=harness({enabled:true,ui:true,gpc:true});
  assert.equal(h.nodes.find(n=>n.className==='panel').hidden,true);assert.equal(h.tags.length,0);
  h.nodes.find(n=>n.className==='reopen').click();h.nodes.find(n=>n.className==='allow').click();
  assert.equal(h.tags.length,0);assert.equal(h.api.readConsent(),'visits');
  const other=harness({enabled:true,ui:true});
  other.stored.set(KEY,JSON.stringify({choice:'decline',at:Date.now()}));other.emit('storage',{key:KEY});
  assert.equal(other.nodes.find(n=>n.className==='panel').hidden,true);assert.equal(other.tags.length,0);
});
