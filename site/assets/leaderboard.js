// The published reports stay readable when scripting is unavailable.
(() => {
  const section = document.querySelector("#current-ranking");
  // Older cached pages use a table and selects. Leave their static results intact.
  if (section?.dataset.chart !== "3" ||
      getComputedStyle(section).getPropertyValue("--chart-layout").trim() !== "3") return;
  const figure = section.querySelector("#comparison");
  const svg = figure.querySelector(".chart-plot > svg");
  const popover = figure.querySelector("#point-details");
  const plot = figure.querySelector(".chart-plot");
  const detail = popover?.querySelector(".detail-content");
  const closeButton = popover?.querySelector(".close-details");
  const runs = [...section.querySelectorAll("#runs article")];
  const baselineEntries = [...section.querySelectorAll("#baseline-references article")];
  const repeatEntries = [...section.querySelectorAll("#repeat-runs [data-repeat-group]")];
  const repeatKey = figure.querySelector("#repeat-key");
  const baselineKey = figure.querySelector("#baseline-key");
  const metric = {copied: "Copies", invested: "Capital", cost: "estimated cost per task (US cents)", time: "Answer time per task (seconds)", tokens: "Uncached input + output tokens per task", pnl: "P&L", roi: "ROI"};
  const captions = {
    copied: "Copies count the buys the agent chose to follow in the selected cohort.",
    invested: "Capital includes the first $1 and every additional buy in the replay.",
    cost: "Cost/task is an API estimate in US cents, not an invoice. The frontier uses base estimates.",
    time: "Seconds per answer: ZeroShot Agent time; Modeling live time only (fit excluded). Setup and verification are excluded.",
    tokens: "Tokens/task = (reported input − cached input + output) / full scored cases; only with complete cache-metered input. Cache hit = cached / cache-metered input; repeated groups show the pooled ratio. Not context size, cost or compute. Modeling includes fit + live; ZeroShot uses selected scored attempts. SDK aggregates and unmetered usage are not full provider metering."
  };
  // Bank of Canada, 11 Dec 2026: CAD per CNY / CAD per USD.
  // Freeze the cross-rate so the chart can be reproduced offline.
  const usdRates = new Map([["USD", 1], ["CNY", 0.2151 / 1.4371]]);
  const taskLegend = figure.querySelector("#task-legend");
  const taskNote = figure.querySelector("#task-note");
  const modelLegend = figure.querySelector("#model-legend");
  const harnessLegend = figure.querySelector("#harness-legend");
  const resetFilters = figure.querySelector("#show-all");
  const filterStatus = figure.querySelector("#filter-status");
  const emptySelection = figure.querySelector(".empty-selection");
  const taskKeys = ["ZeroShot · 200", "Modeling · 500"];
  const taskFor = entry => entry.dataset.task === "Modeling" ? taskKeys[1] : taskKeys[0];
  const excluded = {task: new Set(taskKeys.slice(1)), model: new Set(), harness: new Set()};
  const labels = entry => {
    const harness = entry.querySelector("h3").textContent.trim();
    return {
      task: taskFor(entry),
      model: entry.querySelector("h3 + p")?.textContent.split(" · ")[0] || "Unknown model",
      harness: harness === "Simple" ? "Simple Agent" : harness
    };
  };
  // Keep each published model's color as new results arrive or axes change.
  const modelColors = new Map([
    ["GPT-6.3 Astra", 0], ["GPT-6 Luna", 1], ["GPT-6.2 Sol", 2], ["GPT-6.1 Terra", 3]
  ]);
  const harnessShapes = new Map([["Simple Agent", "circle"], ["Pi", "square"], ["Codex", "triangle"]]);
  const modelColor = model => modelColors.get(model.replace(/‑/g, "-")) ?? 6;
  const harnessShape = harness => harnessShapes.get(harness) ?? "diamond";
  let selected = null;
  let pinned = false;
  let hideTimer;
  let points = [];
  let references = [];
  let returningFocus = false;
  let touchIntent = null;
  let lastChartTouch = -Infinity;
  const actualCenterAt = (x,y) => document.elementFromPoint(x,y)?.closest("#comparison-plot .point") || null;
  const recentChartTouch = () => performance.now()-lastChartTouch < 800;

  // Mobile browsers may snap a touch on empty space to a nearby focusable
  // SVG marker, even when the ray has pointer-events:none. Gate on the actual
  // viewport coordinates, not the adjusted event.target, and handle the tap
  // before a synthetic focus/click can activate an unrelated center.
  svg.addEventListener("pointerdown", event => {
    if (event.pointerType !== "touch") { lastChartTouch = -Infinity; return; }
    const group=actualCenterAt(event.clientX,event.clientY);
    lastChartTouch=performance.now();
    touchIntent={id:event.pointerId,group,x:event.clientX,y:event.clientY};
    const adjusted=event.target.closest?.(".point");
    if (adjusted && adjusted!==group) event.preventDefault();
    if (!group && selected) clearDetails();
  },true);
  svg.addEventListener("pointerup", event => {
    if (event.pointerType !== "touch") return;
    lastChartTouch=performance.now();
    const start=touchIntent;touchIntent=null;
    if (!start || start.id!==event.pointerId || !start.group ||
        Math.hypot(event.clientX-start.x,event.clientY-start.y)>12 ||
        actualCenterAt(event.clientX,event.clientY)!==start.group) return;
    const p=targets().find(p=>p.group===start.group);
    if (!p) return;
    event.preventDefault();
    if (pinned && selected===p.entry) clearDetails();
    else showDetails(p,true);
  },true);
  svg.addEventListener("pointercancel", event => {
    if (event.pointerType==="touch") { touchIntent=null; lastChartTouch=performance.now(); }
  },true);
  document.addEventListener("keydown", () => { lastChartTouch=-Infinity; },true);

  const targets = () => [...points, ...references];

  function clearDetails(restoreFocus = false) {
    const active = targets().find(p => p.entry === selected)?.group;
    clearTimeout(hideTimer);
    selected = null;
    pinned = false;
    popover.hidden = true;
    for (const {group, spread} of targets()) {
      spread?.classList.remove("active");
      group.setAttribute("aria-pressed", "false");
      group.setAttribute("aria-expanded", "false");
    }
    if (restoreFocus) {
      returningFocus = true;
      active?.focus({preventScroll: true});
      returningFocus = false;
    }
  }

  function showDetails(p, pin = false) {
    clearTimeout(hideTimer);
    selected = p.entry;
    pinned = pin;
    for (const {group, entry, spread} of targets()) {
      spread?.classList.toggle("active", entry === selected);
      group.setAttribute("aria-pressed", String(pin && entry === selected));
      group.setAttribute("aria-expanded", String(entry === selected));
    }
    const card = p.observed ? repeatCard(p) : p.entry.cloneNode(true);
    if (!p.observed && points.includes(p)) addTokenDetails(card,[{label:"Original run",tokens:tokenMetrics(p.entry.dataset)}]);
    if (!p.observed && p.entry.dataset.currency === "CNY" && p.cost !== null) {
      const estimate = document.createElement("div");
      const key = document.createElement("dt"), value = document.createElement("dd");
      key.textContent = "US equivalent";
      value.textContent = format("cost", p.cost);
      estimate.append(key, value);
      card.querySelector("dl")?.append(estimate);
    }
    detail.replaceChildren(card);
    popover.hidden = false;
    const gap = 13;
    const width = popover.offsetWidth, height = popover.offsetHeight;
    const maxX = Math.max(0, plot.clientWidth - width - 2);
    const right = p.px + gap;
    const left = p.px - width - gap;
    const x = right <= maxX ? right : left >= 0 ? left : Math.min(maxX, Math.max(0, p.px - width / 2));
    const minY = 3;
    let y = p.py - height - gap;
    if (y < minY) y = p.py + gap;
    y = Math.max(minY, Math.min(y, plot.clientHeight - height - 2));
    popover.style.left = x + "px";
    popover.style.top = y + "px";
  }

  function hoverEnd() {
    clearTimeout(hideTimer);
    if (!pinned) hideTimer = setTimeout(() => clearDetails(), 180);
  }

  function axis(key) {
    return figure.querySelector('input[name="' + key + '"]:checked').value;
  }

  function number(text) {
    return text?.trim() && Number.isFinite(Number(text)) ? Number(text) : null;
  }

  function format(metric, value, digits = 2) {
    if (metric === "copied") return String(value);
    if (metric === "cost") return value.toFixed(digits) + "¢";
    if (metric === "time") return value.toFixed(digits) + "s";
    if (metric === "tokens") return Math.round(value).toLocaleString("en-US");
    const sign = value < 0 ? "−" : "";
    const magnitude = Math.abs(value).toFixed(digits);
    return sign + (metric === "roi" ? magnitude + "%" : "$" + magnitude);
  }

  // Reported uncached input + output, not actual compute or billing. Cache
  // subtraction requires a complete denominator for this run. A missing or
  // partial meter is unknown, never zero. Use the full scored denominator.
  function tokenMetrics(raw) {
    const n = number(raw.cases), input = number(raw.tokenInput), output = number(raw.tokenOutput);
    const cached = number(raw.tokenCached), metered = number(raw.tokenCacheMetered);
    const total = n > 0 && input !== null && output !== null && input >= 0 && output >= 0 &&
      input + output > 0 ? (input + output) / n : null;
    const validCache = total !== null && cached !== null && metered !== null &&
      metered >= 0 && metered <= input && cached >= 0 && cached <= metered;
    const average = validCache && metered === input ? (input - cached + output) / n : null;
    const rate = validCache && metered > 0 ? 100 * cached / metered : null;
    return {average,total,rate,input,output,cached,metered,n,scope:raw.tokenScope};
  }

  function addTokenDetails(card,rows) {
    const box=document.createElement("details");box.className="token-breakdown";
    const summary=document.createElement("summary");summary.textContent="Token usage · reported counts";box.append(summary);
    const shown=v=>v===null?"N/A":format("tokens",v);
    for(const {label,tokens:t} of rows){
      const line=document.createElement("p");
      line.textContent=label+": "+shown(t.average)+" uncached + output/task · "+shown(t.total)+" total/task"
        +" · "+(t.rate===null?"cache unknown":t.rate.toFixed(2)+"% cache")
        +". Input "+shown(t.input)+"; cached "+shown(t.cached)+" of "+shown(t.metered)
        +" metered input; output "+shown(t.output)+"; "+shown(t.n)+" scored cases · "+(t.scope==="sdk-turn"?"SDK whole-turn":"native terminal")+" reported meter.";
      box.append(line);
    }
    card.append(box);
  }

  function tokenPoint(value, rate,pooled=false) {
    return format("tokens", value) + " (" + (rate === null ? "cache unknown" : rate.toFixed(2) + (pooled?"% pooled cache":"% cache")) + ")";
  }

  const sum = a => a.reduce((s,v) => s+v,0);
  const mean = a => sum(a)/a.length;
  const signed = (kind,v) => v === null ? "N/A" : ((kind === "pnl" || kind === "roi") && v > 0 ? "+" : "") + format(kind,v);
  const meanText = (kind,v) => kind === "copied" ? v.toFixed(1).replace(/\.0$/, "") : signed(kind,v);
  const countText = p => "n=" + p.valid.length + (p.valid.length !== p.observed.length ? "/" + p.observed.length : "");
  const reportLink = file => "https://github.com/realTaki/memebench/blob/main/" + file;

  // Match exactly one historical Core point to the explicit full-evidence
  // roster. Each source observation contributes its paired (x,y) only if
  // both selected metrics are defined; no independent min/max or imputed ROI.
  function representative(entry, task, model, harness, x, y) {
    const group = repeatEntries.find(e => taskFor(e) === task && e.dataset.model === model && e.dataset.harness === harness);
    if (!group) return null;
    const observed = [...group.querySelectorAll("[data-repeat]")].map(row => {
      const raw = row.dataset, tokens = tokenMetrics(raw);
      const a = x === "tokens" ? tokens.average : number(raw[x]);
      const b = number(raw[y]);
      return {raw, tokens, a, b, valid:a !== null && b !== null && a >= 0};
    });
    const valid = observed.filter(r => r.valid);
    if (!valid.length) return {observed, valid, a:null, b:null};
    const cacheRate = valid.every(r => r.tokens.rate !== null)
      ? 100*sum(valid.map(r => number(r.raw.tokenCached)))/sum(valid.map(r => number(r.raw.tokenCacheMetered))) : null;
    const meanCacheRate=valid.every(r=>r.tokens.rate!==null)?mean(valid.map(r=>r.tokens.rate)):null;
    return {observed, valid, a:mean(valid.map(r=>r.a)), b:mean(valid.map(r=>r.b)), cacheRate,meanCacheRate, x, y,
      repeatId:group.dataset.repeatGroup};
  }

  function repeatCard(p) {
    const card = document.createElement("article");
    const append = (parent,tag,text,cls="") => {
      const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;parent.append(el);return el;
    };
    append(card,"h3",p.name);
    append(card,"p",p.task+" · Medium · "+countText(p)+" valid paired runs");
    append(card,"p","Mean: "+(p.x==="tokens"?tokenPoint(p.a,p.cacheRate,true):meanText(p.x,p.a))+" · "+meanText(p.y,p.b),"repeat-summary");
    const ul=append(card,"ul","","repeat-details");
    for (const r of p.observed) {
      const li=append(ul,"li","");
      const line=append(li,"p","","repeat-row");
      const link=append(line,"a",r.raw.repeat);
      link.href=reportLink(r.raw.source);
      const xValue=r.a===null?"N/A":p.x==="tokens"?tokenPoint(r.a,r.tokens.rate):signed(p.x,r.a);
      append(line,"span",xValue);
      append(line,"strong",signed(p.y,r.b));
      const note=[];
      if(r.raw.role==="core") note.push("Original main-board run");
      if(r.raw.role==="full-control") note.push("Separate full-evidence control · solo");
      if(r.raw.role==="supplemental") note.push("Earlier completed run · different peer exposure");
      if(r.raw.role==="q4-solo") note.push("Verified solo repeat");
      if(r.raw.role==="q4-descriptive") note.push("Verified full-evidence repeat · "+r.raw.peerLoad+"; descriptive timing");
      if(number(r.raw.timeouts)>0)note.push(r.raw.timeouts+" timeout scored as no trade");
      if(number(r.raw.providerBlocks)>0)note.push(r.raw.providerBlocks+" confirmed provider blocks scored as no trade");
      const otherNoAnswers=number(r.raw.noAnswers)===null?0:number(r.raw.noAnswers)-(number(r.raw.providerBlocks)||0);
      if(otherNoAnswers>0)note.push(otherNoAnswers+" other no answers scored as no trade");
      if(!r.valid)note.push("Excluded on these axes: missing/undefined paired metric");
      if(note.length)append(li,"p",note.join(" · "),"repeat-other");
    }
    // Summaries use the observed valid values, not a fitted uncertainty interval.
    for(const kind of ["pnl","roi"]){
      const values=p.observed.map(r=>number(r.raw[kind]))
        .filter(v=>v!==null).sort((a,b)=>a-b);
      if(values.length){const n=values.length,m=(values[Math.floor((n-1)/2)]+values[Math.floor(n/2)])/2;
        append(card,"p",metric[kind]+" median "+signed(kind,m)+" · range "+signed(kind,values[0])+" to "+signed(kind,values[n-1])+" (n="+n+")","repeat-other");}
    }
    append(card,"p","Solid center: equal-run mean of valid pairs. Faint spokes end at individual observations; not a fitted trend or confidence interval.");
    if(p.cacheRate!==null&&p.meanCacheRate!==null)
      append(card,"p","Cache hit among valid pairs: pooled "+p.cacheRate.toFixed(2)+"% · equal-run mean "+p.meanCacheRate.toFixed(2)+"%.","repeat-other");
    addTokenDetails(card,p.observed.map(r=>({label:r.raw.repeat,tokens:r.tokens})));
    append(card,"p","Same task, ordered cases and full evidence. Source versions and peer exposure can differ; observed resource values are descriptive. Token cache % pools reported cache-metered input.","time-explainer");
    const hist=append(card,"details","","repeat-original");
    append(hist,"summary","Original scorecard (not a separate plotted point)");
    hist.append(p.entry.cloneNode(true));
    return card;
  }

  function drawSpread(layer,p,X,Y) {
    const px=X(p.a),py=Y(p.b);
    const spread=shape(layer,"g",{class:"spread-graphic","data-repeat-id":p.repeatId,
      "data-ink":modelColor(p.model),"aria-hidden":"true"});
    p.spread=spread;
    for (const r of p.valid) {
      const rx=X(r.a),ry=Y(r.b),dx=rx-px,dy=ry-py,len=Math.hypot(dx,dy);
      const tx=len>1e-9?-dy*4/len:4,ty=len>1e-9?dx*4/len:0;
      shape(spread,"line",{class:"repeat-spoke","data-repeat":r.raw.repeat,
        x1:px,y1:py,x2:rx,y2:ry});
      shape(spread,"line",{class:"repeat-tick","data-repeat":r.raw.repeat,"data-px":rx,"data-py":ry,
        x1:rx-tx,y1:ry-ty,x2:rx+tx,y2:ry+ty});
    }
  }

  function tokenTick(value) {
    if (value >= 1e6) return +(value / 1e6).toFixed(3) + "M";
    if (value >= 1e3) return +(value / 1e3).toFixed(3) + "k";
    return format("tokens", value);
  }

  function shape(parent, tag, attrs, text = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  function marker(parent, kind, cx, cy, size, attrs) {
    switch (kind) {
      case "circle":
        return shape(parent, "circle", {...attrs, cx, cy, r: size});
      case "square":
        return shape(parent, "rect", {...attrs, x: cx - size, y: cy - size,
          width: 2 * size, height: 2 * size, rx: size / 5});
      case "triangle":
        return shape(parent, "polygon", {...attrs, points:
          [[cx, cy - 1.35 * size], [cx - 1.16 * size, cy + .68 * size],
            [cx + 1.16 * size, cy + .68 * size]].map(p => p.join(",")).join(" ")});
      default:
        return shape(parent, "polygon", {...attrs, points:
          [[cx, cy - size], [cx - size, cy], [cx, cy + size], [cx + size, cy]].map(p => p.join(",")).join(" ")});
    }
  }

  function initLegend(list, values, type) {
    for (const value of (type === "task" ? taskKeys : [...new Set(values)].sort())) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "legend-toggle";
      button.setAttribute("aria-pressed", String(!excluded[type].has(value)));
      button.setAttribute("aria-controls", svg.id);
      if (type !== "task") {
        const key = shape(button, "svg", {viewBox: "0 0 20 20", "aria-hidden": "true", focusable: "false"});
        if (type === "model") button.dataset.ink = modelColor(value);
        marker(key, type === "model" ? "circle" : harnessShape(value), 10, 10, 6, {class: "swatch"});
      }
      const label = document.createElement("span");
      label.textContent = value;
      button.append(label);
      button.addEventListener("click", () => {
        if (type === "task") {
          excluded.task = new Set(taskKeys.filter(key => key !== value));
          for (const control of taskLegend.querySelectorAll("button")) control.setAttribute("aria-pressed", String(control.textContent === value));
        } else {
          const enabled = excluded[type].delete(value);
          if (!enabled) excluded[type].add(value);
          button.setAttribute("aria-pressed", String(enabled));
        }
        update();
      });
      item.append(button);
      list.append(item);
    }
  }

  // Fit the currently visible runs, keeping zero only when it is a nearby
  // reference (or in the values' range). A flat or single-point group still
  // gets a readable nonzero domain and integral copy-count ticks.
  // Log is a continuous symmetric log1p map, so an observed zero is not
  // discarded and negative P&L/ROI keeps its sign. The transition scale is
  // fixed per original unit, independent of task, visible range or filters.
  const logThreshold={copied:1,invested:1,cost:.01,time:1,tokens:1,pnl:1,roi:1};
  const logValue=(v,t)=>Math.sign(v)*Math.log1p(Math.abs(v)/t)/Math.LN10;
  const logInverse=(v,t)=>Math.sign(v)*t*Math.expm1(Math.abs(v)*Math.LN10);
  function logScale(values,ticks,start,end,metric,draw){
    const threshold=logThreshold[metric],nonnegative=!["pnl","roi"].includes(metric);
    const min=Math.min(...values),max=Math.max(...values);
    let low=logValue(min,threshold),high=logValue(max,threshold);
    const padding=low===high?Math.max(.16,Math.abs(low)*.065,["copied","tokens"].includes(metric)?Math.log10(2):0):.055*(high-low);
    low-=padding;high+=padding;
    if(nonnegative&&min>0)low=Math.max(0,low);
    const position=v=>start+(end-start)*(logValue(v,threshold)-low)/(high-low);
    const lower=logInverse(low,threshold),upper=logInverse(high,threshold);
    const candidates=new Map(),integral=metric==="copied"||metric==="tokens";
    const add=(v,rank=1)=>{
      v=+(v.toPrecision(12));if(!Number.isFinite(v)||v<lower-1e-10||v>upper+1e-10||
        nonnegative&&v<0||integral&&!Number.isInteger(v))return;
      candidates.set(v,Math.min(rank,candidates.get(v)??Infinity));
    };
    add(0,0);
    const cap=Math.max(Math.abs(lower),Math.abs(upper),threshold), exponent=Math.ceil(Math.log10(cap));
    for(let e=exponent-12;e<=exponent;e++)for(const k of [1,2,5])for(const sign of nonnegative?[1]:[-1,1])
      add(sign*k*10**e,k===1?1:2);
    // A narrow, isolated cluster needs ticks inside its actual range, not
    // several identical decade labels. Add dense, nice raw-unit candidates.
    const span=upper-lower,target=span/(ticks*2),unit=10**Math.floor(Math.log10(target));
    const step=Math.max(integral?1:0,([1,2,2.5,5,10].find(k=>k*unit>=target)||10)*unit);
    const first=Math.ceil(lower/step-1e-10),last=Math.floor(upper/step+1e-10);
    for(let i=first;i<=last&&i-first<100;i++)add(i*step,3);
    const chosen=[],gap=Math.abs(end-start)/(ticks+1);
    const list=[...candidates].map(([v,rank])=>({v,rank,p:position(v)}));
    const choose=c=>{chosen.push(c);list.splice(list.indexOf(c),1)};
    const zero=list.find(c=>c.v===0);
    if(zero)choose(zero);
    // If real observations cross zero, leave an explicit signed label on
    // each occupied side. Near-zero minor labels may use the shorter safe
    // text spacing rather than being swallowed by a whole decade budget.
    if(!nonnegative&&min<0&&max>=0){
      const neg=list.filter(c=>c.v<0&&(!zero||Math.abs(c.p-zero.p)>=19))
        .sort((a,b)=>a.rank-b.rank||a.v-b.v)[0];
      if(neg)choose(neg);
    }
    // Prefer zero and raw powers of ten, then intermediate nice values.
    // Farthest-space tie breaking prevents the near-zero candidates from
    // consuming the full tick budget on a large dynamic range.
    while(list.length&&chosen.length<ticks+1){
      const viable=list.filter(c=>chosen.every(q=>Math.abs(q.p-c.p)>=gap*.91));
      if(!viable.length)break;
      const distance=c=>Math.min(Math.abs(c.p-start),Math.abs(c.p-end),...chosen.map(q=>Math.abs(c.p-q.p)));
      viable.sort((a,b)=>a.rank-b.rank||distance(b)-distance(a)||a.v-b.v);
      choose(viable[0]);
    }
    if(chosen.length<2){
      // Exact sample endpoints are valid raw ticks even when the domain is
      // extremely flat. For a singleton use the rounded inverse-domain ends.
      for(const v of [min,max])if(!chosen.some(q=>Math.abs(q.p-position(v))<1e-8))chosen.push({v,p:position(v)});
      if(chosen.length<2){
        const v=integral?Math.ceil(upper):+(upper.toPrecision(3));
        if(position(v)<=Math.max(start,end)&&position(v)>=Math.min(start,end)&&v!==min)chosen.push({v,p:position(v)});
      }
    }
    for(const {v,p} of chosen.sort((a,b)=>a.v-b.v)){
      const digits=v===0?0:Math.max(0,Math.min(9,1-Math.floor(Math.log10(Math.abs(v)))));
      draw(p,metric==="tokens"?tokenTick(v):format(metric,v,digits),v===0,v);
    }
    return position;
  }
  function scale(values, ticks, start, end, metric, draw, mode="linear") {
    if(mode==="log")return logScale(values,ticks,start,end,metric,draw);
    const observedMin = Math.min(...values), observedMax = Math.max(...values);
    const nonnegative = ["copied", "invested", "cost", "time", "tokens"].includes(metric);
    let min = observedMin, max = observedMax;
    if (min === max) {
      const minimum = (metric === "copied" || metric === "tokens") ? 1 : metric === "cost" ? .01 : .1;
      const padding = Math.max(minimum, Math.abs(min) * .2);
      min -= padding;
      max += padding;
    }
    // An isolated cluster should fill the plot instead of being compressed
    // against zero. Retain the familiar zero baseline for nearby/crossing data.
    const span = max - min;
    if (min > 0 && min <= .35 * span) min = 0;
    if (!nonnegative && max < 0 && -max <= .35 * span) max = 0;
    if (nonnegative) min = Math.max(0, min);
    const target = (max - min) / ticks;
    const unit = 10 ** Math.floor(Math.log10(target));
    const multiple = [1, 2, 2.5, 5, 10].find(n => n * unit >= target) || 10;
    const step = metric === "copied" ? Math.max(1, Math.ceil(multiple * unit)) : multiple * unit;
    const first = Math.floor(min / step + 1e-9);
    const last = Math.max(first + 1, Math.ceil(max / step - 1e-9));
    let low = first * step, high = last * step;
    // Keep edge marks/labels clear without adding an entire empty tick.
    const margin = .15 * step;
    if (observedMin - low < margin && !(nonnegative && low === 0)) low -= margin;
    if (observedMax > high - margin) high += margin;
    if (nonnegative) {
      low = Math.max(0, low);
      if (observedMin === 0 && low === 0) {
        // Leave room for a real zero marker without showing negative ticks.
        const extent = Math.abs(end - start), edge = Math.min(14, extent * .08);
        low = -high * edge / (extent - edge);
      }
    }
    const position = value => start + (end - start) * (value - low) / (high - low);
    let digits = Math.max(0, -Math.floor(Math.log10(step)));
    if (Math.abs(step * 10 ** digits - Math.round(step * 10 ** digits)) > 1e-8) digits++;
    for (let i = first; i <= last; i++) {
      draw(position(i * step), metric === "tokens" ? tokenTick(i * step) : format(metric, i * step, digits), i === 0, i * step);
    }
    return position;
  }

  // Prefer a directly adjacent label; keep the text clear of points, ranges and other labels.
  function annotate(p, occupied, left, width, bottom, frontiers) {
    const {group, px, py, name, summary} = p;
    const label = shape(group, "g", {class:"point-label"});
    const title = shape(label, "text", {class: "name", y: 15}, name);
    const compact = width < 500;
    const values = compact ? null : shape(label, "text", {y: 32}, summary);
    const w = Math.max(title.getComputedTextLength(), values?.getComputedTextLength() || 0);
    const h = compact ? 21 : 38;
    const gap = compact ? 14 : 18;
    // The frontier slopes up and right. Try its two clear sides first.
    const positions = [[px - gap - w, py - h + 4], [px + gap, py - 4]];
    const clamp = x => Math.max(left, Math.min(x, width - w - 4));
    for (let offset = 0; offset <= 156; offset += 12) {
      for (const x of [px - gap - w - offset, px + gap + offset]) {
        positions.push([x, py - h / 2], [x, py - h + 4], [x, py - 4],
          [x, py - h - offset], [x, py + offset]);
      }
      for (const x of [px - w / 2, px - w, px, px - w - gap, px + gap].map(clamp)) {
        positions.push([x, py - h - gap - offset], [x, py + gap + offset]);
      }
    }
    for (const [x, y] of positions) {
      if (x < left || x + w > width - 1 || y < 0 || y + h > bottom + 8) continue;
      if (occupied.some(r => x < r.right && x + w > r.left && y < r.bottom && y + h > r.top)) continue;
      // Keep the dashed line legible between adjacent markers.
      if (frontiers.some(frontier => frontier.some((b, i) => {
        const a = frontier[i - 1];
        if (!a || a.px === b.px || b.px < x || a.px > x + w) return false;
        const lineY = u => a.py + (b.py - a.py) * (u - a.px) / (b.px - a.px);
        return lineY(Math.max(x, a.px)) >= y && lineY(Math.min(x + w, b.px)) <= y + h;
      }))) continue;
      occupied.push({left: x - 6, top: y - 6, right: x + w + 6, bottom: y + h + 6});
      label.setAttribute("transform", "translate(" + x + " " + y + ")");
      const hit = shape(label, "rect", {class: "hit", x: -3, y: -3, width: w + 6, height: h + 6});
      label.prepend(hit);
      const x2 = Math.max(x, Math.min(px, x + w)), y2 = Math.max(y, Math.min(py, y + h));
      if (Math.hypot(x2 - px, y2 - py) > gap + 4) {
        group.prepend(shape(group, "line", {class: "connector", x1: px, y1: py, x2, y2}));
      }
      return;
    }
    label.remove();
  }

  function onFrontier(point, candidates) {
    return !candidates.some(other =>
      other.task === point.task && other.protocol === point.protocol && other.a <= point.a && other.b >= point.b &&
      (other.a < point.a || other.b > point.b));
  }

  function render() {
    const x = axis("x"), y = axis("y");
    const xScale=figure.querySelector('input[name="x-scale"]:checked')?.value||"linear";
    const yScale=figure.querySelector('input[name="y-scale"]:checked')?.value||"linear";
    svg.dataset.xScale=xScale;svg.dataset.yScale=yScale;
    svg.dataset.xThreshold=logThreshold[x];svg.dataset.yThreshold=logThreshold[y];
    const scaleNote=figure.querySelector("#scale-note");
    if(scaleNote){
      const logAxes=[["X",x,xScale],["Y",y,yScale]].filter(a=>a[2]==="log");
      scaleNote.hidden=!logAxes.length;
      const units={copied:"copy",invested:"USD",cost:"US cent",time:"second",tokens:"token",pnl:"USD",roi:"percentage point"};
      scaleNote.textContent=logAxes.length?"Log uses symmetric log₁₀(1 + |value| ÷ threshold), preserving the sign and zero. Threshold: "+
        logAxes.map(([axis,key])=>axis+" "+logThreshold[key]+" "+units[key]).join("; ")+". Tick labels are original units; only spacing changes.":"";
    }
    const omitted = [];
    const unavailableRoi = [];
    const candidates = [];
    const focus = targets().find(p => p.group === document.activeElement);
    if (!pinned) clearDetails();
    points = [];
    references = [];
    baselineKey.replaceChildren();
    baselineKey.hidden = true;
    svg.replaceChildren();
    svg.setAttribute("aria-label", metric[y] + " ("+(yScale==="log"?"symmetric log":"linear")+") by " + metric[x] + " ("+(xScale==="log"?"symmetric log":"linear")+"). Select an agent to see its report.");
    // Main chart only: current 200-case ZeroShot and 500-case Modeling. Historical reports remain in the repository.
    for (const entry of runs) {
      const raw = entry.dataset, d = raw;
      if (raw.task === "Modeling" && raw.cases !== "500") continue;
      const {task, model, harness} = labels(entry);
      const protocol = d.protocol || "v9";
      const historical = false;
      const name = harness + " · " + model.replace(/^GPT-/, "");
      const n = number(raw.cases);
      const rate = usdRates.get(d.currency);
      const centsPerTask = value => value !== null && value >= 0 && n > 0 && rate !== undefined
        ? 100 * value * rate / n : null;
      const cost = centsPerTask(number(d.cost));
      const tokens = tokenMetrics(raw);
      const rep = representative(entry, task, model, harness, x, y);
      const a = rep ? rep.a : x === "cost" ? cost : x === "tokens" ? tokens.average : number(d[x]);
      const b = rep ? rep.b : number(d[y]);
      if (a === null || b === null || a < 0) {
        if (!excluded.task.has(task) && !excluded.model.has(model) && !excluded.harness.has(harness)) {
          if (y === "roi" && b === null && (rep || number(d.invested) === 0)) unavailableRoi.push(name);
          else omitted.push(name);
        }
        continue;
      }
      const low = centsPerTask(number(d.low)), high = centsPerTask(number(d.high));
      const range = !rep && x === "cost" && low !== null && high !== null && low >= 0 && low <= a && high >= a && high > low;
      const xlabel = x === "tokens" ? tokenPoint(a, rep ? rep.cacheRate : tokens.rate,!!rep) : rep ? meanText(x,a) : format(x, a);
      const summary = xlabel + " · " + signed(y,b) + (rep ? " · "+countText(rep) : "");
      candidates.push({entry, name, task, model, harness, protocol, historical, a, b, cost, low, high, range, summary, xlabel, ...rep});
    }
    points = candidates.filter(p => !excluded.task.has(p.task) && !excluded.model.has(p.model) && !excluded.harness.has(p.harness))
      .sort((u, v) => v.b - u.b);
    const visibleBaselines = baselineEntries
      .filter(entry => !excluded.task.has(taskFor(entry)))
      .map(entry => ({entry, task: taskFor(entry), b: number(entry.dataset[y]), cost: null}))
      .filter(p => p.b !== null);
    resetFilters.hidden = excluded.model.size === 0 && excluded.harness.size === 0;
    emptySelection.hidden = points.length > 0 || visibleBaselines.length > 0;
    emptySelection.textContent = candidates.length ? "No runs match these filters." : "No runs have both selected metrics.";
    const status = points.length ? "Showing " + points.length + " of " + candidates.filter(p=>!excluded.task.has(p.task)).length + " plottable model/Harness configurations, " + sum(points.map(p=>p.valid?.length||1)) + " observed run pairs." : visibleBaselines.length ? "Reference only; no qualified scored runs in this selection." : emptySelection.textContent;
    if (filterStatus.textContent !== status) filterStatus.textContent = status;
    const omissionNotes = [];
    if (omitted.length) omissionNotes.push("Missing comparable " + metric[x] + " or " + metric[y] + ": " + omitted.join(", ") + ".");
    if (unavailableRoi.length) omissionNotes.push("ROI N/A (no invested capital): " + unavailableRoi.join(", ") + ". View P&L to compare.");
    const partial = points.filter(p=>p.observed && p.valid.length!==p.observed.length);
    if (partial.length) omissionNotes.push("Undefined/missing paired metrics: "+partial.map(p=>p.name+" ("+countText(p)+")").join(", ")+". No imputation.");
    figure.querySelector("#omitted").textContent = omissionNotes.join(" ");
    if (repeatKey) {
      const spreadCount=points.filter(p=>p.observed).length;
      repeatKey.hidden=!spreadCount;
      repeatKey.querySelector(".repeat-note").textContent="Solid center = mean of valid paired runs; faint spokes = actual runs. Hover/focus/tap the center only. Chart frontier uses centers; original scorecards remain historical Core results. Repeats are descriptive, not a controlled variance estimate.";
    }
    figure.querySelector("#measure").textContent = captions[x] + (points.length ? " Hover or select a point for details." : "");
    const fx = figure.querySelector("#fx-note");
    if (fx) fx.hidden = x !== "cost" || !points.some(p => p.entry.dataset.currency === "CNY");
    taskNote.textContent = !excluded.task.has(taskKeys[0])
      ? "ZeroShot · 200 seed-42 cases. Current native Harbor results."
      : "Modeling · current 500 chronological cases; independent cohort, with only verified 500-case scores and their matching all-follow reference.";
    svg.classList.toggle("empty", !points.length && !visibleBaselines.length);
    const currentPoints = points.filter(p => !p.historical);
    figure.querySelector("#frontier-key").hidden = !currentPoints.length;
    if (!points.length && !visibleBaselines.length) {
      clearDetails();
      return;
    }

    const width = svg.clientWidth, height = svg.clientHeight;
    const left = yScale==="log"?50:43, right = width - 18, top = width < 500 ? 36 : 25, bottom = height - 35;
    // Keep actual observed endpoints inside the scale, but only the single
    // representative center per configuration can be ranked or clicked.
    const X = points.length ? scale(points.flatMap(p => p.observed ? p.valid.map(r=>r.a) : p.range ? [p.low,p.high] : [p.a]), width < 500 ? 4 : 6,
      left, right, x, (px, label, zero, raw) => {
        shape(svg, "line", {class: "guide", "data-axis":"x", "data-tick-value":raw, x1: px, x2: px, y1: top, y2: bottom});
        shape(svg, "text", {x: px, y: bottom + 24, "text-anchor": "middle"}, label);
      },xScale) : null;
    const Y = scale([...points.flatMap(p=>p.observed?p.valid.map(r=>r.b):[p.b]), ...visibleBaselines.map(p => p.b)], 6, bottom, top, y, (py, label, zero, raw) => {
      shape(svg, "line", {class: zero ? "zero" : "guide", "data-axis":"y", "data-tick-value":raw, x1: left, x2: right, y1: py, y2: py});
      shape(svg, "text", {x: left - 8, y: py + 4, "text-anchor": "end"}, label);
    },yScale);

    // A deterministic all-follow reference has no Agent cost or time.
    // Show its true y-coordinate only; it never becomes a ranked scatter point.
    for (const p of visibleBaselines) {
      const py = Y(p.b);
      shape(svg, "line", {class: "baseline-line", "data-task": p.task,
        x1: left, x2: right, y1: py, y2: py, "aria-hidden": "true"});
      const button = document.createElement("button");
      button.type = "button";
      button.className = "baseline-toggle";
      button.dataset.task = p.task;
      button.setAttribute("aria-controls", "point-details");
      button.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-expanded", "false");
      const label = p.task + " all-follow " + (p.b > 0 ? "+" : "") + format(y, p.b);
      button.textContent = label;
      button.setAttribute("aria-label", label + ", view reference details");
      button.addEventListener("click", () => {
        if (pinned && selected === p.entry) clearDetails();
        else {
          showDetails(p, true);
          closeButton.focus();
        }
      });
      baselineKey.append(button);
      Object.assign(p, {group: button, px: right - 10, py});
      references.push(p);
    }
    baselineKey.hidden = !references.length;

    const spreadLayer=shape(svg,"g",{class:"spread-layer","aria-hidden":"true"});
    for(const p of points) if(p.observed) drawSpread(spreadLayer,p,X,Y);
    const frontier = currentPoints.filter(p => onFrontier(p, currentPoints)).sort((a, b) => a.a - b.a);
    const frontierSet = new Set(frontier);
    // Old Modeling-200 points never define a current Pareto frontier.
    const condition = p => p.task + ":" + p.protocol;
    const frontiers = [...new Set(frontier.map(condition))].map(key => frontier.filter(p => condition(p) === key));
    for (const series of frontiers) {
      const coordinates = [...new Set(series.map(p => X(p.a) + "," + Y(p.b)))];
      if (coordinates.length > 1) {
        shape(svg, "polyline", {class: "frontier-line", "data-task": series[0].task, "data-protocol": series[0].protocol, points: coordinates.join(" "), "aria-hidden": "true"});
      }
    }

    const occupied = [];
    const radius = width < 500 ? 6 : 7.5;
    for (const p of points) {
      const group = shape(svg, "g", {class: "point", "data-task": p.task, "data-protocol": p.protocol, "data-ink": modelColor(p.model), "data-marker": harnessShape(p.harness), "data-repeat-id":p.repeatId||"", "data-valid-runs":p.valid?.length||1, "data-total-runs":p.observed?.length||1, role: "button", tabindex: "0", "aria-pressed": "false", "aria-expanded": "false", "aria-controls": "point-details",
        "aria-label": p.task + ": " + p.name + ", " + (p.observed?"mean "+countText(p)+", ":"") + metric[x] + " " + p.xlabel + ", " + metric[y] + " " + format(y, p.b) +
          (frontierSet.has(p) ? ", on the Pareto frontier." : "")});
      const px = X(p.a), py = Y(p.b);
      Object.assign(p, {group, px, py});
      if (p.range) shape(group, "line", {class: "interval", x1: X(p.low), x2: X(p.high), y1: py, y2: py});
      occupied.push({left: px - 14, right: px + 14, top: py - 14, bottom: py + 14});
      // Keep true coordinates. Where marks nearly coincide, nest a smaller
      // foreground symbol so both shapes and both detail targets survive.
      const distance = q => Math.hypot(X(q.a) - px, Y(q.b) - py);
      const neighbours = points.filter(q => q !== p);
      const spacing = Math.min(...neighbours.map(distance));
      const nested = spacing < 5;
      const outer = nested && !neighbours.some(q => q.group && distance(q) < 5);
      const dot = nested ? (outer ? 8.5 : 3.5) : Math.min(radius, spacing / 2);
      const hit = outer ? 17 : Math.min(17, Math.max(dot, spacing - dot));
      shape(group, "circle", {class: "hit", cx: px, cy: py, r: hit});
      if (frontierSet.has(p)) {
        shape(group, "circle", {class: "frontier-ring", cx: px, cy: py, r: nested ? 13.5 : dot + 5, "aria-hidden": "true"});
      }
      marker(group, harnessShape(p.harness), px, py, dot + 2, {class: "halo", "aria-hidden": "true"});
      marker(group, harnessShape(p.harness), px, py, dot, {class: "dot", "aria-hidden": "true"});
      group.addEventListener("pointerenter", e => {
        if (e.pointerType !== "touch" && !pinned) showDetails(p);
      });
      group.addEventListener("pointerleave", hoverEnd);
      group.addEventListener("focus", () => {
        if (!returningFocus && !pinned && !recentChartTouch()) showDetails(p);
      });
      group.addEventListener("blur", hoverEnd);
      group.addEventListener("click", event => {
        if (event.pointerType === "touch" || event.sourceCapabilities?.firesTouchEvents || recentChartTouch()) return;
        if (pinned && selected === p.entry) clearDetails();
        else showDetails(p, true);
      });
      group.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          if (pinned && selected === p.entry) clearDetails();
          else {
            showDetails(p, true);
            closeButton.focus({preventScroll: true});
          }
        }
      });
    }
    for (const p of frontier) annotate(p, occupied, left, width, bottom, frontiers);
    const current = targets().find(p => p.entry === selected);
    if (pinned && current) showDetails(current, true);
    else clearDetails();
    if (focus) targets().find(p => p.entry === focus.entry)?.group.focus({preventScroll: true});
  }

  function update() {
    try {
      render();
    } catch (error) {
      // The report links and full scores must survive a failed chart render.
      window.removeEventListener("resize", update);
      figure.hidden = true;
      section.classList.remove("enhanced");
      for (const run of runs) run.hidden = false;
      console.error("Leaderboard chart unavailable", error);
    }
  }

  if (!plot || !svg || !detail || !closeButton || !taskLegend || !taskNote || !baselineKey || !modelLegend || !harnessLegend ||
      !resetFilters || !filterStatus || !emptySelection || !runs.length) return;
  const series = runs.map(labels);
  initLegend(taskLegend, [...series.map(p => p.task), ...baselineEntries.map(taskFor)], "task");
  initLegend(modelLegend, series.map(p => p.model), "model");
  initLegend(harnessLegend, series.map(p => p.harness), "harness");
  resetFilters.addEventListener("click", () => {
    const disabled = [...modelLegend.querySelectorAll('.legend-toggle[aria-pressed="false"]'), ...harnessLegend.querySelectorAll('.legend-toggle[aria-pressed="false"]')];
    excluded.model.clear(); excluded.harness.clear();
    for (const button of disabled) button.setAttribute("aria-pressed", "true");
    disabled[0]?.focus({preventScroll: true});
    update();
  });
  popover.addEventListener("pointerenter", () => clearTimeout(hideTimer));
  popover.addEventListener("pointerleave", hoverEnd);
  closeButton.addEventListener("click", () => clearDetails(true));
  document.addEventListener("pointerdown", event => {
    if (selected && !popover.contains(event.target) &&
        !event.target.closest(".point, .series-legend, .axis-controls, .scale-controls, .baseline-key")) clearDetails();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && selected) clearDetails(popover.contains(document.activeElement));
  });
  figure.addEventListener("change", event => {
    // Selecting the token axis opens the requested resource-versus-profit view.
    // The user can still choose ROI afterwards using the existing Y controls.
    if (event.target.matches('input[name="x"][value="tokens"]'))
      figure.querySelector('input[name="y"][value="pnl"]').checked = true;
    update();
  });
  window.addEventListener("resize", update);
  section.classList.add("enhanced");
  figure.hidden = false;
  update();
})();
