// Inspect the same case across the three ordered grids without a permanent readout.
document.querySelectorAll(".case-plots").forEach(root => {
  const grid = root.querySelector(".series-grid");
  const tip = document.createElement("output");
  tip.className = "case-tip";
  tip.hidden = true;
  grid.append(tip);
  const plots = Array.from(grid.querySelectorAll(".waffle:not([data-pending])"), panel => ({
    name: panel.querySelector("b").textContent,
    svg: panel.querySelector("svg"),
    cursor: panel.querySelector(".cursor"),
    copied: new Set(Array.from(panel.querySelectorAll("[data-case]"), dot => Number(dot.dataset.case)))
  }));
  if (!plots.length) { tip.remove(); return; }
  const columns = Number(root.dataset.columns || 20), rows = Number(root.dataset.rows || 10), pitch = 12;
  let current = 1;

  function clear() {
    tip.hidden = true;
    for (const plot of plots) plot.cursor.removeAttribute("transform");
  }

  function select(svg, n) {
    const transform = svg.getScreenCTM();
    if (!transform || n < 1 || n > columns * rows) return;
    current = n;
    const x = ((n - 1) % columns + .5) * pitch;
    const y = (Math.floor((n - 1) / columns) + .5) * pitch;
    const aligned = root.dataset.matched !== "false" ? plots : plots.filter(plot => plot.svg === svg);
    for (const plot of aligned) plot.cursor.setAttribute("transform", `translate(${x} ${y})`);

    const names = aligned.filter(plot => plot.copied.has(n)).map(plot => plot.name);
    // The restored cursor addresses display-only synthetic positions derived
    // from joint aggregate counts, never actual case ordinals.
    const count = Array.from({length:columns*rows},(_,i)=>i+1).filter(k=>aligned.every(plot=>plot.copied.has(k)===plot.copied.has(n))).length;
    tip.value = `${names.join(" + ") || "All skipped"} · ${count} / ${columns*rows}`;
    tip.hidden = false;
    const point = new DOMPoint(x, y).matrixTransform(transform);
    const bounds = grid.getBoundingClientRect();
    const left = Math.min(point.x - bounds.left - tip.offsetWidth / 2, bounds.width - tip.offsetWidth);
    tip.style.left = Math.max(0, left) + "px";
    tip.style.top = point.y - bounds.top + (point.y < tip.offsetHeight + 16 ? 14 : -tip.offsetHeight - 14) + "px";
  }

  for (const { svg } of plots) {
    function inspect(event) {
      // Use the rendered SVG transform rather than rounded CSS pixel widths.
      const transform = svg.getScreenCTM();
      if (!transform) return;
      const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
      const col = Math.floor(p.x / pitch), row = Math.floor(p.y / pitch);
      if (col < 0 || col >= columns || row < 0 || row >= rows) return;
      select(svg, row * columns + col + 1);
    }
    svg.addEventListener("click", inspect);
    svg.addEventListener("pointermove", event => {
      if (event.pointerType === "mouse") inspect(event);
    });
    svg.addEventListener("pointerleave", event => {
      if (event.pointerType === "mouse") clear();
    });
    svg.tabIndex = 0;
    svg.addEventListener("focus", () => {
      if (svg.matches(":focus-visible")) select(svg, current);
    });
    svg.addEventListener("blur", clear);
    svg.addEventListener("keydown", event => {
      if (event.key === "Escape") return clear();
      const next = { ArrowLeft: current - 1, ArrowRight: current + 1,
        ArrowUp: current - columns, ArrowDown: current + columns, Home: 1, End: columns * rows };
      if (!Object.hasOwn(next, event.key)) return;
      event.preventDefault();
      select(svg, next[event.key]);
    });
  }
  document.addEventListener("pointerdown", event => {
    if (!grid.contains(event.target)) clear();
  });
  window.addEventListener("resize", clear);
});
