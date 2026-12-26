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
  function completedDots(count,total=200) {
    const columns=total===500?25:20, rows=Math.ceil(total/columns), pitch=12;
    const node=chart(columns*pitch,rows*pitch,`${count} of ${total} follow; count display, not case order`);
    node.classList.add("aggregate-waffle-svg");
    for(let i=0;i<total;i++) node.append(sv("circle", {
      cx:(i%columns)*pitch+pitch/2,cy:Math.floor(i/columns)*pitch+pitch/2,
      r:i<count?4.25:3.3,class:i<count?"visual-follow-dot":"visual-skip-dot"}));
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
    const row={arm:tr.dataset.arm,label:th.textContent.trim(),link:link?.getAttribute("href"),status,flips:tr.dataset.followToSkip!=null&&tr.dataset.skipToFollow!=null?[Number(tr.dataset.followToSkip),Number(tr.dataset.skipToFollow)]:null};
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
  const statusText=row=>row.status==="superseded"?"Archived":"Pending";
  const shortLabel=r=>r.label.replace("GPT-6.3 ","").replace("GPT-6.2 ","").replace("GPT-6 ","");
  function linkedLabel(row,cls="") {
    const label=el(row.link?"a":"span",cls,row.label);
    if(row.link) label.href=row.link;
    return label;
  }
  function tickBar(value,min,max,title,{reference=null,neutral=false}={}) {
    const node=chart(160,18,title),x=v=>2+156*(v-min)/(max-min||1),zero=x(0);
    node.setAttribute("preserveAspectRatio","none");
    node.append(sv("path",{d:"M2 9H158",class:"visual-grid-track"}));
    for(let i=0;i<=4;i++)node.append(sv("line",{x1:2+39*i,x2:2+39*i,y1:0,y2:18,class:"visual-grid-tick"}));
    if (min<0&&max>0) node.append(sv("line",{x1:zero,x2:zero,y1:0,y2:18,class:"visual-zero-line"}));
    if (value!==null) {
      const end=x(value);
      if(value===0) node.append(sv("circle",{cx:zero,cy:9,r:2.35,class:"visual-zero"}));
      else node.append(sv("rect",{x:Math.min(zero,end),width:Math.abs(end-zero),y:4,height:10,class:neutral?"visual-rate-fill":color(value)}));
    }
    if(reference!==null)node.append(sv("line",{x1:x(reference),x2:x(reference),y1:0,y2:18,class:"visual-reference-tick"}));
    return node;
  }
  function displayDomain(rows,key) {
    const [lo,hi]=domain(rows,key);
    const extent=Math.max(Math.abs(lo),Math.abs(hi));
    if(!extent)return[-1,1];
    const rough=extent/3, power=10**Math.floor(Math.log10(rough));
    const step=[1,2,2.5,5,10].find(x=>x*power>=rough)*power;
    return [lo<0?Math.floor(lo/step)*step:0,hi>0?Math.ceil(hi/step)*step:0].map((n,i)=>n===0&&lo===hi?(i===0?-1:1):n);
  }
  function chartCaption(f,text) { f.append(el("figcaption","research-caption",text)); }
  function dataViews(table) {
    const total=Number(table.dataset.count||200);
    const rows=[...table.tBodies[0].rows].map(tr=>readRow(tr,total));
    return {total,rows,complete:rows.filter(r=>r.status==="complete")};
  }
  function chartSource(table,figure) {
    table.before(figure);detailTable(table);
  }
  function q1(table) {
    const {total,rows,complete}=dataViews(table);
    const ref=rows.find(r=>r.arm==="full"&&r.status==="complete");
    const f=el("figure","research-figure research-evidence");
    const tabs=el("div","research-tabs evidence-tabs");
    const views=new Map(), controls=[];
    for(const [key,label] of [["flips","Decision changes"],["pnl","Realized P&L"]]){
      const b=el("button","research-tab",label);b.type="button";b.dataset.metric=key;b.setAttribute("aria-pressed",String(key==="flips"));
      controls.push(b);b.addEventListener("click",()=>{for(const [k,v] of views)v.hidden=k!==key;controls.forEach(x=>x.setAttribute("aria-pressed",String(x===b)));});tabs.append(b);
    }
    f.append(tabs);
    const pnlRange=displayDomain(rows,"pnl");
    function pair(row) {
      if(!ref||row===ref||row.status!=="complete")return null;
      if(row.flips&&row.flips.every(Number.isInteger)&&row.flips.every(v=>v>=0)&&row.flips[0]<=ref.follows&&row.flips[1]<=total-ref.follows&&row.follows===ref.follows-row.flips[0]+row.flips[1])return row.flips;
      if(ref.follows===0)return[0,row.follows];
      if(ref.follows===total)return[total-row.follows,0];
      if(row.follows===0)return[ref.follows,0];
      if(row.follows===total)return[0,total-ref.follows];
      return null;
    }
    const maxFlip=Math.max(1,...rows.map(r=>pair(r)?.reduce((a,b)=>a+b,0)||0));
    for(const metric of ["flips","pnl"]){
      const grid=el("div","evidence-grid");
      const header=el("div","evidence-row evidence-head");
      header.append(el("b",null,"Evidence"),el("b",null,"Follow rate"),el("b",null,metric==="flips"?"Decisions changed":"Realized P&L"));grid.append(header);
      for(const r of rows){
        const line=el("div","evidence-row"+(r.status==="complete"?"":" waiting-row"));line.append(linkedLabel(r,"evidence-label"));
        if(r.status!=="complete"){line.append(el("span","evidence-missing",statusText(r)),el("span","evidence-missing","—"));}
        else{
          const rate=r.follows/total*100,rateBox=el("div","evidence-measure"),rt=el("div","evidence-value");
          rt.append(el("b",null,`${Number(rate.toFixed(1))}%`));
          if(ref&&r!==ref)rt.append(el("span",null,`${rate-ref.follows/total*100>=0?"+":""}${Number((rate-ref.follows/total*100).toFixed(1))} pp`));
          rateBox.append(rt,tickBar(rate,0,100,`${r.label} followed ${r.follows} of ${total}`,{neutral:true,reference:ref?ref.follows/total*100:null}));
          line.append(rateBox);
          if(metric==="pnl"){
            const money=el("div","evidence-measure"),mv=el("div","evidence-value");mv.append(el("b",color(r.pnl),r.pnlText));
            if(ref&&r!==ref&&r.pnl!==ref.pnl)mv.append(el("span",null,`${delta(r.pnl-ref.pnl,true)} Δ`));
            money.append(mv,tickBar(r.pnl,pnlRange[0],pnlRange[1],`${r.label}: ${r.pnlText}`));line.append(money);
          }else{
            const flips=pair(r);
            if(!flips)line.append(el("span","evidence-missing",r===ref?"Control":"Awaiting paired result"));
            else{
              const cell=el("div","evidence-flips"),v=el("div","evidence-value");
              v.append(el("b",null,String(flips[0]+flips[1])),el("span",null,"="),el("span","visual-loss",String(flips[0])),el("span",null,"+"),el("span","visual-added",String(flips[1])));cell.append(v);
              const c=chart(160,18,`${flips[0]} follow to skip, ${flips[1]} skip to follow`);c.setAttribute("preserveAspectRatio","none");
              const w0=156*flips[0]/maxFlip,w1=156*flips[1]/maxFlip;
              if(w0)c.append(sv("rect",{x:2,width:w0,y:4,height:10,class:"visual-loss"}));if(w1)c.append(sv("rect",{x:2+w0,width:w1,y:4,height:10,class:"visual-rate-added"}));
              cell.append(c);line.append(cell);
            }
          }
        }
        grid.append(line);
      }
      const cap=el("figcaption","research-caption");
      if(ref)cap.append(el("span",null,`Tick: full-evidence rate (${Number((100*ref.follows/total).toFixed(1))}%).`));
      else cap.append(el("span",null,complete.length?"Full-evidence contrast awaits its control.":"Awaiting verified runs."));
      if(metric==="flips"&&ref){const key=el("span","evidence-legend");key.append(el("span","visual-loss","Follow → skip"),el("span","visual-added","Skip → follow"));cap.append(key);}
      grid.append(cap);
      grid.hidden=metric!=="flips";views.set(metric,grid);f.append(grid);
    }
    chartSource(table,f);
  }
  function economicView(rows,key) {
    const view=el("div","research-economic");
    const [min,max]=displayDomain(rows,key);
    const name=key==="pnl"?"Realized P&L":"ROI";
    const format=v=>key==="pnl"?delta(v,true):(v===0?"0%":`${v<0?"−":"+"}${Math.abs(v).toFixed(1)}%`);
    for(const row of rows) {
      const line=el("div","research-economic-row");
      line.append(linkedLabel(row,"research-series-label"));
      if(row.status!=="complete"||row[key]===null) {
        line.append(el("span","research-bar-missing",row.status==="complete"?"N/A":statusText(row)),el("span","research-value","—"));
      } else {
        line.append(tickBar(row[key],min,max,`${row.label} ${name} ${row[key+"Text"]}`),
          el("b","research-value "+color(row[key]),row[key+"Text"]));
      }
      view.append(line);
    }
    const axis=el("div","research-economic-row research-axis");
    axis.append(el("span"));
    const labels=el("div","research-ticks");
    for(let i=0;i<=4;i++)labels.append(el("span",null,format(min+(max-min)*i/4)));
    axis.append(labels,el("span"));view.append(axis);
    chartCaption(view,key==="pnl"?"Simulated net profit / loss (USD).":"Net profit divided by gross invested capital.");
    return view;
  }
  function compare(table) {
    const {total,rows,complete}=dataViews(table);
    const f=el("figure","research-figure research-comparison chart");
    const tabs=el("div","research-tabs");
    tabs.setAttribute("aria-label","Comparison metric");
    const views=new Map();const controls=[];
    for(const [key,label] of [["follow","Follow decisions"],["pnl","Realized P&L"],["roi","ROI"]]) {
      const b=el("button","research-tab",label);
      b.type="button";b.dataset.metric=key;b.setAttribute("aria-pressed",String(key==="follow"));controls.push(b);
      b.addEventListener("click",()=>{for(const [k,v] of views)v.hidden=k!==key;controls.forEach(x=>x.setAttribute("aria-pressed",String(x===b)));});
      tabs.append(b);
    }
    f.append(tabs);
    const first=el("div","case-plots research-follow");
    const grid=el("div","series-grid");
    for(const row of rows) {
      const block=el("div","waffle research-waffle"+(row.status==="complete"?"":" research-waffle-empty"));
      block.append(linkedLabel(row,"research-series-label"));
      const count=el("p","research-count");
      if(row.status==="complete") {
        count.append(el("strong",null,String(row.follows)),el("span",null,` / ${total}`));
        block.append(count,completedDots(row.follows,total),el("small",null,`${Number((100*row.follows/total).toFixed(1))}% follow rate`));
      } else {
        count.append(el("strong",null,"—"),el("span",null,` / ${total}`));
        const blank=el("div","research-empty-grid",statusText(row));
        blank.setAttribute("aria-label",`${row.label}: ${statusText(row)}, no scored chart`);
        block.append(count,blank,el("small",null,"No current score"));
      }
      grid.append(block);
    }
    first.append(grid);
    if(complete.length) {
      const key=el("p","key research-key");key.append(el("span","yes","Follow"),el("span",null,"Skip"),el("small",null,"Counts grouped; not case order"));
      first.append(key);
    }
    views.set("follow",first);f.append(first);
    for(const k of ["pnl","roi"]) {
      const v=economicView(rows,k);v.hidden=true;views.set(k,v);f.append(v);
    }
    chartSource(table,f);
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
    count.append(el("strong",null,`${done.length}/${entries.length}`),meter,el("span",null,entries.some(td=>td.dataset.status==="superseded")?"Old runs remaining":"Verified runs"));
    const panel=el("figure","research-figure research-core");table.before(panel);panel.append(count,table);
    table.classList.add("visual-core-matrix");
    entries.forEach(td=>{
      if(td.dataset.status==="complete") {
        const value=number(td.querySelector("a").textContent);
        const node=tickBar(value,range[0],range[1],`Realized P&L: ${td.querySelector("a").textContent.trim()}`);
        node.classList.add("visual-core-bar"); td.append(node);
      } else td.classList.add("visual-pending-cell");
    });
  }
  function repeat(table) {
    const rows=[...table.tBodies[0].rows];
    const f=el("figure","research-figure visual-repeats");
    const parsed=rows.map(tr=>({label:tr.querySelector("th").textContent.trim(),...(()=>{const [done,total]=tr.querySelector("td").textContent.trim().split("/").map(Number);return{done,total}})()}));
    const total=parsed.reduce((a,b)=>a+b.total,0), done=parsed.reduce((a,b)=>a+b.done,0);
    const caption=el("figcaption","visual-caption");
    caption.append(el("strong",null,`${done}/${total} repetitions verified`));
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
    const f=el("figure","research-figure visual-contrasts");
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
    for(const table of document.querySelectorAll("#q1 table")) q1(table);
    for(const table of document.querySelectorAll("#q2 table,#q3 table")) compare(table);
    for(const table of document.querySelectorAll("#q4 table")) repeat(table);
    for(const node of document.querySelectorAll("[data-contrasts]")) contrast(node);
  } catch (error) {
    console.error("Progress visualization data error",error);
    // Original tables remain the accessible fallback if data cannot be parsed.
    document.querySelectorAll(".visual-data").forEach(details=>details.open=true);
  }
})();
