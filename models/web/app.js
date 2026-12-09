"use strict";
const byId = id => document.getElementById(id);
const references = new Set(["none", "scale", "scale_wave"]);
const fixedWaves = new Set(["crw", "rad_wave", "full", "scale_wave"]);
const transferKey = "cageo-model-observations";
const groupColors = {A: "#176a5c", B: "#a2502a"};
const schemeHelp = {
  Balanced: "Train on A and predict B, then reverse. Pool one held-out error per station.",
  Geographic: "Withhold each geographic region in turn and fit on all other regions.",
  "Leave one out": "Withhold each station in turn. Wavelength and coefficients are refitted on its training set.",
  "Full sample": "Fit and score the same stations. These errors describe calibration."
};
const schemeNames = {Balanced:"Reciprocal A/B holdout", Geographic:"Regional holdout", "Leave one out":"Station holdout", "Full sample":"All-station calibration"};
let metadata, stations, source, currentRun, currentModel, currentFold, busy = false;
const format = (value, places=3) => Number.isFinite(value) ? value.toFixed(places) : "—";
const numberWithUnit = value => format(value) + " m";

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function tableRow(table, values) {
  const tr = table.insertRow();
  for (const value of values) tr.insertCell().textContent = value;
  return tr;
}
function showError(message="") {
  byId("error").textContent = message;
  byId("error").hidden = !message;
}
function selections() {
  return Array.from(document.querySelectorAll('input[name="model"]:checked'), input => input.value);
}
function addModels() {
  for (const [key, name] of Object.entries(metadata.labels)) {
    const input = element("input"); input.type="checkbox"; input.name="model"; input.value=key;
    input.checked = metadata.defaults.models.includes(key);
    const label = element("label"); label.append(input, element("span", name));
    byId(references.has(key) ? "references" : "models").append(label);
  }
}
function sourceInfo() {
  byId("datasetName").textContent = source;
  const nA = stations.filter(s => s.group === "A").length;
  const nB = stations.filter(s => s.group === "B").length;
  const nRegion = new Set(stations.map(s => s.region)).size;
  byId("datasetStats").textContent = stations.length+" stations · "+nA+" A / "+nB+" B · "+nRegion+" region"+(nRegion === 1 ? "" : "s");
}
function syncControls() {
  const keys = selections();
  const needsFixed = keys.some(k => fixedWaves.has(k)), needsSearch = keys.includes("crw_profile");
  byId("fixedControl").hidden = !needsFixed; byId("fixed").disabled = !needsFixed;
  byId("searchControl").hidden = !needsSearch; byId("search").disabled = !needsSearch;
  byId("waveSettings").hidden = !needsFixed && !needsSearch;
  byId("fit").disabled = !keys.length;
  byId("schemeHelp").textContent = schemeHelp[byId("scheme").value];
}
function invalidate() {
  currentRun = null; currentModel = null; currentFold = null;
  byId("results").hidden = true; byId("empty").hidden = false;
  byId("status").textContent = ""; showError(); syncControls();
}
function setBusy(value) {
  busy=value; byId("setup").disabled=value;
  byId("status").classList.toggle("fit-busy", value);
  byId("status").textContent=value ? "Fitting the selected models in Python…" : "";
  byId("fit").textContent=value ? "Fitting models…" : "Fit selected models";
}
async function fit(event) {
  if (event) event.preventDefault();
  if (busy || !selections().length) return;
  invalidate();
  const fixedKm = byId("fixed").disabled ? metadata.defaults.fixed_km : Number(byId("fixed").value);
  if (!Number.isFinite(fixedKm) || fixedKm <= 0) return showError("Enter a positive, finite fixed wavelength in kilometres.");
  const settings = {models:selections(), scheme:byId("scheme").value, fixed_km:fixedKm, search:byId("search").value};
  byId("empty").hidden=true; setBusy(true);
  try {
    const response = await fetch("/api/fit", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({source, observations:stations, settings})});
    const run = await response.json();
    if (!response.ok) throw Error(run.error || "The Python estimator could not complete the run.");
    currentRun=run; showScores(); byId("results").hidden=false;
    const preferred = run.models.find(m => m.key==="crw_profile") || run.models[0];
    byId("detail").hidden=!preferred;
    if (preferred) selectModel(preferred);
  } catch (error) {
    showError("Fit failed. "+error.message); byId("empty").hidden=false;
  } finally { setBusy(false); }
}
function showScores() {
  const run = currentRun, rows = byId("scoreRows"), complete = run.models;
  rows.textContent=""; byId("failures").textContent="";
  const inSample = run.settings.scheme === "Full sample";
  byId("compareInfo").textContent = schemeNames[run.settings.scheme]+" · "+run.observations.length+" stations · "+complete.length+" completed model"+(complete.length===1?"":"s");
  byId("rmsHead").textContent = inSample ? "Calibration RMS (m)" : "Pooled RMS (m)";
  const max = Math.max(1, ...complete.map(m=>m.rms_m));
  for (const model of complete) {
    const tr=rows.insertRow(); tr.dataset.key=model.key;
    const btn=element("button",model.title,"score-row-button"); btn.type="button"; btn.setAttribute("aria-pressed","false");
    btn.onclick=()=>selectModel(model); tr.insertCell().append(btn); tr.insertCell().textContent=model.p;
    const bar=element("span",undefined,"bar"); bar.setAttribute("aria-hidden","true");
    const fill=element("i"); fill.style.width=(100*model.rms_m/max)+"%"; bar.append(fill);
    const score=element("span",undefined,"rms"); score.append(bar,element("span",format(model.rms_m))); tr.insertCell().append(score);
  }
  byId("baseline").textContent="Uncorrected vector RMS: "+numberWithUnit(run.uncorrected_rms_m)+". "+(inSample?"Every value is an in-sample calibration error.":"RMS pools squared east and north residuals, giving each held-out station equal weight.");
  byId("failures").hidden=!run.unavailable.length;
  for (const m of run.unavailable) byId("failures").append(element("li",m.title+" · "+m.fold+" — "+m.reason));
}
function selectModel(model) {
  const previousFold = currentFold ? currentFold.fold : null;
  currentModel=model;
  for (const tr of byId("scoreRows").rows) {
    const selected=tr.dataset.key===model.key; tr.classList.toggle("selected",selected);
    tr.querySelector("button").setAttribute("aria-pressed",String(selected));
  }
  byId("detailTitle").textContent=model.title;
  const select=byId("fold"); select.textContent="";
  const scheme = currentRun.settings.scheme;
  byId("foldLabel").textContent=scheme==="Geographic"?"Held-out region":scheme==="Leave one out"?"Held-out station":"Training set";
  for(const [i, fold] of model.folds.entries()){
    let label=fold.fold;
    if (scheme==="Balanced") label=label==="Train A" ? "Train A → test B" : "Train B → test A";
    const option=element("option",label); option.value=i; select.append(option);
  }
  const keep=model.folds.findIndex(f=>f.fold===previousFold); select.value=String(Math.max(0,keep));
  showFold();
}
function showFold(){
  currentFold=currentModel.folds[Number(byId("fold").value)];
  const f=currentFold, inSample=currentRun.settings.scheme==="Full sample";
  byId("foldCount").textContent=inSample ? f.train_n+" calibration stations" : f.train_n+" training · "+f.test_n+" held out";
  byId("trainRms").textContent=numberWithUnit(f.train_rms_m);
  byId("scoredLabel").textContent=inSample?"Calibration RMS":"Holdout RMS";
  byId("testRms").textContent=numberWithUnit(f.test_rms_m);
  byId("testRms").parentElement.hidden=inSample;
  byId("parameters").textContent="";
  for (const [key, value] of Object.entries(f.parameters)) {
    const [symbol, description, unit]=metadata.parameters[key];
    const fixed=key==="lambda_km"&&currentModel.key!=="crw_profile";
    const tr=tableRow(byId("parameters"),[symbol,description+(fixed?" (prescribed)":""),format(value),unit]);
    tr.cells[2].className="right";
  }
  byId("paramNotes").textContent = !Object.keys(f.parameters).length ? "No coefficients are estimated for this reference." : f.notes.join(" ");
  byId("candidateBox").hidden=!f.candidates.length; byId("candidates").textContent="";
  for (const c of f.candidates) tableRow(byId("candidates"),[c.location,format(c.lambda_km),format(c.training_sse_m2)]);
  const rows = foldPredictions();
  byId("stationTable").textContent="";
  for (const {p, s, r} of rows) tableRow(byId("stationTable"),[s.station,s.group,format(r,1),format(p.residual_x_m),format(p.residual_y_m),format(p.error_m)]);
  plot();
}
function foldPredictions(){
  return currentModel.predictions.filter(p=>p.fold===currentFold.fold).map(p=>{
    const s=currentRun.observations[p.row]; return {p,s,r:Math.hypot(s.x,s.y)/1000};
  });
}
function svg(tag, attrs, text, parent=byId("chart")) {
  const e=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for (const [k,v] of Object.entries(attrs)) e.setAttribute(k,String(v));
  if (text!==undefined) e.textContent=text;
  parent.append(e);return e;
}
const line=(x1,y1,x2,y2,stroke="#dbe5df",width=1)=>svg("line",{x1,y1,x2,y2,stroke,"stroke-width":width});
const plotText=(x,y,txt,anchor="middle",size=12)=>svg("text",{x,y,"text-anchor":anchor,"font-size":size},txt);
function niceStep(range,nTicks=5) {
  const rough=Math.max(range,1e-9)/nTicks, power=10**Math.floor(Math.log10(rough)), norm=rough/power;
  return (norm<=1?1:norm<=2?2:norm<=5?5:10)*power;
}
function tickLabel(value) {
  if (value===0) return "0";
  return Number(value.toPrecision(4)).toString();
}
function mark(entry,x,y,vector) {
  const {s,p,r}=entry, color=groupColors[s.group] || "#566d67";
  const tip=s.station+" · "+s.group+" · "+format(r,1)+" km · east "+numberWithUnit(p.residual_x_m)+", north "+numberWithUnit(p.residual_y_m)+" · error "+numberWithUnit(p.error_m);
  const g=svg("g",{tabindex:"0",role:"img","aria-label":tip});svg("title",{},tip,g);
  if(vector){
    const xe=x+vector[0],ye=y+vector[1],d=Math.hypot(...vector);
    if(d>0.5){
      svg("line",{x1:x,y1:y,x2:xe,y2:ye,stroke:color,"stroke-width":1.5},undefined,g);
      const ux=vector[0]/d,uy=vector[1]/d,h=Math.min(5,d*.5),w=h*.52;
      svg("polygon",{points:[[xe,ye],[xe-h*ux-w*uy,ye-h*uy+w*ux],[xe-h*ux+w*uy,ye-h*uy-w*ux]].map(v=>v.join(",")).join(" "),fill:color},undefined,g);
    }
  }
  if (s.group==="B") {
    const size=vector?3:5; svg("path",{d:"M"+x+" "+(y-size)+"l"+size+" "+(size*1.8)+"h"+(-2*size)+"z",fill:color,stroke:"#fff","stroke-width":.7},undefined,g);
  } else svg("circle",{cx:x,cy:y,r:vector?2.6:4.5,fill:color,stroke:"#fff","stroke-width":.7},undefined,g);
  const reveal=()=>{byId("plotHint").textContent=tip;};g.onfocus=reveal;g.onmouseenter=reveal;g.onclick=reveal;
}
function plot(){
  if (!currentModel || !currentFold) return;
  const rows=foldPredictions(), chart=byId("chart");chart.textContent="";
  const mode=byId("plotMode").value, lx=64, rx=615, top=35, bot=244;
  byId("plotHint").textContent="Hover, tap or focus a station to read its residual components.";
  svg("circle",{cx:lx+4,cy:14,r:4,fill:groupColors.A});
  plotText(lx+13,18,"A","start",12);
  svg("path",{d:"M"+(lx+41)+" 9l5 9h-10z",fill:groupColors.B});
  plotText(lx+51,18,"B","start",12);
  if(mode==="distance"){
    const dx=niceStep(Math.max(1,...rows.map(v=>v.r))),dy=niceStep(Math.max(1,...rows.map(v=>v.p.error_m)));
    const xmax=dx*Math.ceil(Math.max(1,...rows.map(v=>v.r))/dx),ymax=dy*Math.ceil(Math.max(1,...rows.map(v=>v.p.error_m))/dy);
    const X=v=>lx+v/xmax*(rx-lx),Y=v=>bot-v/ymax*(bot-top);
    for(let i=0;i<=xmax/dx+.01;i++){const v=i*dx;line(X(v),top,X(v),bot);plotText(X(v),bot+17,tickLabel(v));}
    for(let j=0;j<=ymax/dy+.01;j++){const v=j*dy;line(lx,Y(v),rx,Y(v));plotText(lx-9,Y(v)+4,tickLabel(v),"end");}
    plotText((lx+rx)/2,289,"Distance from origin (km)");plotText(14,(top+bot)/2,"Vector error (m)").setAttribute("transform","rotate(-90 14 "+((top+bot)/2)+")");
    rows.forEach(v=>mark(v,X(v.r),Y(v.p.error_m)));
    byId("plotCaption").textContent="Length of each two-component residual against distance from the datum origin.";
  } else {
    const xs=[0,...rows.map(v=>v.s.x/1000)],ys=[0,...rows.map(v=>v.s.y/1000)];
    const xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
    const rangeX=Math.max(1,xmax-xmin),rangeY=Math.max(1,ymax-ymin);
    const sc=Math.min((rx-lx-88)/rangeX,(bot-top-68)/rangeY);
    const X=v=>(lx+rx)/2+(v-(xmax+xmin)/2)*sc,Y=v=>(top+bot)/2-(v-(ymax+ymin)/2)*sc;
    const step=niceStep(Math.max(rangeX,rangeY),4);
    for(let i=Math.ceil(((lx-X(0))/sc)/step);i<=Math.floor(((rx-X(0))/sc)/step);i++){const v=i*step;line(X(v),top,X(v),bot,i===0?"#9fb1a9":"#e0e8e2");plotText(X(v),bot+17,tickLabel(v));}
    for(let i=Math.ceil(((Y(0)-bot)/sc)/step);i<=Math.floor(((Y(0)-top)/sc)/step);i++){const v=i*step;line(lx,Y(v),rx,Y(v),i===0?"#9fb1a9":"#e0e8e2");plotText(lx-8,Y(v)+4,tickLabel(v),"end");}
    plotText((rx+lx)/2,289,"Chart east (km)");plotText(14,(top+bot)/2,"Chart north (km)").setAttribute("transform","rotate(-90 14 "+((top+bot)/2)+")");
    const maxErr=Math.max(1e-9,...rows.map(v=>v.p.error_m)),factor=32/maxErr,unit=niceStep(maxErr,2);
    line(rx-94,15,rx-94+factor*unit,15,"#536d63",1.7);plotText(rx-88+factor*unit,19,tickLabel(unit)+" m","start",11);
    svg("path",{d:"M"+(X(0)-4)+" "+Y(0)+"h8M"+X(0)+" "+(Y(0)-4)+"v8",stroke:"#243f37","stroke-width":1.6});
    rows.forEach(v=>mark(v,X(v.s.x/1000),Y(v.s.y/1000),[v.p.residual_x_m*factor,-v.p.residual_y_m*factor]));
    byId("plotCaption").textContent="Arrows show observed minus predicted displacement. The cross marks the fixed origin.";
  }
}
function save(content, filename, type) {
  const url=URL.createObjectURL(new Blob([content],{type})), a=element("a");
  a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function csvValue(value){
  if (value===undefined || value===null) return "";
  if (typeof value==="number")return String(value);
  const raw=String(value), text=/^\s*[=+@-]/.test(raw) ? "'"+raw : raw;
  return '"'+text.replace(/"/g,'""')+'"';
}
function saveCsv(kind){
  if (!currentRun) return;
  const run=currentRun,s=run.settings, base=["model","model_name","validation"];
  let headers,rows=[];
  if(kind==="scores"){
    headers=[...base,"free_parameters","scored_stations","vector_rms_m","uncorrected_rms_m","prescribed_lambda_km","profile_interval_km"];
    for(const m of run.models)rows.push([m.key,m.title,s.scheme,m.p,m.predictions.length,m.rms_m,run.uncorrected_rms_m,fixedWaves.has(m.key)?s.fixed_km:"",m.key==="crw_profile"?s.search:""]);
  }else if(kind==="parameters"){
    const names=Object.keys(metadata.parameters);
    headers=[...base,"fold","n_train","n_scored","training_rms_m","scored_rms_m",...names,"lambda_mode","notes"];
    for(const m of run.models)for(const f of m.folds)rows.push([m.key,m.title,s.scheme,f.fold,f.train_n,f.test_n,f.train_rms_m,f.test_rms_m,...names.map(k=>f.parameters[k]),m.key==="crw_profile"?"estimated":fixedWaves.has(m.key)?"prescribed":"",f.notes.join(" ")]);
  }else{
    headers=[...base,"fold","id","station","code","group","region","chart_x_m","chart_y_m","observed_x_m","observed_y_m","predicted_x_m","predicted_y_m","residual_x_m","residual_y_m","vector_error_m"];
    for(const m of run.models)for(const p of m.predictions){
      const r=run.observations[p.row];rows.push([m.key,m.title,s.scheme,p.fold,r.id,r.station,r.code,r.group,r.region,r.x,r.y,r.dx,r.dy,p.predicted_x_m,p.predicted_y_m,p.residual_x_m,p.residual_y_m,p.error_m]);
    }
  }
  save([headers,...rows].map(row=>row.map(csvValue).join(",")).join("\r\n")+"\r\n","displacement-"+kind+".csv","text/csv;charset=utf-8");
}
async function importObservations(event){
  const file=event.target.files[0];if(!file)return;
  byId("setup").disabled=true;
  try{
    const parsed=JSON.parse((await file.text()).replace(/^\uFEFF/,""));
    if(!Array.isArray(parsed)||!parsed.length||!parsed.every(s=>s&&typeof s.station==="string"&&["x","y","dx","dy"].every(k=>Number.isFinite(s[k]))&&["A","B"].includes(s.group)&&typeof s.region==="string"))throw Error("Choose the complete observations JSON exported from the grouping tool.");
    stations=parsed;source=file.name;sourceInfo();invalidate();
    try { sessionStorage.removeItem(transferKey); } catch (_) {}
  }catch(e){ showError("Import failed. "+e.message); }
  finally{ byId("file").value="";byId("setup").disabled=false; }
}
async function start(){
  if(location.protocol==="file:"){
    document.querySelector(".layout").hidden=true;byId("python").hidden=true;
    document.querySelector("nav").hidden=true;return;
  }
  byId("fileMode").hidden=true;byId("setup").disabled=true;
  try{
    const response=await fetch("/api/example");if(!response.ok)throw Error("The example dataset could not be loaded.");
    metadata=await response.json();stations=metadata.observations;source="Balanacan manuscript data";
    try {
      const transfer=JSON.parse(sessionStorage.getItem(transferKey));
      if (transfer && Array.isArray(transfer.observations) && transfer.observations.length) {
        stations=transfer.observations;source=String(transfer.source);
      }
    } catch (_) {}
    addModels();sourceInfo();syncControls();
    byId("settings").onsubmit=fit;
    for(const id of ["models","references","scheme","search"]) byId(id).onchange=invalidate;
    byId("fixed").oninput=invalidate;byId("file").onchange=importObservations;
    byId("restore").onclick=()=>{try{sessionStorage.removeItem(transferKey);}catch(_){} stations=metadata.observations;source="Balanacan manuscript data";sourceInfo();invalidate();};
    byId("fold").onchange=showFold;byId("plotMode").onchange=plot;
    byId("scoresCsv").onclick=()=>saveCsv("scores");byId("coeffCsv").onclick=()=>saveCsv("parameters");byId("stationCsv").onclick=()=>saveCsv("predictions");
    byId("runJson").onclick=()=>{if(currentRun)save(JSON.stringify(currentRun,null,2)+"\n","displacement-run.json","application/json");};
    byId("setup").disabled=false;await fit();
  }catch(e){byId("status").textContent="";showError("Could not connect to the estimator. "+e.message);}
}
start();
