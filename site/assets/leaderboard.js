// Plot the published cohort only. Keep the table usable without JavaScript.
(() => {
  const section = document.querySelector("#current-ranking");
  const figure = section.querySelector("#comparison");
  const svg = figure.querySelector("svg");
  const x = figure.querySelector("#metric-x");
  const y = figure.querySelector("#metric-y");
  const legend = figure.querySelector("#comparison-values");
  const rows = [...section.querySelectorAll("tbody tr[data-arm]")];

  function number(text) {
    return text?.trim() && Number.isFinite(Number(text)) ? Number(text) : null;
  }

  function format(metric, value, digits = 2) {
    if (metric === "copied") return String(value);
    const sign = value < 0 ? "−" : "";
    const magnitude = Math.abs(value).toFixed(digits);
    return sign + (metric === "roi" ? magnitude + "%" : "$" + magnitude);
  }

  function shape(parent, tag, attrs, text = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  // Keep zero visible, including for an all-loss or a flat cohort.
  function scale(values, ticks, start, end, metric, draw) {
    const min = Math.min(0, ...values);
    const max = Math.max(0, ...values);
    const target = (max - min || 1) / ticks;
    const unit = 10 ** Math.floor(Math.log10(target));
    const multiple = [1, 2, 2.5, 5, 10].find(n => n * unit >= target) || 10;
    const step = metric === "copied" ? Math.ceil(multiple * unit) : multiple * unit;
    const first = Math.floor(min / step);
    const last = Math.ceil(max / step) || (min === 0 ? 1 : 0);
    const position = value => start + (end - start) * (value / step - first) / (last - first);
    const digits = Math.max(0, -Math.floor(Math.log10(step))) + (step / unit === 2.5 && step % 1 !== 0 ? 1 : 0);
    for (let i = first; i <= last; i++) {
      draw(position(i * step), format(metric, i * step, digits), i === 0);
    }
    return position;
  }

  function render() {
    const cost = x.value === "cost";
    const points = [];
    const skipped = [];
    svg.replaceChildren();
    legend.replaceChildren();
    const axes = x.selectedOptions[0].text + " vs. " + y.selectedOptions[0].text;
    svg.setAttribute("aria-label", axes);
    rows.forEach((row, i) => {
      const d = row.dataset;
      const label = row.querySelector("th").firstChild.textContent.trim();
      const a = number(d[x.value]), b = number(d[y.value]);
      if (a === null || b === null || a < 0 || (cost && d.currency !== "USD")) {
        skipped.push(label);
        return;
      }
      const low = number(d.low), high = number(d.high);
      const range = cost && low !== null && high !== null && low >= 0 && low <= a && high >= a && high > low;
      points.push({ label, a, b, low, high, range, hue: "hue-" + i % 6 });
    });
    figure.querySelector("#pricing").hidden = !cost;
    figure.querySelector("#omitted").textContent = skipped.length
      ? "Missing comparable values for these axes: " + skipped.join(", ") + "." : "";
    svg.classList.toggle("empty", !points.length);
    if (!points.length) return;

    const width = svg.clientWidth, height = svg.clientHeight;
    const left = 58, right = width - 22, top = 19, bottom = height - 34;
    const X = scale(points.map(p => p.range ? p.high : p.a), width < 500 ? 4 : 6,
      left, right, x.value, (px, label) => {
        shape(svg, "line", { class: "guide", x1: px, x2: px, y1: top, y2: bottom });
        shape(svg, "text", { x: px, y: bottom + 21, "text-anchor": "middle" }, label);
      });
    const Y = scale(points.map(p => p.b), 5, bottom, top, y.value, (py, label, zero) => {
      shape(svg, "line", { class: zero ? "zero" : "guide", x1: left, x2: right, y1: py, y2: py });
      shape(svg, "text", { x: left - 8, y: py + 4, "text-anchor": "end" }, label);
    });

    for (const p of points) {
      const group = shape(svg, "g", { class: p.hue });
      const px = X(p.a), py = Y(p.b);
      const values = format(x.value, p.a) + " · " + format(y.value, p.b);
      const range = p.range ? format("cost", p.low) + "–" + format("cost", p.high) : "";
      shape(group, "title", {}, [p.label, values, range].filter(Boolean).join(" · "));
      if (p.range) shape(group, "line", { class: "interval", x1: X(p.low), x2: X(p.high), y1: py, y2: py });
      shape(group, "circle", { cx: px, cy: py, r: 6 });
      const item = document.createElement("li");
      const name = document.createElement("b");
      name.textContent = p.label;
      name.className = p.hue;
      item.append(name, values);
      if (range) {
        const detail = document.createElement("span");
        detail.textContent = "Range: " + range;
        item.append(detail);
      }
      legend.append(item);
    }
  }

  figure.hidden = false;
  x.addEventListener("change", render);
  y.addEventListener("change", render);
  window.addEventListener("resize", render);
  render();
})();
