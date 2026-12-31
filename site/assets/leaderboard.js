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
  const trimButton = figure.querySelector("#trim-extremes");
  const sensitivityNote = figure.querySelector("#sensitivity-note");
  let trimActive = false;
  // The alternative holds the exclusion set fixed within each task. Never
  // divide actual run cost/time/reported tokens by the shorter sensitivity denominator.
  function values(entry) {
    const raw = entry.dataset;
    if (!trimActive) return raw;
    const d = {...raw};
    for (const name of ["cases", "copied", "invested", "pnl", "roi", "profitable", "loss", "flat"]) {
      if (raw["trim" + name[0].toUpperCase() + name.slice(1)] !== undefined)
        d[name] = raw["trim" + name[0].toUpperCase() + name.slice(1)];
    }
    return d;
  }
  const validTrim = entry => {
    const d = entry.dataset, n = d.task === "Modeling" ? 500 : 200;
    return Number(d.cases) === n && Number(d.trimCases) === n - 2 * Math.floor(n * .025)
      && ["trimCopied", "trimInvested", "trimPnl"].every(k => number(d[k]) !== null)
      && (number(d.trimRoi) !== null || (Number(d.trimInvested) === 0 && d.trimRoi === ""));
  };
  const trimReady = !!(trimButton && sensitivityNote && runs.length && baselineEntries.length === 2
    && [...runs, ...baselineEntries].every(validTrim));
  const metric = {copied: "Copies", invested: "Capital", cost: "estimated cost per task (US cents)", time: "Answer time per task (seconds)", tokens: "Reported tokens per task (input + output)", pnl: "P&L", roi: "ROI"};
  const captions = {
    copied: "Copies count the buys the agent chose to follow in the selected cohort.",
    invested: "Capital includes the first $1 and every additional buy in the replay.",
    cost: "Cost/task is an API estimate in US cents, not an invoice. The frontier uses base estimates.",
    time: "Seconds per answer: ZeroShot Agent time; Modeling live time only (fit excluded). Setup and verification are excluded.",
    tokens: "Reported input + output tokens per full scored case, including cached input once. Cache hit = cached / cache-metered input. Modeling includes fit + live; ZeroShot uses selected scored attempts. SDK aggregates and unmetered usage are not full provider metering."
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
  let repeats = [];
  let returningFocus = false;
  const targets = () => [...points, ...repeats, ...references];

  function clearDetails(restoreFocus = false) {
    const active = targets().find(p => p.entry === selected)?.group;
    clearTimeout(hideTimer);
    selected = null;
    pinned = false;
    popover.hidden = true;
    for (const {group} of targets()) {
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
    for (const {group, entry} of targets()) {
      group.setAttribute("aria-pressed", String(pin && entry === selected));
      group.setAttribute("aria-expanded", String(entry === selected));
    }
    const card = p.repeat ? repeatCard(p) : p.entry.cloneNode(true);
    if (trimActive && !p.repeat) {
      const d = values(p.entry);
      const metricValues = {
        "Realized P&L": ["pnl", number(d.pnl)], "ROI": ["roi", number(d.roi)],
        "Copies": ["copied", number(d.copied)], "Capital": ["invested", number(d.invested)]
      };
      for (const row of card.querySelectorAll("dl > div")) {
        const key = row.querySelector("dt")?.textContent.trim(), value = row.querySelector("dd");
        if (!value) continue;
        if (key === "Profit / loss / flat") {
          value.textContent = [d.profitable, d.loss, d.flat].join(" / ");
        } else if (metricValues[key]) {
          const [kind, v] = metricValues[key];
          value.textContent = v === null ? "N/A" : kind === "copied"
            ? v + " (" + (100 * v / Number(d.cases)).toFixed(1).replace(/\.0$/, "") + "%)"
            : ((kind === "pnl" || kind === "roi") && v > 0 ? "+" : "") + format(kind, v);
          if (kind === "pnl" || kind === "roi") {
            row.classList.toggle("positive", v !== null && v > 0);
            row.classList.toggle("negative", v !== null && v < 0);
          }
        }
      }
      const note = document.createElement("p");
      note.className = "time-explainer";
      note.textContent = "Sensitivity · " + d.cases + "/" + p.entry.dataset.cases +
        " cases. " + (p.entry.dataset.arm ? "Cost, time and reported tokens retain the full measured run. " : "") +
        "Linked report contains the official full-cohort result.";
      card.querySelector("dl")?.after(note);
    }
    if (p.entry.dataset.currency === "CNY" && p.cost !== null) {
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

  // All averages use the official scored denominator, even in sensitivity mode.
  // A missing meter is unknown, never a synthetic zero. Cached tokens are part
  // of input, not a third token quantity.
  function tokenMetrics(raw) {
    const n = number(raw.cases), input = number(raw.tokenInput), output = number(raw.tokenOutput);
    const cached = number(raw.tokenCached), metered = number(raw.tokenCacheMetered);
    const average = n > 0 && input !== null && output !== null && input >= 0 && output >= 0 &&
      input + output > 0 ? (input + output) / n : null;
    const rate = average !== null && cached !== null && metered !== null &&
      metered > 0 && metered <= input && cached >= 0 && cached <= metered ? 100 * cached / metered : null;
    return {average, rate};
  }

  function tokenPoint(value, rate) {
    return format("tokens", value) + " (" + (rate === null ? "cache unknown" : rate.toFixed(2) + "% cache") + ")";
  }

  const mean = values => values.reduce((sum, v) => sum + v, 0) / values.length;
  const sum = values => values.reduce((total, v) => total + v, 0);
  const reportLink = file => "https://github.com/realTaki/memebench/blob/main/" + file;
  const signed = (kind, value) => ((kind === "pnl" || kind === "roi") && value > 0 ? "+" : "") + format(kind, value);
  const meanText = (kind, value) => kind === "copied" ? value.toFixed(1).replace(/\.0$/, "") : signed(kind, value);

  // Explicit registered triplets are a separate descriptive overlay: never
  // use the earlier ranked point, exclusions, or ablations to fill missing R's.
  function repeatGroups(x, y) {
    const groups = [], unavailable = [];
    for (const entry of repeatEntries) {
      const {model, harness, condition, repeatGroup} = entry.dataset, task = taskFor(entry);
      if (excluded.task.has(task) || excluded.model.has(model) || excluded.harness.has(harness)) continue;
      const name = harness + " · " + model.replace(/^GPT-/, "");
      if (trimActive) continue;  // No matched tail-trim receipt for all these triplets.
      const observed = [...entry.querySelectorAll("[data-repeat]")].map(row => {
        const d = row.dataset, tokens = tokenMetrics(d);
        const a = x === "tokens" ? tokens.average : number(d[x]), b = number(d[y]);
        return {a, b, tokens, raw: d};
      });
      if (observed.length < 2 || observed.some(r => r.a === null || r.b === null || r.a < 0 || r.tokens.average === null)) {
        unavailable.push(name);
        continue;
      }
      const a = mean(observed.map(r => r.a)), b = mean(observed.map(r => r.b));
      const cacheRate = observed.every(r => r.tokens.rate !== null)
        ? 100 * sum(observed.map(r => number(r.raw.tokenCached))) / sum(observed.map(r => number(r.raw.tokenCacheMetered))) : null;
      groups.push({entry, repeat: true, id: repeatGroup, name, task, model, harness, condition, observed, a, b, cacheRate, x, y, cost: null});
    }
    return {groups, unavailable};
  }

  function repeatCard(p) {
    const card = document.createElement("article");
    const append = (parent, tag, text, cls = "") => {
      const el = document.createElement(tag);
      el.textContent = text;
      if (cls) el.className = cls;
      parent.append(el);
      return el;
    };
    append(card, "h3", p.name);
    append(card, "p", p.condition + " · " + p.task + " · Medium · n=" + p.observed.length);
    const avgTokens = mean(p.observed.map(r => r.tokens.average));
    const avgPnl = mean(p.observed.map(r => number(r.raw.pnl)));
    append(card, "p", "Mean: " + tokenPoint(avgTokens, p.cacheRate) + " · " + signed("pnl", avgPnl), "repeat-summary");
    if (p.x !== "tokens" || p.y !== "pnl")
      append(card, "p", "Selected axes mean: " + meanText(p.x, p.a) + " · " + meanText(p.y, p.b));
    const list = append(card, "ul", "", "repeat-details");
    for (const r of p.observed) {
      const li = append(list, "li", "");
      const line = append(li, "p", "", "repeat-row");
      const link = append(line, "a", r.raw.repeat);
      link.href = reportLink(r.raw.source);
      append(line, "span", tokenPoint(r.tokens.average, r.tokens.rate));
      append(line, "strong", signed("pnl", number(r.raw.pnl)));
      if (p.x !== "tokens" || p.y !== "pnl")
        append(li, "p", meanText(p.x, r.a) + " · " + meanText(p.y, r.b), "repeat-other");
    }
    append(card, "p", "Equal-run means on each axis; mean cache percentage pools the reported cache-metered input. Ticks are actual pairs, connected in run order, not a trend or confidence interval.");
    const scope = p.observed[0].raw.tokenScope === "sdk-turn" ? "Native SDK turn aggregates; individual requests unobserved." : "Native terminal token counts.";
    append(card, "p", scope + " " + (p.task === taskKeys[1] ? "Fit + live tokens." : "Selected scored-attempt tokens.") + " Earlier ranked run excluded.", "time-explainer");
    const summary = append(card, "a", "Verified Q4 cohort");
    summary.href = reportLink(p.entry.dataset.summary);
    return card;
  }

  function drawRepeat(p, X, Y) {
    const px = X(p.a), py = Y(p.b);
    const samples = p.observed.map(r => ({x: X(r.a), y: Y(r.b), label: r.raw.repeat}));
    const group = shape(svg, "g", {class: "repeat-point", "data-repeat-id": p.id, "data-task": p.task,
      "data-ink": modelColor(p.model), "data-marker": harnessShape(p.harness), role: "button", tabindex: "0",
      "aria-pressed": "false", "aria-expanded": "false", "aria-controls": "point-details",
      "aria-label": p.task + ": " + p.name + ", " + p.condition + ", n=" + samples.length +
        " observed pairs, mean " + metric[p.x] + " " + (p.x === "tokens" ? tokenPoint(p.a, p.cacheRate) : meanText(p.x, p.a)) +
        ", " + metric[p.y] + " " + meanText(p.y, p.b) + ", not ranked. Select for individual repeat values."});
    Object.assign(p, {group, px, py, samples});
    const coords = samples.map(r => r.x + "," + r.y).join(" ");
    shape(group, "polyline", {class: "repeat-hit-path", points: coords, "aria-hidden": "true"});
    shape(group, "polyline", {class: "repeat-path", points: coords, "aria-hidden": "true"});
    for (let i = 0; i < samples.length; i++) {
      const s = samples[i], before = samples[Math.max(0, i-1)], after = samples[Math.min(samples.length-1, i+1)];
      let dx = after.x-before.x, dy = after.y-before.y;
      if (Math.hypot(dx, dy) < 1e-9 && i > 0) { dx = s.x-before.x; dy = s.y-before.y; }
      if (Math.hypot(dx, dy) < 1e-9) { dx = 1; dy = 0; }
      const len = Math.hypot(dx, dy), tx = -dy*4/len, ty = dx*4/len;
      shape(group, "line", {class: "repeat-tick", "data-repeat": s.label, "data-px": s.x, "data-py": s.y,
        x1: s.x-tx, y1: s.y-ty, x2: s.x+tx, y2: s.y+ty, "aria-hidden": "true"});
    }
    shape(group, "circle", {class: "repeat-hit-mean", cx: px, cy: py, r: 11, "aria-hidden": "true"});
    marker(group, harnessShape(p.harness), px, py, 6, {class: "repeat-mean", "aria-hidden": "true"});
    group.addEventListener("pointerenter", event => {
      if (event.pointerType !== "touch" && !pinned) showDetails(p);
    });
    group.addEventListener("pointerleave", hoverEnd);
    group.addEventListener("focus", () => {
      if (!returningFocus && !pinned) showDetails(p);
    });
    group.addEventListener("blur", hoverEnd);
    group.addEventListener("click", () => {
      if (pinned && selected === p.entry) clearDetails();
      else showDetails(p, true);
    });
    group.addEventListener("keydown", event => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      if (pinned && selected === p.entry) clearDetails();
      else {
        showDetails(p, true);
        closeButton.focus({preventScroll: true});
      }
    });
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
  function scale(values, ticks, start, end, metric, draw) {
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
      draw(position(i * step), metric === "tokens" ? tokenTick(i * step) : format(metric, i * step, digits), i === 0);
    }
    return position;
  }

  // Prefer a directly adjacent label; keep the text clear of points, ranges and other labels.
  function annotate(p, occupied, left, width, bottom, frontiers) {
    const {group, px, py, name, summary} = p;
    const label = shape(group, "g", {});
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
    const omitted = [];
    const unavailableRoi = [];
    const candidates = [];
    const focus = targets().find(p => p.group === document.activeElement);
    if (!pinned) clearDetails();
    points = [];
    references = [];
    repeats = [];
    baselineKey.replaceChildren();
    baselineKey.hidden = true;
    svg.replaceChildren();
    svg.setAttribute("aria-label", metric[y] + " by " + metric[x] + ". Select an agent to see its report.");
    // Main chart only: current 200-case ZeroShot and 500-case Modeling. Historical reports remain in the repository.
    for (const entry of runs) {
      const raw = entry.dataset, d = values(entry);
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
      const a = x === "cost" ? cost : x === "tokens" ? tokens.average : number(d[x]);
      const b = number(d[y]);
      if (a === null || b === null || a < 0) {
        if (!excluded.task.has(task) && !excluded.model.has(model) && !excluded.harness.has(harness)) {
          if (y === "roi" && b === null && number(d.invested) === 0) unavailableRoi.push(name);
          else omitted.push(name);
        }
        continue;
      }
      const low = centsPerTask(number(d.low)), high = centsPerTask(number(d.high));
      const range = x === "cost" && low !== null && high !== null && low >= 0 && low <= a && high >= a && high > low;
      const xlabel = x === "tokens" ? tokenPoint(a, tokens.rate) : format(x, a);
      const summary = xlabel + " · " + (b > 0 ? "+" : "") + format(y, b);
      candidates.push({entry, name, task, model, harness, protocol, historical, a, b, cost, low, high, range, summary, xlabel});
    }
    points = candidates.filter(p => !excluded.task.has(p.task) && !excluded.model.has(p.model) && !excluded.harness.has(p.harness))
      .sort((u, v) => v.b - u.b);
    const {groups: repeatGroupsVisible, unavailable: repeatUnavailable} = repeatGroups(x, y);
    repeats = repeatGroupsVisible;
    const visibleBaselines = baselineEntries
      .filter(entry => !excluded.task.has(taskFor(entry)))
      .map(entry => ({entry, task: taskFor(entry), b: number(values(entry)[y]), cost: null}))
      .filter(p => p.b !== null);
    resetFilters.hidden = excluded.model.size === 0 && excluded.harness.size === 0;
    emptySelection.hidden = points.length > 0 || repeats.length > 0 || visibleBaselines.length > 0;
    emptySelection.textContent = candidates.length ? "No runs match these filters." : "No runs have both selected metrics.";
    const status = (points.length ? "Showing " + points.length + " of " + candidates.filter(p=>!excluded.task.has(p.task)).length + " ranked runs in this cohort." : visibleBaselines.length ? "Reference only; no ranked runs in this selection." : emptySelection.textContent) + (repeats.length ? " " + repeats.length + " separate repeat cohorts." : "");
    if (filterStatus.textContent !== status) filterStatus.textContent = status;
    const omissionNotes = [];
    if (trimReady) {
      const n = excluded.task.has(taskKeys[0]) ? 500 : 200, each = Math.floor(n * .025), retained = n - each * 2;
      trimButton.setAttribute("aria-pressed", String(trimActive));
      sensitivityNote.hidden = !trimActive;
      sensitivityNote.textContent = trimActive
        ? "Sensitivity only · " + retained + "/" + n + " cases; same " + each +
          " highest and " + each + " lowest all-follow P&L cases excluded for every arm. Cost, time and tokens retain full-run denominators."
        : "";
    }
    if (omitted.length) omissionNotes.push("Missing comparable " + metric[x] + " or " + metric[y] + ": " + omitted.join(", ") + ".");
    if (unavailableRoi.length) omissionNotes.push("ROI N/A (no invested capital): " + unavailableRoi.join(", ") + ". View P&L to compare.");
    figure.querySelector("#omitted").textContent = omissionNotes.join(" ");
    if (repeatKey) {
      repeatKey.hidden = !repeatEntries.length;
      repeatKey.querySelector(".repeat-note").textContent = trimActive
        ? "Repeat overlay hidden for tail-trim sensitivity: no comparable trim receipt for every cohort."
        : (repeats.length ? repeats.length + " separate Q4 cohorts shown; " : "No qualified repeat cohort in this selection; ") +
          "hollow symbol = mean; ticks = observed run pairs. Hover, focus or tap to inspect. Unranked; no trend or confidence interval." +
          (repeatUnavailable.length ? " Missing selected-axis data: " + repeatUnavailable.join(", ") + "." : "");
    }
    figure.querySelector("#measure").textContent = captions[x] + (points.length ? " Hover or select a point for details." : "");
    const fx = figure.querySelector("#fx-note");
    if (fx) fx.hidden = x !== "cost" || !points.some(p => p.entry.dataset.currency === "CNY");
    taskNote.textContent = !excluded.task.has(taskKeys[0])
      ? (trimActive ? "ZeroShot · seed-42 cohort." : "ZeroShot · 200 seed-42 cases. Current native Harbor results.")
      : (trimActive ? "Modeling · seed-42 chronological cohort." : "Modeling · current 500 chronological cases; independent cohort, with only verified 500-case scores and their matching all-follow reference.");
    svg.classList.toggle("empty", !points.length && !repeats.length && !visibleBaselines.length);
    const currentPoints = points.filter(p => !p.historical);
    figure.querySelector("#frontier-key").hidden = !currentPoints.length;
    if (!points.length && !repeats.length && !visibleBaselines.length) {
      clearDetails();
      return;
    }

    const width = svg.clientWidth, height = svg.clientHeight;
    const left = 43, right = width - 18, top = width < 500 ? 36 : 25, bottom = height - 35;
    // Include the actual visible paired repeat coordinates in the scale, never a fabricated range endpoint.
    const X = points.length || repeats.length ? scale([...points.flatMap(p => p.range ? [p.low, p.high] : [p.a]), ...repeats.flatMap(p => p.observed.map(r => r.a))], width < 500 ? 4 : 6,
      left, right, x, (px, label) => {
        shape(svg, "line", {class: "guide", x1: px, x2: px, y1: top, y2: bottom});
        shape(svg, "text", {x: px, y: bottom + 24, "text-anchor": "middle"}, label);
      }) : null;
    const Y = scale([...points.map(p => p.b), ...visibleBaselines.map(p => p.b), ...repeats.flatMap(p => p.observed.map(r => r.b))], 6, bottom, top, y, (py, label, zero) => {
      shape(svg, "line", {class: zero ? "zero" : "guide", x1: left, x2: right, y1: py, y2: py});
      shape(svg, "text", {x: left - 8, y: py + 4, "text-anchor": "end"}, label);
    });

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
      const label = (trimActive ? p.task.replace(/\d+$/, values(p.entry).cases) : p.task) + " all-follow " + (p.b > 0 ? "+" : "") + format(y, p.b);
      button.textContent = label;
      button.setAttribute("aria-label", label + (trimActive ? ", sensitivity " + values(p.entry).cases + " retained cases" : "") + ", view reference details");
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

    // Draw below ranked markers so existing single-run click targets stay above the range paths.
    for (const p of repeats) drawRepeat(p, X, Y);
    // Ranked labels retain their existing placement priority over secondary spreads.
    const occupied = [];
    const radius = width < 500 ? 6 : 7.5;
    for (const p of points) {
      const group = shape(svg, "g", {class: "point", "data-task": p.task, "data-protocol": p.protocol, "data-ink": modelColor(p.model), "data-marker": harnessShape(p.harness), role: "button", tabindex: "0", "aria-pressed": "false", "aria-expanded": "false", "aria-controls": "point-details",
        "aria-label": p.task + ": " + p.name + ", " + metric[x] + " " + p.xlabel + ", " + metric[y] + " " + format(y, p.b) +
          (trimActive ? ", sensitivity " + values(p.entry).cases + " retained cases" : "") + (frontierSet.has(p) ? ", on the Pareto frontier." : "")});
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
      group.addEventListener("click", () => {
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
  if (trimReady) {
    trimButton.hidden = false;
    trimButton.addEventListener("click", () => {
      trimActive = !trimActive;
      update();
    });
  }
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
        !event.target.closest(".point, .repeat-point, .series-legend, .axis-controls, .baseline-key")) clearDetails();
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
