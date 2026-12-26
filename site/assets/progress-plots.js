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
  // Display-only permutation of anonymous CATEGORY COUNTS. Never shuffle real
  // ordinal data: none is present in the site. The seed merely fixes the layout.
  function shuffleCategories(groups) {
    const values=[];
    for(const [key,v] of Object.entries(groups).sort())for(let i=0;i<v.count;i++)values.push(key);
    let x=0x301fca17;
    for(let i=values.length-1;i>0;i--){x^=x<<13;x^=x>>>17;x^=x<<5;const j=(x>>>0)%(i+1);[values[i],values[j]]=[values[j],values[i]];}
    return values;
  }
  function pairData(table,rows,total) {
    const complete=rows.filter(r=>r.status==="complete");
    if(!complete.length)return null;
    let data=table.dataset.joint?JSON.parse(table.dataset.joint):null;
    if(data){
      const names=complete.map(r=>r.arm);
      // New completed arms must provide newly verified joint counts; a stale
      // joint must not silently misrepresent their pairwise agreement.
      if(data.arms.join("|")!==names.join("|")) data=null;
    }
    if(!data&&complete.length===1) data={arms:[complete[0].arm],groups:{"0":{count:total-complete[0].follows},"1":{count:complete[0].follows}}};
    if(!data)return null;
    const entries=Object.entries(data.groups);
    if(entries.some(([k,v])=>k.length!==data.arms.length||!/^[01]+$/.test(k)||!Number.isInteger(v.count)||v.count<0) ||
        entries.reduce((n,[,v])=>n+v.count,0)!==total ||
        data.arms.some((arm,i)=>entries.reduce((n,[k,v])=>n+(k[i]==="1"?v.count:0),0)!==complete.find(r=>r.arm===arm).follows))throw Error("Invalid joint aggregate");
    return {...data,layout:shuffleCategories(data.groups)};
  }
  const jointName=(key,names)=>{
    const followed=names.filter((_,i)=>key[i]==="1");
    return followed.length===0?"None followed":followed.length===names.length&&names.length>1?(names.length===2?"Both followed":"All three followed"):followed.join(" + ")+" only";
  };
  function decisionGrid(row,data,total,names) {
    const columns=total===500?25:20,rows=Math.ceil(total/columns),pitch=12;
    const node=chart(columns*pitch,rows*pitch,`${row.follows} of ${total} follow; anonymous decision categories`);
    node.classList.add("aggregate-waffle-svg");
    const local=data||{arms:[row.arm],groups:{"0":{count:total-row.follows},"1":{count:row.follows}}};
    const layout=data?data.layout:shuffleCategories(local.groups);
    const a=local.arms.indexOf(row.arm);
    layout.forEach((key,i)=>{
      const cx=(i%columns)*pitch+pitch/2,cy=Math.floor(i/columns)*pitch+pitch/2;
      const followed=key[a]==="1",count=key.split("1").length-1;
      const cls="joint-mark "+(!followed?"visual-skip-dot":count===3?"triple":count===2?"shared":"visual-follow-dot solo-"+key.indexOf("1"));
      const attr={class:cls,"data-group":key};
      const mark=!followed||count===1?sv("circle",{...attr,cx,cy,r:followed?4.35:3.25}):count===2?sv("path",{...attr,d:`M${cx} ${cy-5.5}l5.5 5.5 -5.5 5.5 -5.5 -5.5Z`}):sv("rect",{...attr,x:cx-4.5,y:cy-4.5,width:9,height:9});
      node.append(mark);
    });
    // One keyboard focus stop per chart; aggregate legend stays clickable.
    node.setAttribute("tabindex","0");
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
    if(!complete.length){
      const f=el("figure","research-figure compact-pending research-evidence");
      const slots=el("div","pending-evidence-slots");
      for(const row of rows){const item=el("div","pending-evidence-slot");item.append(el("span","pending-marker"),el("b",null,row.label));slots.append(item);}
      f.append(slots);table.before(f);table.hidden=true;return;
    }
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
    table.before(f);table.classList.add("visible-compact-results");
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
  function combinedPnlView(data,rows) {
    const available=data&&Object.values(data.groups).every(v=>!v.count||Number.isFinite(v.pnl));
    if(!available)return null;
    const view=el("div","joint-finance");
    const completed=rows.filter(r=>r.status==="complete");
    const names=completed.map(shortLabel);
    const entries=Object.entries(data.groups).filter(([k,v])=>v.count&&k.includes("1"));
    const extent=Math.max(1,...entries.map(([,v])=>Math.abs(v.pnl)));
    const heading=el("div","joint-finance-head");
    heading.append(el("b",null,"Selection"),el("b",null,"Trades"),el("b",null,"Net P&L contribution"));view.append(heading);
    for(const [key,v] of entries.sort((a,b)=>b[0].split("1").length-a[0].split("1").length)){
      const line=el("div","joint-finance-line");
      const count=key.split("1").length-1,label=el("span","joint-name");
      label.append(el("i",count===3?"glyph-all":count===2?"glyph-pair":"glyph-one solo-"+key.indexOf("1")),el("span",null,jointName(key,names)));
      line.append(label,el("b",null,String(v.count)),tickBar(v.pnl,-extent,extent,`${jointName(key,names)}: ${delta(v.pnl,true)}`),el("b",color(v.pnl),delta(v.pnl,true)));view.append(line);
    }
    const cap=el("p","research-caption","Shared picks are counted once here; each arm’s total is below.");view.append(cap);
    return view;
  }
  function compare(table) {
    const {total,rows,complete}=dataViews(table);
    const data=pairData(table,rows,total), f=el("figure","research-figure research-comparison chart");
    const tabs=el("div","research-tabs");tabs.setAttribute("aria-label","Comparison metric");
    const views=new Map(),controls=[];
    if(complete.length)for(const [key,label] of [["follow","Follow decisions"],["pnl","Realized P&L"],["roi","ROI"]]) {
      const b=el("button","research-tab",label);b.type="button";b.dataset.metric=key;b.setAttribute("aria-pressed",String(key==="follow"));controls.push(b);
      b.addEventListener("click",()=>{for(const [k,v] of views)v.hidden=k!==key;controls.forEach(x=>x.setAttribute("aria-pressed",String(x===b)));});tabs.append(b);
    }
    if(complete.length)f.append(tabs);
    const first=el("div","case-plots research-follow");
    const grid=el("div","series-grid");
    const names=complete.map(shortLabel);
    if(complete.length>1&&data)first.append(el("p","case-guide",`Aligned decision groups · ${total} trades · shuffled display, not case order.`));
    for(const row of rows) {
      const block=el("div","waffle research-waffle"+(row.status==="complete"?"":" research-waffle-empty"));
      block.append(el("b","research-series-label",shortLabel(row)));
      if(row.status==="complete"){
        const count=el("p","research-count");count.append(el("strong",null,String(row.follows)),el("span",null,` / ${total}`));
        block.append(count,decisionGrid(row,data,total,names),el("small",null,`${Number((100*row.follows/total).toFixed(1))}% follow rate`));
      }else{
        const neutral=el("p","research-pending",row.status==="superseded"?"Replaced":"Pending");neutral.setAttribute("aria-label",`${row.label}: ${statusText(row)}`);block.append(neutral);
      }
      grid.append(block);
    }
    first.append(grid);
    if(complete.length){
      const key=el("p","key research-key"), readout=el("p","joint-readout");
      const groupNames=data?Object.keys(data.groups):[];
      const select=(group)=>{
        const marks=first.querySelectorAll(".joint-mark");
        marks.forEach(m=>m.classList.toggle("joint-dim",group!=null&&m.dataset.group!==group));
        if(group==null)readout.textContent=data&&complete.length>1?"Hover or tap a decision group.":"";
        else if(data)readout.textContent=`${jointName(group,names)} · ${data.groups[group].count} of ${total}`;
      };
      if(data&&complete.length>1){
        for(const group of groupNames.filter(g=>data.groups[g].count).sort((a,b)=>b.split("1").length-a.split("1").length)){
          const count=group.split("1").length-1;
          const b=el("button","joint-key-item",`${jointName(group,names)} · ${data.groups[group].count}`);
          b.type="button";b.dataset.group=group;b.prepend(el("i",count===3?"glyph-all":count===2?"glyph-pair":count===1?"glyph-one solo-"+group.indexOf("1"):"glyph-none"));
          b.addEventListener("pointerenter",()=>select(group));b.addEventListener("pointerleave",()=>select(null));b.addEventListener("focus",()=>select(group));b.addEventListener("blur",()=>select(null));b.addEventListener("click",()=>{const active=b.getAttribute("aria-pressed")==="true";key.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed","false"));if(!active)b.setAttribute("aria-pressed","true");select(active?null:group);});b.setAttribute("aria-pressed","false");key.append(b);
        }
        first.addEventListener("pointerover",e=>{const group=e.target.dataset.group;if(group!=null)select(group)});
        first.addEventListener("pointerout",e=>{if(e.target.classList.contains("joint-mark"))select(null)});
        first.addEventListener("click",e=>{const group=e.target.dataset.group;if(group!=null&&e.target.classList.contains("joint-mark"))select(group)});
        select(null);
      }else{
        key.append(el("span","yes","Follow"),el("span",null,"Skipped"));
        if(complete.length>1)readout.textContent="Independent totals; joint comparison awaits verified paired counts.";
      }
      first.append(key);if(readout.textContent)first.append(readout);
    }
    views.set("follow",first);f.append(first);
    for(const k of ["pnl","roi"])if(complete.length) {
      const v=(k==="pnl"?combinedPnlView(data,rows):null)||economicView(rows,k);
      v.hidden=true;views.set(k,v);f.append(v);
    }
    table.before(f);
    if(complete.length)table.classList.add("visible-compact-results");
    else table.hidden=true;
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
    table.before(f);table.hidden=true;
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
    for(const section of document.querySelectorAll("#q1,#q2,#q3")){
      for(const sentence of section.querySelectorAll(".research-insight")){
        const block=sentence.parentElement;
        const key=block.dataset.progressTask,cohort=block.dataset.progressCohort||"";
        const graphBlock=[...section.querySelectorAll("div[data-progress-task]")].find(e=>e.dataset.progressTask===key&&(e.dataset.progressCohort||"")===cohort&&e.querySelector("figure.research-figure"));
        if(graphBlock)graphBlock.querySelector("figure.research-figure").before(sentence);
      }
    }
  } catch (error) {
    console.error("Progress visualization data error",error);
    // Original tables remain the accessible fallback if data cannot be parsed.
    document.querySelectorAll(".visual-data").forEach(details=>details.open=true);
  }
})();
