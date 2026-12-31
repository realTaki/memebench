// Progress-only charts. Closed result tables remain the single data source.
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, cls, text) => {
    const x = document.createElement(tag);
    if (cls) x.className = cls;
    if (text != null) x.textContent = text;
    return x;
  };
  const svg = (tag, attrs) => {
    const x = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) x.setAttribute(k, v);
    return x;
  };
  const parse = s => Number(s.replace(/[$,%+\s]/g, "").replace(/−/g, "-"));
  const cash = n => (n < 0 ? "−" : n > 0 ? "+" : "") + "$" + Math.abs(n).toFixed(2);
  const pct = n => Number(n.toFixed(1)) + "%";
  const mode = table => {
    const p = table.closest("div[data-progress-task]");
    return p.dataset.progressTask;
  };
  const limits = (values, baseline) => {
    const lo = Math.min(0, ...values, baseline);
    const hi = Math.max(0, ...values, baseline);
    const step = Math.pow(10, Math.floor(Math.log10(Math.max(hi-lo, 1)))) / 2;
    let min = Math.floor(lo / step) * step, max = Math.ceil(hi / step) * step;
    if (min === max) max = min + 1;
    return {min, max, baseline};
  };
  const axis = (scale, formatter) => {
    const x = el("div", "pv-axis");
    const values = [scale.min, scale.max];
    for (const v of values) x.append(el("span", "", formatter(v)));
    return x;
  };
  const bar = (value, scale, desc) => {
    const g = svg("svg", {viewBox:"0 0 200 20",preserveAspectRatio:"none",role:"img","aria-label":desc,class:"pv-bar"});
    const x = n => 3 + (n-scale.min)/(scale.max-scale.min)*194;
    const y0 = x(0);
    g.append(svg("path", {d:"M3 10H197",class:"pv-track"}));
    g.append(svg("path", {d:`M${y0} 1V19`,class:"pv-zero"}));
    if (Number.isFinite(scale.baseline)) {
      const b = x(scale.baseline);
      g.append(svg("path", {d:`M${b} 0V20`,class:"pv-ref"}));
    }
    if (value === 0) {
      g.append(svg("circle", {cx:y0,cy:10,r:3.5,class:"pv-positive"}));
    } else {
      g.append(svg("path", {d:`M${y0} 10H${x(value)}`,class:value<0?"pv-negative":"pv-positive"}));
    }
    return g;
  };
  const report = (source, label, title) => {
    if (!source) return el("span", "pv-muted", label);
    const a = el("a", "", label);
    a.href = source.href;
    a.title = title;
    return a;
  };
  const baselines = new Map();
  for (const table of document.querySelectorAll("#core table.core-matrix")) {
    const parent = table.parentElement, note=parent.querySelector("p.note");
    const match=note?.textContent.match(/([+−-]?\$[\d,.]+)\s+P&L/);
    if (!match) continue;
    const baseline=parse(match[1]);
    if (!Number.isFinite(baseline)) continue;
    const hs=[...table.tHead.rows[0].cells].slice(1).map(x=>x.textContent.trim());
    const rows=[...table.tBodies[0].rows].map(tr=>({
      model:tr.cells[0].textContent.trim(),
      arms:[...tr.cells].slice(1).map((td,i)=>{
        const repeat=td.querySelector(".core-repeat-aggregate"),source=td.querySelector(":scope > a");
        const complete=td.dataset.status==="complete";
        return {harness:hs[i],status:td.dataset.status,source,repeat,
          pnl:complete?(repeat?+repeat.dataset.meanPnl:parse(source.textContent)):null,
          pnlLabel:complete?(repeat?repeat.dataset.meanPnlLabel:source.textContent.trim()):null,
          follows:complete?(repeat?repeat.dataset.meanFollowsLabel+"/"+repeat.dataset.cases+" mean":td.querySelector(":scope > small").textContent.trim()):null};
      })
    }));
    const n=+table.dataset.count||200;
    const scale=limits(rows.flatMap(r=>r.arms).filter(a=>a.status==="complete").map(a=>a.pnl),baseline);
    baselines.set(mode(table),{baseline,n});
    const fig=el("figure","chart pv-core");
    fig.setAttribute("aria-label",table.caption.textContent);
    const top=el("figcaption","pv-head");
    top.append(el("strong","","Realized P&L · equal-run mean where repeated"),el("span","pv-ref-label","All-follow "+cash(baseline)));
    fig.append(top);
    const groups=el("div","pv-core-groups");
    for (const row of rows) {
      const group=el("div","pv-core-group");
      group.append(el("h3","",row.model),axis(scale,cash));
      for (const a of row.arms) {
        const line=el("div","pv-core-arm");
        if (a.status==="complete" && Number.isFinite(a.pnl)) {
          const text=`${row.model} · ${a.harness}: ${a.pnlLabel} ${a.repeat?"mean ":""}realized P&L, ${a.follows} followed; all-follow ${cash(baseline)}.`;
          line.append(report(a.source,a.harness,a.repeat?text+" Open original Core report; other runs below.":text+" Open report."),bar(a.pnl,scale,text));
          const value=a.repeat?el("span","",a.pnlLabel):report(a.source,a.pnlLabel,text);
          value.className=a.pnl<0?"pv-value down":"pv-value up";
          value.append(el("small","pv-muted",a.follows));line.append(value);
          if(a.repeat){
            const runs=a.repeat.querySelector(".core-repeat-runs").cloneNode(true);
            runs.classList.add("pv-core-runs");line.append(runs);
          }
        } else {
          line.append(report(a.source,a.harness,"Pending"));
          line.append(el("span","pv-pending","Pending"));
        }
        group.append(line);
      }
      groups.append(group);
    }
    fig.append(groups);
    table.before(fig); table.hidden=true; table.dataset.visualSource="";
  }

  // One Q1 card combines the exact follow rate, paired decisions and economics
  // from the same five source rows. Read coverage is a conditional annotation.
  for (const table of document.querySelectorAll("#q1 table[data-original-plot=q1], #q1 table[data-q1-pending]")) {
    const base=baselines.get(mode(table));
    if (!base) continue;
    const n=base.n;
    const rows=[...table.tBodies[0].rows].map(tr=>{
      const metrics=tr.dataset.status==="complete"?[...tr.cells].slice(1):null;
      const intField=key=>tr.dataset[key]!==undefined?Number(tr.dataset[key]):null;
      return {arm:tr.dataset.arm,label:tr.dataset.arm==="full"?"Full evidence":tr.cells[0].textContent.trim(),
        source:tr.querySelector("th a"),status:tr.dataset.status,count:metrics?parseInt(metrics[0].textContent,10):null,
        pnl:metrics?parse(metrics[2].textContent):null,pnlLabel:metrics?metrics[2].textContent.trim():null,
        reused:tr.dataset.reusedControl==="historical",readLimited:tr.dataset.readLimited==="true",evidence:intField("evidenceUseCount"),lost:intField("followToSkip"),gained:intField("skipToFollow")};
    });
    const complete=rows.filter(r=>r.status==="complete"),full=rows.find(r=>r.arm==="full");
    const measured=r=>Number.isInteger(r.evidence)&&r.evidence>=0&&r.evidence<=n;
    const uniformlyRead=complete.length===rows.length&&complete.every(r=>measured(r)&&r.evidence===n);
    const knownPair=r=>full.status==="complete"&&r.status==="complete"&&r.arm!=="full"&&
      Number.isInteger(r.lost)&&Number.isInteger(r.gained)&&r.lost>=0&&r.gained>=0&&
      r.lost<=full.count&&r.gained<=n-full.count&&r.count===full.count-r.lost+r.gained;
    const shiftMax=Math.max(1,...rows.filter(knownPair).map(r=>r.lost+r.gained));
    const followScale={min:0,max:100,baseline:full.status==="complete"?100*full.count/n:null};
    const pnlScale=limits(complete.map(r=>r.pnl),base.baseline);
    const fig=el("figure","chart pv-q1-unified");
    fig.dataset.q1Unified="";
    fig.setAttribute("aria-label","Evidence ablation: follow rate, changed decisions and realized P&L");
    const heading=el("figcaption","q1-unified-title");
    heading.append(el("strong","",complete.length===rows.length?"Five evidence conditions":complete.length+"/5 verified"),
      el("span","pv-ref-label","All-follow "+cash(base.baseline)));
    fig.append(heading);
    const grid=el("div","q1-unified-grid");grid.setAttribute("role","table");
    const head=el("div","q1-unified-head");head.setAttribute("role","row");
    for(const label of ["Evidence","Follow rate","Decisions changed","P&L"]){
      const cell=el("span","",label);cell.setAttribute("role","columnheader");head.append(cell);
    }
    grid.append(head);
    for(const r of rows){
      const line=el("div", "q1-unified-row");line.dataset.arm=r.arm;line.dataset.status=r.status;line.setAttribute("role","row");
      if(r.arm==="full")line.classList.add("q1-unified-baseline");
      const label=el("div","q1-unified-label");label.setAttribute("role","rowheader");
      label.append(report(r.source,r.label,r.status==="complete"?r.label+": open verified report":"Pending"));
      if(r.arm==="full")label.append(el("small","",r.reused?"Reused baseline":"Baseline"));
      if(r.status==="complete"&&!uniformlyRead){
        const read=el("small","q1-read",measured(r)?"Read "+pct(100*r.evidence/n)+(r.readLimited?"*":""):"Read not measured");
        if(measured(r))read.title=r.evidence+" of "+n+" live signals with a successful structured market or history response";
        if(r.readLimited)read.title+="; partial lifecycle/entry fields count, not withheld finance fields";
        label.append(read);
      }
      line.append(label);
      if(r.status!=="complete"){
        for(let i=0;i<3;i++){const cell=el("div","q1-unified-pending","Pending");cell.setAttribute("role","cell");line.append(cell);}
      }else{
        const follow=el("div","q1-unified-metric q1-follow"),changed=el("div","q1-unified-metric q1-changed"),
          pnl=el("div","q1-unified-metric q1-pnl");
        for(const cell of [follow,changed,pnl])cell.setAttribute("role","cell");
        const rate=100*r.count/n;
        follow.append(el("b","",pct(rate)),bar(rate,followScale,r.count+" of "+n+" followed"),el("small","",r.count+"/"+n));
        if(r.arm!=="full"&&full.status==="complete"){
          const pp=100*(r.count-full.count)/n;
          follow.append(el("small","q1-delta",(pp>0?"+":"")+Number(pp.toFixed(1))+" pp"));
        }
        if(r.arm==="full"){
          changed.append(el("small","q1-reference","Reference"));
        }else if(knownPair(r)){
          const desc=r.lost+" follow to skip; "+r.gained+" skip to follow";
          changed.append(el("b","",String(r.lost+r.gained)));
          const g=svg("svg",{viewBox:"0 0 200 14",preserveAspectRatio:"none",role:"img","aria-label":desc,class:"q1-flip-bar"});
          const lost=196*r.lost/shiftMax,gained=196*r.gained/shiftMax;
          g.append(svg("rect",{x:2,y:3,width:lost,height:8,class:"q1-flip-lost"}),
            svg("rect",{x:2+lost,y:3,width:gained,height:8,class:"q1-flip-gained"}));
          changed.append(g);
          const split=el("small","q1-direction");split.title=desc;
          split.append(el("span","q1-lost","−"+r.lost),el("span","q1-gained","+"+r.gained));changed.append(split);
        }else changed.append(el("small","q1-reference","Not measured"));
        pnl.append(el("b",r.pnl<0?"down":"up",r.pnlLabel),
          bar(r.pnl,pnlScale,r.pnlLabel+" realized P&L; all-follow "+cash(base.baseline)));
        line.append(follow,changed,pnl);
      }
      grid.append(line);
    }
    fig.append(grid);
    if(complete.length){
      const legend=el("p","q1-unified-legend pv-caption");
      legend.append(el("span","q1-lost","− Follow → skip"),el("span","q1-gained","+ Skip → follow"),
        el("span","pv-ref-label","Full-follow / all-follow markers"));
      fig.append(legend);
      const note=uniformlyRead?"Market/history read: all five 100% ("+n+"/"+n+"); fit excluded.":
         "Market/history read: successful structured response per live signal; fit excluded.";
      fig.append(el("p","pv-caption",note+(complete.some(r=>r.readLimited)?" *Finance includes limited summary, not withheld fields.":"")));
    }else fig.append(el("p","pv-caption","All five conditions are queued; no completed evidence or decision metrics yet."));
    table.before(fig);table.hidden=true;table.dataset.visualSource="";
  }
  // Q3 full-core panels reuse all 24 source-qualified reports. Show
  // actual single-run outcomes, not invented matched joint categories.
  const q3Tables = [...document.querySelectorAll("#q3 table[data-q3-core]")];
  const q3Scales = new Map();
  for (const task of ["ZeroShot", "Modeling"]) {
    const values = q3Tables.filter(t=>mode(t)===task).flatMap(t=>
      [...t.tBodies[0].rows].map(r=>parse(r.cells[3].textContent)));
    const base = baselines.get(task);
    if (base && values.length) q3Scales.set(task,limits(values,base.baseline));
  }
  for (const table of q3Tables) {
    const task=mode(table),base=baselines.get(task),scale=q3Scales.get(task);
    if (!base||!scale) continue;
    const n=+table.dataset.count,fig=el("figure","chart pv-q1 pv-q3-core");
    const head=el("figcaption","pv-q1-head");
    head.append(el("span","","Model"),el("span","","Follow rate"),
      el("span","pv-ref-label","P&L · all-follow "+cash(base.baseline)));
    fig.append(head);
    const rateScale={min:0,max:100,baseline:null},axes=el("div","pv-q1-axis");
    axes.append(el("span"),axis(rateScale,pct),axis(scale,cash));fig.append(axes);
    for (const row of table.tBodies[0].rows) {
      const count=parseInt(row.cells[1].textContent,10),pnl=parse(row.cells[3].textContent);
      const pnlLabel=row.cells[3].textContent.trim(),roi=row.cells[4].textContent.trim(),
        capital=row.cells[2].textContent.trim(),source=row.cells[0].querySelector("a"),
        label=row.cells[0].textContent.trim();
      const line=el("div","pv-q1-row"),follow=el("div","pv-q1-metric"),money=el("div","pv-q1-metric");
      line.append(report(source,label,label+": "+count+"/"+n+" follows, "+pnlLabel+", ROI "+roi+". Open verified report."));
      follow.append(bar(100*count/n,rateScale,count+" of "+n+" followed"),el("b","",pct(100*count/n)+" · "+count+"/"+n));
      money.append(bar(pnl,scale,pnlLabel+"; all-follow "+cash(base.baseline)),
        el("b",pnl<0?"down":"up",pnlLabel),el("small","","ROI "+roi+" · "+capital+" invested"));
      line.append(follow,money);fig.append(line);
    }
    fig.append(el("p","pv-caption","Single verified core outcomes; common axis within task. Earlier source, recovery and peer-load conditions differ."));
    table.before(fig);table.hidden=true;table.dataset.visualSource="";
  }

  // Use the original Q3 case-grid renderer for each Q4 repeat group. No
  // duplicate table if no repetition is verified yet.
  for (const table of document.querySelectorAll("#q4 table[data-original-plot=q4]")) {
    if (!table.querySelector("[data-status=complete]")) {
      table.hidden=true;table.dataset.visualSource="";
      const fig=table.previousElementSibling;
      if (fig?.matches(".case-plots")) fig.classList.add("pv-q4-empty");
    }
  }
})();
