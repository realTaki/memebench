/* Current verified aggregate charts. The semantic tables are the single
 * display-data source; incomplete rows intentionally have no numeric marks. */
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const el = (name, cls, text) => {
    const node = document.createElement(name);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  };
  const sv = (name, attrs) => {
    const node = document.createElementNS(NS, name);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
    return node;
  };
  const number = value => {
    if (value == null || /^\s*(N\/A|Pending|—)\s*$/i.test(value)) return null;
    const text = value.replace(/−/g, "-").replace(/[$%,\s]/g, "");
    return text && Number.isFinite(Number(text)) ? Number(text) : null;
  };
  const delta = (value, currency = false) => (value < 0 ? "−" : "+") + (currency ? "$" : "") + Math.abs(value).toFixed(2);
  const color = v => v > 0 ? "visual-gain" : v < 0 ? "visual-loss" : "visual-zero";
  const chart = (w, h, title) => {
    const node = sv("svg", {viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": title});
    node.append(sv("title", {}));
    node.firstChild.textContent = title;
    return node;
  };
  function completedDots(count, total = 200) {
    const cols = total >= 200 ? (total === 500 ? 25 : 20) : total;
    const rows = Math.ceil(total / cols);
    const node = chart(cols * 8, rows * 8, `${count} of ${total} follow; aggregate counts, not case order`);
    for (let i = 0; i < total; i++) {
      node.append(sv("circle", {cx: (i % cols)*8+4, cy: Math.floor(i / cols)*8+4, r: 2.9, class: i < count ? "visual-follow-dot" : "visual-skip-dot"}));
    }
    return node;
  }
  function domain(rows, key) {
    const values = rows.filter(r => r.status === "complete" && r[key] !== null).map(r => r[key]);
    const min = Math.min(0, ...values), max = Math.max(0, ...values);
    return max !== min ? [min, max] : [-1, 1];
  }
  function bar(value, [min,max], label) {
    const node = chart(140, 16, label);
    const left=4, right=136, x=n=>left+(n-min)/(max-min)*(right-left), zero=x(0);
    node.append(sv("rect",{x:left,y:4,width:right-left,height:8,rx:3,class:"visual-track"}));
    node.append(sv("line",{x1:zero,x2:zero,y1:1,y2:15,class:"visual-zero-line"}));
    if (value !== 0) node.append(sv("rect",{x:Math.min(zero,x(value)),y:3,width:Math.abs(x(value)-zero),height:10,rx:2,class:color(value)}));
    else node.append(sv("circle",{cx:zero,cy:8,r:3,class:"visual-zero"}));
    return node;
  }
  function readRow(tr, total) {
    const th=tr.querySelector("th"), link=th.querySelector("a"), cells=[...tr.querySelectorAll("td")];
    const status=tr.dataset.status;
    const row={arm:tr.dataset.arm,label:th.textContent.trim(),link:link?.getAttribute("href"),status};
    if(status==="complete") {
      row.follows=Number.parseInt(cells[0].textContent,10);
      row.followText=cells[0].textContent.trim();
      row.capital=cells[1].textContent.trim();
      row.pnlText=cells[2].textContent.trim();row.pnl=number(row.pnlText);
      row.roiText=cells[3].textContent.trim();row.roi=number(row.roiText);
      if (!Number.isInteger(row.follows) || row.follows<0 || row.follows>total || row.pnl===null) throw new Error("Invalid verified aggregate row");
    }
    return row;
  }
  function detailTable(table) {
    const details=el("details","visual-data");
    details.append(el("summary",null,"Exact values and report links"));
    table.before(details); details.append(table);
  }
  function metric(name,text,value,range) {
    const box=el("div","visual-metric");
    const top=el("div","visual-metric-top");
    top.append(el("span",null,name),el("b",value===null?"visual-unavailable":color(value),text));
    box.append(top);
    if(value!==null) box.append(bar(value,range,`${name}: ${text}`));
    else box.append(el("div","visual-undefined","Not defined"));
    return box;
  }
  function compare(table) {
    const total=Number(table.dataset.count || 200);
    const rows=[...table.tBodies[0].rows].map(tr=>readRow(tr,total)), complete=rows.filter(r=>r.status==="complete");
    const f=el("figure","visual-panel aggregate-comparison");
    const cap=el("figcaption","visual-caption");
    cap.append(el("strong",null,`${complete.length}/${rows.length} ${rows.some(r=>r.status==="superseded")?"old results displayed":"verified"}`),
      el("span",null,"Each blue dot = one follow; pale dot = one skip. Dots show aggregate counts, not case order."));
    f.append(cap);
    const pnlRange=domain(rows,"pnl"),roiRange=domain(rows,"roi"), ref=rows.find(r=>r.arm==="full"||r.arm==="simple"||r.arm==="luna");
    const grid=el("div","visual-arm-grid");
    for(const row of rows) {
      const card=el("article","visual-arm"+(row.status==="complete"?"":" visual-pending"));
      const head=el("div","visual-arm-head");
      const name=el(row.link?"a":"span","visual-arm-name",row.label);
      if(row.link) name.href=row.link;
      head.append(name,el("span","visual-status",row.status==="complete"?"Verified":row.status==="superseded"?"Superseded":"Pending"));
      card.append(head);
      if(row.status!=="complete") {
        card.append(el("p","visual-pending-note",row.status==="superseded"?"Replaced by matching current 500-case result":"Awaiting a verified result"));
      } else {
        const fol=el("div","visual-follow");
        const flow=el("div","visual-follow-value");
        flow.append(el("strong",null,`${row.follows}/${total}`),el("span",null,`${(100*row.follows/total).toFixed(1)}% follow`));
        fol.append(flow,completedDots(row.follows,total));
        const metrics=el("div","visual-metrics");
        metrics.append(metric("Realized P&L", row.pnlText,row.pnl,pnlRange),metric("ROI",row.roiText,row.roi,roiRange),el("div","visual-capital",`Capital ${row.capital}`));
        card.append(fol,metrics);
        if(ref?.status==="complete"&&row!==ref) {
          const diff=el("p","visual-delta",`Vs ${ref.label}: ${delta(row.pnl-ref.pnl,true)} P&L · ${row.follows-ref.follows>0?"+":""}${row.follows-ref.follows} follows`);
          card.append(diff);
        }
      }
      grid.append(card);
    }
    f.append(grid);
    if(complete.length) f.append(el("figcaption","visual-axis-note","P&L and ROI bars share a common zero-based scale within this comparison; green is positive, red negative. N/A is not zero."));
    table.before(f);detailTable(table);
  }
  function core(table) {
    const entries=[...table.querySelectorAll("tbody td[data-status]")],done=entries.filter(td=>td.dataset.status==="complete");
    const values=done.map(td=>number(td.querySelector("a")?.textContent));
    if(values.some(v=>v===null)) throw new Error("Invalid benchmark cell");
    const range=[Math.min(0,...values),Math.max(0,...values)];
    if(range[0]===range[1]) range.splice(0,2,-1,1);
    const count=el("div","visual-core-complete");
    const meter=chart(entries.length*18,16,`${done.length} of ${entries.length} ${entries.some(td=>td.dataset.status==="superseded")?"old groups displayed":"current groups verified"}`);
    entries.forEach((td,i)=>meter.append(sv("rect",{x:i*18+1,y:1,width:15,height:14,rx:3,class:td.dataset.status==="complete"?"visual-follow-dot":"visual-pending-tile"})));
    count.append(el("strong",null,`${done.length}/${entries.length}`),meter,el("span",null,entries.some(td=>td.dataset.status==="superseded")?"Old groups displayed · superseded report linked":"Current native groups verified"));
    table.before(count);
    table.classList.add("visual-core-matrix");
    entries.forEach(td=>{
      if(td.dataset.status==="complete") {
        const value=number(td.querySelector("a").textContent);
        const node=bar(value,range,`Realized P&L: ${td.querySelector("a").textContent.trim()}`);
        node.classList.add("visual-core-bar"); td.append(node);
      } else td.classList.add("visual-pending-cell");
    });
  }
  function repeat(table) {
    const rows=[...table.tBodies[0].rows];
    const f=el("figure","visual-panel visual-repeats");
    const parsed=rows.map(tr=>({label:tr.querySelector("th").textContent.trim(),...(()=>{const [done,total]=tr.querySelector("td").textContent.trim().split("/").map(Number);return{done,total}})()}));
    const total=parsed.reduce((a,b)=>a+b.total,0), done=parsed.reduce((a,b)=>a+b.done,0);
    const caption=el("figcaption","visual-caption");
    caption.append(el("strong",null,`${done}/${total} independent repetitions verified`),el("span",null,"No result is plotted until a repetition has completed and been verified."));
    f.append(caption);
    for(const row of parsed) {
      const line=el("div","visual-repeat-line");
      line.append(el("strong",null,row.label));
      const boxes=el("div","visual-repeat-boxes");
      for(let i=0;i<row.total;i++) {
        const slot=el("span",i<row.done?"visual-repeat-done":"visual-repeat-pending",i<row.done?"✓":"—");
        slot.setAttribute("aria-label",`Repetition ${i+1}: ${i<row.done?"verified":"pending"}`);
        boxes.append(slot);
      }
      line.append(boxes,el("b",null,`${row.done}/${row.total}`));f.append(line);
    }
    table.before(f); detailTable(table);
  }
  function contrast(node) {
    const entries=JSON.parse(node.dataset.contrasts);
    const f=el("figure","visual-panel visual-contrasts");
    f.append(el("figcaption","visual-caption","Paired P&L differences · 95% case-mix intervals (USD)"));
    const min=Math.min(0,...entries.map(x=>x.lo)),max=Math.max(0,...entries.map(x=>x.hi));
    const x=v=>5+(v-min)/(max-min||1)*150;
    for(const e of entries) {
      const line=el("div","visual-contrast-row");
      const label=el("div","visual-contrast-label");
      label.append(el("b",null,e.label),el("span",null,`${e.from} follow→skip · ${e.to} skip→follow`));
      const v=el("div","visual-contrast-value");
      v.append(el("strong",color(e.delta),delta(e.delta,true)),el("small",null,`95%: ${delta(e.lo,true)} to ${delta(e.hi,true)}`));
      const plot=chart(160,20,`${e.label}: difference ${delta(e.delta,true)}, interval ${delta(e.lo,true)} to ${delta(e.hi,true)}`);
      plot.append(sv("line",{x1:x(0),x2:x(0),y1:1,y2:19,class:"visual-zero-line"}));
      plot.append(sv("line",{x1:x(e.lo),x2:x(e.hi),y1:10,y2:10,class:"visual-ci-line"}));
      plot.append(sv("circle",{cx:x(e.delta),cy:10,r:3.25,class:color(e.delta)}));
      line.append(label,plot,v);f.append(line);
    }
    node.append(f);node.hidden=false;
  }
  try {
    for(const table of document.querySelectorAll("#core .core-matrix")) core(table);
    for(const table of document.querySelectorAll("#q1 table,#q2 table,#q3 table")) compare(table);
    for(const table of document.querySelectorAll("#q4 table")) repeat(table);
    for(const node of document.querySelectorAll("[data-contrasts]")) contrast(node);
  } catch (error) {
    console.error("Progress visualization data error",error);
    // Original tables remain the accessible fallback if data cannot be parsed.
    document.querySelectorAll(".visual-data").forEach(details=>details.open=true);
  }
})();
