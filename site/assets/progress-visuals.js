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
      arms:[...tr.cells].slice(1).map((td,i)=>({
        harness:hs[i],status:td.dataset.status,source:td.querySelector("a"),
        pnl:td.dataset.status==="complete"?parse(td.querySelector("a").textContent):null,
        pnlLabel:td.dataset.status==="complete"?td.querySelector("a").textContent.trim():null,
        follows:td.dataset.status==="complete"?td.querySelector("small").textContent.trim():null
      }))
    }));
    const n=+table.dataset.count||200;
    const scale=limits(rows.flatMap(r=>r.arms).filter(a=>a.status==="complete").map(a=>a.pnl),baseline);
    baselines.set(mode(table),{baseline,n});
    const fig=el("figure","chart pv-core");
    fig.setAttribute("aria-label",table.caption.textContent);
    const top=el("figcaption","pv-head");
    top.append(el("strong","","Realized P&L"),el("span","pv-ref-label","All-follow "+cash(baseline)));
    fig.append(top);
    const groups=el("div","pv-core-groups");
    for (const row of rows) {
      const group=el("div","pv-core-group");
      group.append(el("h3","",row.model),axis(scale,cash));
      for (const a of row.arms) {
        const line=el("div","pv-core-arm");
        if (a.status==="complete" && Number.isFinite(a.pnl)) {
          const text=`${row.model} · ${a.harness}: ${a.pnlLabel} realized P&L, ${a.follows} followed; all-follow ${cash(baseline)}. Open report for full precision and evidence.`;
          line.append(report(a.source,a.harness,text),bar(a.pnl,scale,text));
          const value=report(a.source,a.pnlLabel,text);value.className=a.pnl<0?"pv-value down":"pv-value up";
          value.append(el("small","pv-muted",a.follows));line.append(value);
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

  // Keep the original Q1 follow-rate/flip figure; add only the two distinct
  // scales and report links. Evidence rates require actual measured counts.
  for (const table of document.querySelectorAll("#q1 table[data-original-plot=q1]")) {
    const base=baselines.get(mode(table));
    if (!base) continue;
    const n=base.n;
    const rows=[...table.tBodies[0].rows].map(tr=>{
      const source=tr.querySelector("th a");
      const metrics=tr.dataset.status==="complete"?[...tr.cells].slice(1):null;
      return {label:tr.cells[0].textContent.trim(),source,status:tr.dataset.status,
        pnl:metrics?parse(metrics[2].textContent):null,
        pnlLabel:metrics?metrics[2].textContent.trim():null,
        evidence:tr.dataset.evidenceUseCount!==undefined?Number(tr.dataset.evidenceUseCount):null};
    });
    const scale=limits(rows.filter(r=>r.status==="complete").map(r=>r.pnl),base.baseline);
    const full=rows[0].evidence;
    const evidenceScale={min:0,max:100,baseline:Number.isFinite(full)?100*full/n:null};
    const fig=el("figure","chart pv-q1");
    fig.setAttribute("aria-label","Evidence use and realized P&L by evidence mask");
    const heading=el("figcaption","pv-q1-head");
    heading.append(el("span","","Evidence treatment"),el("span","","Market/history read"),el("span","pv-ref-label","P&L · all-follow "+cash(base.baseline)));
    fig.append(heading);
    const axes=el("div","pv-q1-axis");
    axes.append(el("span"),axis(evidenceScale,pct),axis(scale,cash));fig.append(axes);
    for (const r of rows) {
      const line=el("div","pv-q1-row");
      line.append(report(r.source,r.label,r.status==="complete"?`${r.label}: ${r.pnlLabel} realized P&L. Open report.`:"Pending"));
      if (r.status!=="complete") {
        line.append(el("span","pv-pending","Pending"));
      } else {
        const ev=el("div","pv-q1-metric"),pnl=el("div","pv-q1-metric");
        if (Number.isInteger(r.evidence)&&r.evidence>=0&&r.evidence<=n) {
          const rate=100*r.evidence/n,desc=`${r.evidence} of ${n} live signals with a successful structured market or history read (${pct(rate)})`;
          ev.append(bar(rate,evidenceScale,desc),el("b","",`${pct(rate)} · ${r.evidence}/${n}`));
          ev.title=desc;
        } else ev.append(el("span","pv-muted","Not measured"));
        pnl.append(bar(r.pnl,scale,`${r.pnlLabel}; all-follow ${cash(base.baseline)}`),el("b",r.pnl<0?"down":"up",r.pnlLabel));
        line.append(ev,pnl);
      }
      fig.append(line);
    }
    const note=el("p","pv-caption","Read rate: unique live signals with a successful structured market or history response; fit excluded. Dashed ticks: full-evidence read rate where known, and the same-roster all-follow P&L.");
    fig.append(note);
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
