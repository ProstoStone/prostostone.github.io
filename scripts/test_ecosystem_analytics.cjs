const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const {test} = require('node:test');
const source = fs.readFileSync(path.join(__dirname, '../assets/ecosystem-analytics.js'), 'utf8');
const KEY = 'mf-analytics-consent-v1';
const ID = 116776326;
function harness({enabled=false, choice, url='https://prostostone.github.io/objections/en/cr-001.html', referrer='https://example.org/referrer?private=SECRET', text=false, gpc=false, dnt='0', old=false, iframe=false, privateReady=false}={}) {
  const current=new URL(url), stored=new Map(), tags=[], replies=[];
  if(choice) stored.set(KEY,JSON.stringify({choice, at:Date.now()-(old?181*86400000:0)}));
  let reloads=0;
  const location={...current,href:current.href,origin:current.origin,pathname:current.pathname,search:current.search,hash:current.hash,reload(){reloads++;}};
  const document={readyState:'complete',referrer,documentElement:{dataset:privateReady?{mfSearchPrivacy:'history-v1'}:{}},addEventListener(){},querySelector(){return text?{}:null;},createElement(){return {dataset:{},remove(){}};},head:{appendChild(tag){tags.push(tag);}}};
  const window={addEventListener(){},ym(...args){replies.push(args);}};
  window.top=iframe?{}:window;
  const context={window,document,location,navigator:{globalPrivacyControl:gpc,doNotTrack:dnt},localStorage:{getItem:k=>stored.get(k),setItem:(k,v)=>stored.set(k,v)},URL, Date, Set, JSON, Number};
  vm.runInNewContext(enabled?source.replace('const COLLECTION_ENABLED = false;', 'const COLLECTION_ENABLED = true;'):source,context);
  return {api:window.ecosystemAnalytics,window,tags,replies,stored,reloads:()=>reloads};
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
