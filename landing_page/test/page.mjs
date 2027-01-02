// Drives a headless Firefox over WebDriver BiDi: node page.mjs PART ADDRESS. Pictures go to target/shots. `node page.mjs parts` says which parts there are.
// No check has a limit of time, as that would test the machine: each says what it waits for, and waits until it is so. What never
// comes ends with the job, and the log has the last line `wait` and what was there instead. Pauses are only there for the pictures.
import { spawn } from "node:child_process"; import { mkdtempSync, readFileSync, writeFileSync } from "node:fs"; import { join } from "node:path";
const PARTS={live,art,wide,phone,nogl,map}, AT=process.argv[3], part=process.argv[2];
if(part==="parts"){console.log(Object.keys(PARTS).join("\n"));process.exit()}
// `webgl2` is no part: it says whether this Firefox draws WebGL2, and with what.
if(part!=="webgl2"&&!Object.hasOwn(PARTS,part)){console.log(`there is no part \`${part}\``);process.exit(1)}
const S=join(import.meta.dirname,"../target"), gl=part!=="nogl", P=mkdtempSync(join(S,"profile-"));
// What the build has counted and calculated from the repository, and the page has to say.
const FACTS=JSON.parse(readFileSync(join(S,"facts.json"),"utf8")),MAP=FACTS.map,RELEASE=FACTS.release,count=n=>n.toLocaleString("en-US");
writeFileSync(join(P,"user.js"),gl?'user_pref("webgl.force-enabled",true);user_pref("gfx.webrender.software",true);':'user_pref("webgl.disabled",true);');
const fox=spawn(gl?(process.env.FIREFOX_GL||"firefox"):"firefox",["--headless","--no-remote","--profile",P,"--remote-debugging-port","0","about:blank"],{stdio:["ignore","ignore","pipe"]});
// A Firefox that ends before the part does has failed it.
let said="",done=false;const gone=why=>{if(done)return;console.log(`FAIL Firefox ${why}\n${said.slice(-2000)}`);process.exit(1)};
fox.on("error",e=>gone("does not start: "+e.message));fox.on("exit",(code,signal)=>gone(`has ended by itself: ${signal??"exit "+code}`));
const end=code=>{done=true;fox.kill();process.exit(code)};
console.log("wait Firefox");
const url=await new Promise(r=>fox.stderr.on("data",d=>{said+=d;const m=said.match(/WebDriver BiDi listening on (ws:\S+)/);if(m)r(m[1])}));
const ws=new WebSocket(url+"/session");await new Promise(r=>ws.onopen=r);let id=0;const wait=new Map,logs=[];
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.method==="network.responseCompleted"&&m.params.response.status>=400)logs.push("error: "+m.params.response.status+" "+m.params.request.url);if(m.method==="log.entryAdded")logs.push(m.params.level+": "+m.params.text);if(wait.has(m.id)){const[r,j]=wait.get(m.id);m.type==="error"?j(new Error(m.message)):r(m.result)}};
const go=(method,params={})=>new Promise((r,j)=>{wait.set(++id,[r,j]);ws.send(JSON.stringify({id,method,params}))});
const {browserVersion}=(await go("session.new",{capabilities:{}})).capabilities;await go("session.subscribe",{events:["log.entryAdded","network.responseCompleted"]});
const context=(await go("browsingContext.getTree")).contexts[0].context;
const js=async x=>{const r=await go("script.evaluate",{expression:x,target:{context},awaitPromise:true});if(r.type==="exception")throw new Error(r.exceptionDetails.text+" in "+x);return r.result?.value};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const shot=async n=>writeFileSync(join(S,"shots",n+".png"),Buffer.from((await go("browsingContext.captureScreenshot",{context})).data,"base64"));
let bad=0;const check=(n,ok,got)=>{console.log(ok?"ok  ":"FAIL",n,ok?"":got??"");if(!ok)bad++};
// Waits until `f` gives `want`, or what `want` says yes to. While the page changes, `f` can fail. Every 10 s the log gets what is there instead, if it is something new.
const until=async(n,f,want=true)=>{
 console.log("wait",n);let told,at=Date.now();
 for(;;await sleep(60)){
  let got;try{got=await f();if(typeof want==="function"?want(got):got===want)return}catch(e){got="error: "+e.message}
  if(Date.now()-at>10000){at=Date.now();if(got!==told)console.log("     there is",told=got)}
 }};
const becomes=async(n,f,want)=>{await until(n,f,want);check(n,true)};
// Until `x` has been the same for 20 frames: nothing moves it any more, however long a frame takes.
const still=x=>until(`${x} is still`,()=>js(`(async()=>{const f=()=>String(${x}),was=f();for(let i=0;i<20;i++){await new Promise(requestAnimationFrame);if(f()!==was)return false}return true})()`));
const fits=async n=>{await still("document.documentElement.scrollWidth");await becomes(n,()=>js("document.documentElement.scrollWidth-document.documentElement.clientWidth"),x=>x<=0)};
const press=(...keys)=>go("input.performActions",{context,actions:[{type:"key",id:"k",actions:keys.flatMap(c=>[{type:"keyDown",value:c},{type:"keyUp",value:c}])}]});
const type=async(sel,text)=>{await js(`{const e=document.querySelector("${sel}");e.focus();e.select()}`);await press(...text)};
// Scrolls there at once, and waits until the code of that part of the page runs.
const view=async sel=>{await js(`document.querySelector('${sel}').scrollIntoView({behavior:"instant"})`);await until(sel+" runs",()=>js(`(e=>!e||e.hasAttribute("data-bw-hydrated"))(document.querySelector('${sel}').closest("[data-bw-island]"))`))};
const click=async sel=>{await js(`document.querySelector('${sel}').scrollIntoView({block:"center",behavior:"instant"})`);const box=`(b=>[Math.round(b.x+b.width/2),Math.round(b.y+b.height/2)])(document.querySelector('${sel}').getBoundingClientRect())`;await still(box);const [x,y]=JSON.parse(await js(`JSON.stringify(${box})`));await go("input.performActions",{context,actions:[{type:"pointer",id:"m",actions:[{type:"pointerMove",x,y},{type:"pointerDown",button:0},{type:"pointerUp",button:0}]}]})};
const tab=async(root,n)=>{const b=`[...document.querySelectorAll('${root} [role=tab]')].find(b=>b.textContent.trim().toLowerCase()==='${n}')`;await view(root);await js(b+".click()");await until(`${root}: the tab ${n}`,()=>js(b+".getAttribute('aria-selected')"),"true")};
const load=async(width,height,path="")=>{await go("browsingContext.setViewport",{context,viewport:{width,height}});console.log("wait the page "+path);await go("browsingContext.navigate",{context,url:AT+path,wait:"complete"});await runs()};
const runs=()=>until("the page runs, with its fonts",()=>js("document.fonts.status==='loaded'&&document.querySelectorAll('[data-bw-on=load]').length>0&&[...document.querySelectorAll('[data-bw-on=load]')].every(e=>e.hasAttribute('data-bw-hydrated'))"));
// The code that the page has to show, as the same build has cut it out of the tested files: tools/site_data.py.
const CODE=JSON.parse(readFileSync(join(S,"code.json"),"utf8")),shown=at=>{if(!Object.hasOwn(CODE.shown,at))throw new Error("the site has no reference "+at);return CODE.shown[at]};
const code=s=>js(`[...document.querySelectorAll('${s} .source-row')].map(e=>e.textContent).join('\\n')`),same=(n,s,at)=>becomes(n,()=>code(s),at.split("\n").map(shown).join("\n"));
const text=s=>js(`document.querySelector('${s}').innerText.replace(/\\s+/g,' ')`);
if(part==='webgl2'){
 const drew=await js(`(()=>{const c=document.createElement("canvas");let why="";c.addEventListener("webglcontextcreationerror",e=>why=e.statusMessage);const g=c.getContext("webgl2");if(!g)return "no: "+why;
  g.clearColor(0,1,0,1);g.clear(g.COLOR_BUFFER_BIT);const p=new Uint8Array(4);g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,p);return p.join()==="0,255,0,255"?"yes: "+g.getParameter(g.RENDERER):"no: it drew "+p})()`).catch(e=>"no: "+e.message);
 console.log(`Firefox ${browserVersion}, WebGL2: ${drew}`);end(drew.startsWith("yes")?0:1);
}
async function live(){
 const marks=`[...document.querySelectorAll('.live-text mark')].map(m=>m.textContent).join()`,marked=(n,want)=>becomes("live: "+n,()=>js(marks),want);
 // The page is served with an answer for the first sample that somebody typed (LIVE_FIRST), before the crate is there. The crate has to say the same.
 const drawn=p=>`(p=>[...p.children].map(e=>e.tagName+" "+e.textContent).join("\\n"))(${p})`,served=await js(`fetch(location.href).then(r=>r.text()).then(t=>${drawn('new DOMParser().parseFromString(t,"text/html").querySelector(".live-text")')})`);
 check("live: the page is served with matches",served.includes("MARK "),served);await view("#live");await marked("words","sing,walking,singing");
 await tab("#live","dates");await marked("dates",x=>/^\d{4}-\d\d-\d\d/.test(x));
 await tab("#live","unicode");await marked("unicode",x=>/[^\x00-\x7f]/.test(x));
 await tab("#live","broken");await becomes("live: the crate's error",()=>js("document.querySelector('.live-error')?.textContent"),x=>x?.includes("unclosed"));await sleep(150);await shot("t-broken");
 await tab("#live","words");await becomes("live: the crate finds what the page was served with",()=>js(drawn("document.querySelector('.live-text')")),served);
 await type("#live-pattern","[hw]\\w+");await marked("typed pattern","while,walking,home");
 await type("#live-text","été 🦀 wow");await marked("typed text","wow");
 const dense=x=>x.replace(/\s+/g,"");await view("#bench");
 for(const t of [...FACTS.speed.slice(1),FACTS.speed[0]]){
  const n=t.label.toLowerCase(),was=await text("#bench .bs-rail");await tab("#bench",n);await becomes("bench: "+n,()=>text("#bench .bs-rail"),x=>x!==was);
  await becomes("bench: the sentence of "+n,async()=>dense(await text("#bench .bench-headlines p")),dense(t.headline+"%"+t.sentence));
  await becomes("bench: the rows of "+n,async()=>JSON.parse(await js("JSON.stringify([...document.querySelectorAll('#bench .bs-row-text[aria-hidden=false]')].map(r=>['.bs-lbl .bs-sr-only','.bs-gain','.bs-val-blood','.bs-val-rival'].map(c=>r.querySelector(c).innerText)))")).map(r=>dense(r.join())).join("\n"),t.rows.map(r=>dense([r.name,r.gain,r.blood,r.rust].join())).join("\n"));
  await sleep(1800);await shot("t-bench-"+n.replace(" ",""));
 }
 const boxes="[...document.querySelectorAll('#bench .bs-row-text')].map(r=>[...r.querySelectorAll('.bs-gain,.bs-val-blood,.bs-val-rival')].map(e=>{const g=document.createRange();g.selectNodeContents(e);const b=g.getBoundingClientRect();return [b.left,b.right]}))";
 await still(`JSON.stringify(${boxes})`);await becomes("bench: numbers do not touch",()=>js(boxes+".every(c=>c.every((b,i)=>!i||b[0]-c[i-1][1]>=6))"));
}
async function art(){
 const typed=f=>shown(`examples/start/${f}#install`),command=()=>js("[...document.querySelectorAll('#top .ink-scene')].find(e=>!e.inert&&e.getAttribute('aria-hidden')!=='true').querySelector('.start-lines').textContent.trim()");
 await view("#top");await becomes("hero: install for Linux",command,typed("commands.sh"));await tab("#top","windows");await becomes("hero: install for Windows",command,typed("install.ps1"));await sleep(900);await shot("t-hero-windows");
 check("hero: a link to the release",await js(`!!document.querySelector('#top a[href$="releases/tag/${RELEASE}"]')`));check("hero: the release is named",!(await js("document.documentElement.outerHTML")).includes("releases/latest"));check("no code that the release cannot run",!await js("document.documentElement.outerHTML.includes('tutorial')"));
 check("no sound",!await js("!!document.querySelector('audio,.bs-corner-btn,script[src*=audio]')"));
 // What nothing on the page changes is looked at once.
 const squares=await js("document.querySelectorAll('#features a.map-dots span').length");check("features: a square for each",squares===MAP.all,squares);
 const stamp=await js("document.querySelector('#features .bs-stamp').textContent");check("features: the numbers",stamp===`${MAP.works} of ${MAP.all}`,stamp);
 const red=await js("document.querySelectorAll('#features a.map-dots span[data-is=y]').length");check("features: a red square for each that works",red===MAP.works,red);
 const key=await js("[...document.querySelectorAll('#features .map-key .map-dots')].map(e=>e.textContent).join()");check("features: the key adds up",key.match(/\d+/g).reduce((a,b)=>a+ +b,0)===MAP.all,key);
 const crates=JSON.parse(await js("JSON.stringify([...document.querySelectorAll('#crates .crates li')].map(l=>l.textContent))"));
 check("crates: all of them",crates.join()===FACTS.crates.join(),crates.join());
 let was=(await text("#crates")).toLowerCase();check("crates: their number",was.startsWith(`${FACTS.crate_count} crates`),was);
 check("crates: their tests",was.includes(`${count(FACTS.tests_pass)} of ${count(FACTS.tests_all)} of the crates' own tests pass from blood, in the ${FACTS.ported} crates`),was);check("no word of a way that is gone",!/\bbridges?\b|blood::/i.test(await js("document.body.innerText")));was=await text("#not-yet");check("not yet: each line of not-yet.toml",FACTS.not_yet.length>0&&FACTS.not_yet.every(l=>was.toLowerCase().includes(l.toLowerCase())),was);check("not yet: the number of features",was.includes(`${MAP.all-MAP.works} of ${MAP.all} features`),was);
 const E="examples/crates/";await same("import: the two files are those of the example","#import",E+"package.blood#named\n"+E+"src/main.blood#used");const open=()=>js("[...document.querySelectorAll('#import .home-source')].map(e=>getComputedStyle(e).display).join()");await becomes("import: the first file is open",open,"block,none");await js("document.querySelector('#file-main').click()");await becomes("import: the other file",open,"none,block");await view("#import");await sleep(300);await shot("t-import");
 // Each side of a row against the words of the tested files, in the order of the builder.
 const cross=JSON.parse(await js("JSON.stringify([...document.querySelectorAll('#types .cross li code')].map(c=>c.textContent))"));check("types: each side is its file",cross.length>0&&cross.join("\n")===CODE.words.join("\n"),cross.join("\n"));
 const B="examples/borrowing/";await view("#borrowing");was=await text("#borrowing");await same("borrowing: the function is its file",".loan-compare .home-source",B+"bridge/src/lib.rs#longer");await same("borrowing: the call is its test",".loan-compare .rust-example",B+"src/main.blood#call");
 await js("[...document.querySelectorAll('#borrowing *')].filter(b=>b.textContent.trim().startsWith('swap')&&!b.textContent.includes('inputs')).at(-1).click()");await becomes("borrowing: swap",()=>text("#borrowing"),x=>x!==was);await same("borrowing: swapped, the other test",".loan-compare .rust-example",B+"src/main.blood#call-swapped");await same("borrowing: swapped, the other refusal",".loan-caller",B+"refused/src/move_too_soon_swapped.blood#refused");
 await tab("#borrowing","move too soon");await becomes("borrowing: the compiler's words",()=>js("(e=>getComputedStyle(e).visibility==='visible'?e.textContent:'not visible')(document.querySelector('.loan-error'))"),shown(B+"expected/move-too-soon-swapped.txt"));await sleep(1500);await shot("t-borrow-bad");
 const SERDE="examples/serde/";await view("#meta");await sleep(1800);await shot("t-serde");await same("serde: the struct is its file","#meta",SERDE+"src/main.blood#observation");
 const json=()=>js("(()=>{const f=e=>e.nodeType===3?e.data:e.getAttribute('aria-hidden')==='true'?'':[...e.childNodes].map(f).join('');const [target,tail]=document.querySelector('#meta .observed-json').children,[crater,end]=tail.children;return [f(target.previousSibling),'  '+f(target),...f(crater)?['  '+f(crater)]:[],f(end)].join('\\n')+'\\n'})()");
 const wrote=(n,f)=>becomes("serde: "+n,json,shown(SERDE+f)+"\n");
 await wrote("what is in herschel.txt","expected/herschel.txt");await click("#meta [aria-label=Herschel]");await wrote("no crater","expected/none.txt");await click("#meta [aria-label=Merlin]");await wrote("Merlin","expected/merlin.txt");await click("#meta [aria-label=Arthur]");await wrote("Arthur","expected/arthur.txt");await sleep(900);await shot("t-serde-2");
}
async function wide(){
 for(const w of [1440,1024,768,390,320]){
  await load(w,844);for(const [r,ns] of [["#top",["windows"]],["#bench",["small calls","http"]],["#live",["broken"]],["#borrowing",["move too soon"]]])for(const n of ns){await tab(r,n);await fits(`no sideways scroll at ${w}: ${n}`)}
  await becomes("types: nothing sticks out at "+w,()=>js("[...document.querySelectorAll('#types .cross li > *')].filter(c=>c.scrollWidth>c.clientWidth&&c.className!=='wire').map(c=>c.textContent).join()"),"");
 }
}
async function phone(){await load(390,844);for(const [i,s] of ["#top","#import","#features","#bench","#live","#borrowing","#meta","#types","#crates"].entries()){await view(s);await sleep(1800);await shot("t-phone-"+i)}}
async function nogl(){await view("#bench");await becomes("plain bars without WebGL",()=>js("'noGl' in document.documentElement.dataset&&getComputedStyle(document.querySelector('.bs-fallback-bars')).display"),"grid");await sleep(1800);await shot("t-nogl")}
async function map(){
 const all=".map-rows li:not([data-is=h])",rows=()=>js(`document.querySelectorAll('${all}').length`),find=x=>type("#map-find",x);
 await js("document.querySelector('#top a[href$=\"feature-map.html\"]').click()");await becomes("map: the link in the hero",()=>js("location.pathname.endsWith('/feature-map.html')&&!!document.querySelector('#map')"));await runs();
 await becomes("map: all rows",rows,MAP.all+MAP["left out"]);await sleep(1500);await shot("t-map");await becomes("map: the numbers in its head",async()=>(await text(".map-head .bs-stamp")).toLowerCase(),`${MAP.works} of ${MAP.all}`);
 for(const [name,k] of Object.entries(MAP).filter(([name])=>name!=="all")){await tab("#map",`${name} ${k}`);await becomes(`map: ${name} ${k}`,rows,k)}
 await becomes("map: dots follow",()=>js("document.querySelectorAll('.map-dots span:not([data-off])').length"),0);
 await tab("#map","all");await find("HashMap");await becomes("map: search",()=>js(`(l=>l.length>3&&l.every(l=>(l.id+l.textContent).toLowerCase().includes('hashmap')))([...document.querySelectorAll('${all}')])`));await sleep(300);await shot("t-map-find");
 await find("zzzz");await becomes("map: nothing found",()=>js("!!document.querySelector('.map-none')"));
 await find("a");await becomes("map: letters after nothing",rows,n=>n>0);
 for(const w of [1440,1024,768,390,320]){await load(w,844,"feature-map.html");await fits("map: no sideways scroll at "+w);if(w===390){await js("document.querySelector('#g-type').scrollIntoView()");await sleep(300);await shot("t-map-phone")}}
 await load(1440,900,"feature-map.html");await js("document.querySelector('#g-closure').scrollIntoView()");await sleep(400);await shot("t-map-rows");
}
try{
 await load(1440,900);
 // The page says itself where it does without WebGL.
 const without=()=>js("[...document.querySelectorAll('html[data-no-gl],canvas[data-bw-gpu=none]')].map(e=>e.id||e.tagName).join()");
 if(gl){await view("#bench");await becomes("the page draws with WebGL",()=>js("getComputedStyle(document.querySelector('.bs-fallback-bars')).display"),"none");check("nothing does without WebGL",!await without(),await without())}
 await PARTS[part]();
 if(gl)check("nothing does without WebGL at the end",!await without(),await without());
 const errors=logs.filter(l=>l.startsWith("error"));check("no console errors",!errors.length,errors.slice(0,5).join("\n"));
}catch(e){console.log("CRASH",e.message);bad++}
console.log(bad?bad+" failed":"all passed");end(bad?1:0);
