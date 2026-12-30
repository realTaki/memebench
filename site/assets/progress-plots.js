// Bind verified current cohort data to the original eb8d3f3 Progress figures.
// The HTML tables remain the data source; the historical figure DOM, CSS, and
// case-plots cursor interaction remain unchanged apart from cohort/aggregate input.
(() => {
  "use strict";
  const NS="http://www.w3.org/2000/svg";
  const svg=(name,attrs)=>{const n=document.createElementNS(NS,name);for(const[k,v]of Object.entries(attrs))n.setAttribute(k,v);return n};
  const numeric=s=>Number(s.replace(/[$,%\s]/g,"").replace(/−/g,"-"));
  const pct=n=>Number(n.toFixed(1))+"%";
  function rows(table){
    return [...table.tBodies[0].rows].map(tr=>{
      const cells=[...tr.querySelectorAll("td")],status=tr.dataset.status;
      const value={arm:tr.dataset.arm,label:tr.querySelector("th").textContent.trim(),status,flips:tr.dataset.followToSkip!==undefined?[+tr.dataset.followToSkip,+tr.dataset.skipToFollow]:null};
      if(status==="complete"){value.count=parseInt(cells[0].textContent,10);value.pnl=numeric(cells[2].textContent);value.pnlText=cells[2].textContent.trim();}
      return value;
    });
  }
  function shuffle(groups){
    const values=[];
    for(const[k,v]of Object.entries(groups).sort())for(let i=0;i<v.count;i++)values.push(k);
    let x=0x301fca17;for(let i=values.length-1;i>0;i--){x^=x<<13;x^=x>>>17;x^=x<<5;const j=(x>>>0)%(i+1);[values[i],values[j]]=[values[j],values[i]];}
    return values;
  }
  const single=(r,n)=>({arms:[r.arm],groups:{"0":{count:n-r.count},"1":{count:r.count}}});
  function joint(table,complete,n){
    if(!complete.length)return null;
    const d=table.dataset.joint?JSON.parse(table.dataset.joint):null;
    if(!d||d.arms.join("|")!==complete.map(r=>r.arm).join("|"))return complete.length===1?single(complete[0],n):null;
    const groups=Object.entries(d.groups);
    if(groups.some(([k,v])=>k.length!==d.arms.length||!/^[01]+$/.test(k)||!Number.isInteger(v.count)||v.count<0)||groups.reduce((a,[,v])=>a+v.count,0)!==n||d.arms.some((_,i)=>groups.reduce((a,[k,v])=>a+(k[i]==="1"?v.count:0),0)!==complete[i].count))throw Error("Invalid joint aggregate");
    return d;
  }
  function q1(table,fig,data,n){
    const base=data.find(r=>r.arm==="full"&&r.status==="complete"), body=fig.querySelector("tbody"), row=body.rows[0].cloneNode(true);body.replaceChildren();
    const masks=data.filter(r=>r.arm!=="full");
    fig.querySelector("caption").textContent=base?`All evidence: ${base.count} of ${n} followed (${pct(base.count/n*100)})`:"All evidence: pending";
    const rateMax=Math.max(16,...data.filter(r=>r.status==="complete").map(r=>Math.ceil(r.count/n*10)*10));
    const pairs=masks.map(r=>{
      if(!base||r.status!=="complete")return null;
      if(r.flips&&r.flips.every(Number.isInteger)&&r.flips.every(v=>v>=0)&&r.flips[0]<=base.count&&r.flips[1]<=n-base.count&&r.count===base.count-r.flips[0]+r.flips[1])return r.flips;
      if(base.count===0)return[0,r.count];if(base.count===n)return[n-r.count,0];if(r.count===0)return[base.count,0];if(r.count===n)return[0,n-base.count];return null;
    });
    const max=Math.max(32,...pairs.filter(Boolean).map(p=>p[0]+p[1]));
    masks.forEach((r,i)=>{
      const tr=row.cloneNode(true),[rate,changed]=tr.querySelectorAll("td");tr.querySelector("th").textContent=r.label;
      if(r.status!=="complete"){rate.textContent="Pending";changed.textContent="—";tr.dataset.pending="";body.append(tr);return;}
      const rate0=r.count/n*100;rate.querySelector("b").textContent=pct(rate0);
      if(base){const d=rate0-base.count/n*100;rate.querySelector(".parts span").textContent=(d>0?"+":"")+Number(d.toFixed(1))+" pp";const x=160*(base.count/n*100)/rateMax;rate.querySelectorAll("path").forEach(p=>p.setAttribute("d",`M${x} 0V18`));}
      else rate.querySelectorAll("path").forEach(p=>p.remove());
      rate.querySelector("rect").setAttribute("width",160*rate0/rateMax);
      const pair=pairs[i];if(!pair){changed.textContent="Awaiting control";body.append(tr);return;}
      changed.querySelector("b").textContent=pair[0]+pair[1];changed.querySelector(".parts .lost").prepend(pair[0]);changed.querySelector(".parts .added").prepend(pair[1]);
      const lost=320*pair[0]/max,added=320*pair[1]/max;
      changed.querySelector("rect.lost").setAttribute("width",lost);changed.querySelector("rect.added").setAttribute("x",lost);changed.querySelector("rect.added").setAttribute("width",added);changed.querySelector("path").setAttribute("d",`M${lost} 4V14`);body.append(tr);
    });
    fig.querySelector("figcaption > span").textContent=base?`Tick: ${pct(base.count/n*100)} with all evidence. Rate change in percentage points (pp).`:"No verified full-evidence run yet.";
  }
  function compare(table,fig,data,n,uid){
    const root=fig.matches(".case-plots")?fig:fig.querySelector(".case-plots"),complete=data.filter(r=>r.status==="complete"),pair=joint(table,complete,n);
    const columns=n===500?25:20,rows=Math.ceil(n/columns),w=columns*12,h=rows*12;
    root.dataset.columns=columns;root.dataset.rows=rows;root.dataset.matched=String(!!pair);root.dataset.anonymous="true";
    const guide=root.querySelector(".case-guide");
    guide.firstChild.textContent=pair&&complete.length>1?`Same anonymous groups, same positions, ${columns} per row. `:complete.length>1?"Independent totals; matched counts pending. ":`${columns} per row, shuffled display. `;
    if(!complete.length)guide.textContent="Awaiting verified runs.";
    let shared=pair?shuffle(pair.groups):null;
    [...root.querySelectorAll(".waffle")].forEach((panel,i)=>{
      const r=data[i];if(r.status!=="complete"){panel.dataset.pending="";panel.querySelector("p").hidden=true;panel.querySelector("svg").remove();panel.querySelector("small").textContent=r.status==="superseded"?"Archived":"Pending";return;}
      panel.querySelector("strong").textContent=r.count;panel.querySelector("p span").textContent="/ "+n;panel.querySelector("small").textContent=pct(100*r.count/n)+" follow rate";
      const chart=panel.querySelector("svg"),pat=chart.querySelector("pattern"),id=`skips-${uid}-${i}`;
      pat.id=id;chart.setAttribute("viewBox",`0 0 ${w} ${h}`);chart.setAttribute("width",w);chart.setAttribute("height",h);chart.setAttribute("aria-label",`${r.label}: ${r.count} of ${n} followed; anonymous display groups`);
      const bg=chart.querySelector("rect");bg.setAttribute("width",w);bg.setAttribute("height",h);bg.setAttribute("fill",`url(#${id})`);
      const display=pair||single(r,n),layout=shared||shuffle(display.groups),arm=display.arms.indexOf(r.arm),cursor=chart.querySelector(".cursor");
      layout.forEach((key,j)=>{
        if(key[arm]!=="1")return;
        const x=(j%columns+.5)*12,y=(Math.floor(j/columns)+.5)*12,num=key.split("1").length-1,a={"data-case":j+1};
        const mark=num===3?svg("rect",{...a,x:x-5,y:y-5,width:10,height:10,class:"triple"}):num===2?svg("path",{...a,d:`M${x} ${y-6}l6 6-6 6-6-6Z`,class:"shared"}):svg("circle",{...a,cx:x,cy:y,r:5.1});
        chart.insertBefore(mark,cursor);
      });
    });
    const key=root.querySelector(".key"),done=complete.length;
    if(!done)key.hidden=true;else if(done<3){const triple=key.querySelector(".triple");if(triple)triple.remove();}
    if(pair&&done>1){
      key.replaceChildren();
      for(const [k,v]of Object.entries(pair.groups).sort((a,b)=>b[0].split("1").length-a[0].split("1").length)){
        if(!v.count)continue;const span=document.createElement("span"),names=complete.filter((_,i)=>k[i]==="1").map(r=>r.label),num=names.length;
        if(num)span.className=num===3?"triple":num===2?"pair":"yes";
        span.textContent=(num===0?"Skipped by all":num===done&&done>1?(done===2?"Both":"All three"):names.join(" + ")+" only")+" · "+v.count;key.append(span);
      }
    }
    if(fig.id==="decisions"){
      fig.id="decisions-"+uid;
      for(const input of fig.querySelectorAll('input[type="radio"]')){const metric=input.id;input.dataset.metric=metric;input.id=`${metric}-${uid}`;input.name="metric-"+uid;const label=fig.querySelector(`label[for="${metric}"]`);label.htmlFor=input.id;label.dataset.metric=metric;}
      fig.querySelector("legend").textContent=`Metric for ${n} matched cases in experiment Q2`;
      const lo=Math.min(0,...complete.map(r=>r.pnl)),hi=Math.max(0,...complete.map(r=>r.pnl)),extent=Math.max(1,Math.abs(lo),Math.abs(hi)),step=10**Math.floor(Math.log10(extent)),max=Math.ceil(extent/step)*step,min=lo<0?-max:0,x=v=>15+300*(v-min)/(max-min),zero=x(0);
      [...fig.querySelectorAll(".bars .bar:not(.axis)")].forEach((line,i)=>{const r=data[i],b=line.querySelector("b:last-child"),chart=line.querySelector("svg"),p=chart.querySelectorAll("path");if(r.status!=="complete"){chart.style.visibility="hidden";b.textContent="Pending";return;}
        p[0].setAttribute("d",[15,115,215,315].map(v=>`M${v} 0V24`).join(" "));p[1].setAttribute("d",`M${zero} 0V24`);p[2].setAttribute("d",`M${zero} 12H${x(r.pnl)}`);p[2].setAttribute("class",r.pnl<0?"down":"up");b.className=r.pnl<0?"down":"up";b.textContent=r.pnlText;});
      [...fig.querySelectorAll(".bar.axis div span")].forEach((e,i)=>{const v=min+(max-min)*i/3;e.textContent=(v<0?"−$":v>0?"+$":"$")+Number(Math.abs(v).toFixed(2));});
    }
  }
  [...document.querySelectorAll("table[data-original-plot]")].forEach((table,i)=>{
    const type=table.dataset.originalPlot;
    // The unified ablation card is drawn once by progress-visuals.js.
    if(type==="q1")return;
    const fig=document.querySelector("#original-"+type).content.firstElementChild.cloneNode(true),data=rows(table),n=+table.dataset.count||200;
    compare(table,fig,data,n,i);
    // Q2 repeat panels retain the exact anonymous joint plots, but put
    // realized P&L next to each harness's follow count instead of a second switch.
    if(table.dataset.q2Round){
      fig.classList.add("q2-round-chart");
      fig.dataset.q2Round=table.dataset.q2Round;
      fig.querySelector(".selectors").remove();
      fig.querySelectorAll("input[type=radio]").forEach(x=>x.remove());
      fig.querySelector(".second-view").remove();
      fig.querySelector(".first-view").classList.remove("first-view");
      const panels=[...fig.querySelectorAll(".waffle")];
      for(const [j,panel] of panels.entries()){
        const tr=table.tBodies[0].rows[j],r=data[j],value=document.createElement("div");
        value.className="q2-pnl";
        const link=tr.querySelector("th a").cloneNode();
        link.className=r.pnl<0?"down":"up";
        link.textContent=r.pnlText;
        link.setAttribute("aria-label",r.label+": "+r.pnlText+" realized P&L. Open verified run.");
        value.append(document.createTextNode("P&L "),link);
        panel.append(value);
      }
      table.hidden=true;table.dataset.visualSource="";
    }
    table.before(fig);
  });
})();
