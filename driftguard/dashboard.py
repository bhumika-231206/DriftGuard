"""Self-contained, offline dashboard; no external scripts or network requests."""
import json
from pathlib import Path

TEMPLATE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DriftGuard | Model health</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#edf2f5;color:#182837;font:15px system-ui,sans-serif}header{background:#102631;color:#fff;padding:24px 5%;display:flex;align-items:center;justify-content:space-between;gap:16px}header strong{font-size:24px;letter-spacing:-1px}header span{color:#a9cec9;font-size:13px}main{max-width:1250px;margin:auto;padding:28px}h1{font-size:30px;margin:0 0 5px;letter-spacing:-1px}h2{font-size:18px;margin:0 0 18px}p{color:#526775;line-height:1.5}label{font-weight:650;font-size:13px}select,input,button{font:inherit;border:1px solid #b9cbd1;border-radius:7px;background:white;color:#182837;padding:10px}button{cursor:pointer;background:#15756b;color:#fff;border:0;font-weight:650}button:hover{background:#105c54}.toolbar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:22px 0}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:15px}.panel,.metric{background:white;border:1px solid #dce5e9;border-radius:12px;padding:20px;box-shadow:0 2px 8px #23425408}.metric span{font-size:13px;color:#526775}.metric strong{display:block;font-size:25px;margin-top:8px;overflow-wrap:anywhere}.layout{display:grid;grid-template-columns:1.6fr 1fr;gap:16px;margin-top:16px}.panel{min-width:0}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:11px 9px;border-bottom:1px solid #e6ecef;white-space:nowrap}th{color:#526775;font-weight:600}.alert{color:#ad3819}.clear{color:#087769}.limited,.insufficient{color:#94600b}.track{display:flex;align-items:center;gap:10px;margin:10px 0}.track span{width:80px;flex-shrink:0;font-size:13px}.bar{height:12px;background:#e8eff0;border-radius:4px;flex:1;overflow:hidden}.fill{height:100%;background:#15756b;border-radius:4px}.reference{background:#809aa6}.note{padding:12px;background:#eef5f4;border-radius:8px;line-height:1.5}ul{padding-left:20px}li{margin:8px 0}[hidden]{display:none!important}footer{font-size:13px;color:#526775;margin-top:24px} @media(max-width:820px){.cards{grid-template-columns:repeat(2,1fr)}.layout{grid-template-columns:1fr}main{padding:15px}header{padding:18px}}
</style>
<header><strong>◈ DriftGuard</strong><span>LOCAL MODEL MONITORING / v0.2</span></header>
<main><h1>Model health overview</h1><p id="context"></p>
<div class="toolbar"><label for="batch">Batch</label><select id="batch"></select><button id="export">Export evidence JSON</button></div>
<section class="cards" id="cards" aria-label="Batch summary"></section>
<div class="layout"><section class="panel"><h2>Distribution diagnostics</h2><label for="filter">Filter features</label> <input id="filter" placeholder="Feature name" type="search"><div class="table-wrap"><table><thead><tr><th>Feature</th><th>KS D</th><th>BH q</th><th>PSI</th><th>Missing Δ</th><th>Signal</th></tr></thead><tbody id="features"></tbody></table></div><p>KS requires minimum samples; q-values correct for multiple tests. PSI is descriptive, not a standalone alert rule.</p></section>
<section class="panel"><h2>Labeled performance</h2><div id="performance"></div></section></div>
<section class="panel" style="margin-top:16px"><h2>Incident evidence</h2><ul id="alerts"></ul><div class="note">Investigate drift and quality signals independently. Performance loss requires observed labels; these indicators do not establish causality or trigger retraining.</div></section>
<div class="layout" id="advanced" hidden><section class="panel"><h2>Uncertainty &amp; triage</h2><div id="uncertainty"></div><ul id="triage"></ul></section>
<section class="panel"><h2>Subgroup audit</h2><div id="groups"></div><p>Descriptive gaps; not a fairness certification.</p></section></div>
<section class="panel" id="comparisonPanel" hidden style="margin-top:16px"><h2>Model comparison · common labeled cohort</h2><div id="comparison"></div></section>
<footer>Aggregate-only evidence • offline dashboard • no network requests</footer></main>
<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
const reports=JSON.parse(document.getElementById("data").textContent);
const byId=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const fmt=(n,d=3)=>n===null||n===undefined?"—":Number(n).toFixed(d);
const pct=n=>n===null||n===undefined?"—":(n*100).toFixed(1)+"%";
const select=byId("batch");
reports.forEach((r,i)=>{const o=el("option",r.model_id+" / "+r.batch_id);o.value=i;select.append(o);});
function draw(){
 const r=reports[Number(select.value)];if(!r){byId("context").textContent="No reports available";return;}
 byId("context").textContent=r.model_id+" • "+r.batch_id+" • "+r.reference_rows+" reference / "+r.current_rows+" current rows";
 const p=r.performance;const cards=byId("cards");cards.replaceChildren();
 [["Overall status",r.status.toUpperCase(),r.status],["Alerts",r.alerts.length,""],["Current AUROC",fmt(p.current.auc),""] ,["Label coverage",pct(p.current.coverage),""]].forEach(([label,val,cls])=>{const c=el("div",undefined,"metric");c.append(el("span",label),el("strong",val,cls));cards.append(c);});
 const rows=byId("features");rows.replaceChildren();
 const query=byId("filter").value.toLowerCase();
 r.distributions.filter(f=>f.feature.toLowerCase().includes(query)).forEach(f=>{const row=el("tr");[f.feature,fmt(f.ks),fmt(f.q,5),fmt(f.psi),pct(f.missing_delta),f.missing_alert?"missing alert":f.drift].forEach((v,i)=>row.append(el("td",v,i===5?(f.missing_alert?"alert":f.drift):"")));rows.append(row);});
 const perf=byId("performance");perf.replaceChildren(el("p",p.comparable?"Comparable labeled batches":"Limited evidence — degradation is unknown."));
 for(const [key,label] of [["auc","AUROC"],["accuracy","Accuracy"],["f1","F1"],["brier","Brier ↓"]]){
 perf.append(el("strong",label));
 for(const [k,style] of [["reference","reference"],["current",""]]){const value=p[k][key];const tr=el("div",undefined,"track");const bar=el("div",undefined,"bar");const fill=el("div",undefined,"fill "+style);fill.style.width=(value===null?0:Math.max(0,Math.min(100,value*100)))+"%";bar.append(fill);tr.append(el("span",k),bar,el("small",fmt(value)));perf.append(tr);}
 }
 perf.append(el("p","AUROC drop: "+fmt(p.auc_drop)+" · Brier increase: "+fmt(p.brier_increase)));
 const alerts=byId("alerts");alerts.replaceChildren();
 if(!r.alerts.length)alerts.append(el("li","No threshold alerts. Limited evidence may still require investigation."));
 r.alerts.forEach(a=>alerts.append(el("li",a.type+" — "+a.subject)));
 const comparison=byId("comparison");comparison.replaceChildren();byId("comparisonPanel").hidden=!r.model_comparison;
 if(r.model_comparison){const m=r.model_comparison;comparison.append(el("p","Current cohort: "+m.current_n+" / "+m.current_total+" rows · "+m.status));for(const row of m.models)comparison.append(el("p",row.model+" · AUROC "+fmt(row.current.auc)+" · Brier "+fmt(row.current.brier)+" · AUROC drop "+fmt(row.auc_drop)));}
 const adv=byId("advanced");adv.hidden=!r.uncertainty;
 const unc=byId("uncertainty"),tri=byId("triage"),groups=byId("groups");
 unc.replaceChildren();tri.replaceChildren();groups.replaceChildren();
 if(r.uncertainty){
   unc.append(el("p",r.uncertainty.method+" · "+r.uncertainty.status));
   for(const key of ["auc_drop","brier_increase"]){
     const ci=r.uncertainty[key];unc.append(el("p",key+": "+(ci?fmt(ci.lower)+" to "+fmt(ci.upper):"insufficient evidence")));
   }
   for(const f of r.triage.findings)tri.append(el("li",f.signal+" — "+f.subject+": "+f.next_step));
   if(r.subgroups){
      for(const g of r.subgroups.groups){
        groups.append(el("strong",g.group),el("p",g.status+" · current n "+(g.current_n??"suppressed")+" · AUROC "+fmt(g.metrics?.auc)+" · TPR "+fmt(g.metrics?.tpr)+" · FPR "+fmt(g.metrics?.fpr)));
      }
      const gap=r.subgroups.current_max_minus_min;
      groups.append(el("p","TPR gap "+fmt(gap.tpr)+" · FPR gap "+fmt(gap.fpr)+" · selection gap "+fmt(gap.selection_rate)));
   }else groups.append(el("p","No subgroup labels supplied."));
 }
}
select.addEventListener("change",draw);byId("filter").addEventListener("input",draw);
byId("export").addEventListener("click",()=>{const r=reports[Number(select.value)];if(!r)return;const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));const a=el("a");a.href=url;a.download="driftguard-evidence.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});draw();
</script></html>"""


def render(reports, output):
    payload = json.dumps(reports, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(TEMPLATE.replace("__DATA__",payload),encoding="utf-8")
