// Enhance the static, ordered case plots. Coordinates are in each SVG's viewBox.
document.querySelectorAll(".case-plots").forEach(root => {
  const controls = root.querySelector(".case-controls");
  const input = controls.querySelector("input");
  const summary = controls.querySelector("output");
  const plots = Array.from(root.querySelectorAll(".waffle"), panel => ({
    name: panel.querySelector("b").textContent,
    svg: panel.querySelector("svg"),
    cursor: panel.querySelector(".cursor"),
    copied: new Set(Array.from(panel.querySelectorAll("[data-case]"), dot => Number(dot.dataset.case)))
  }));
  const shortcuts = controls.querySelectorAll("button");
  const columns = 20, rows = 10, pitch = 12;

  function select(n) {
    if (!Number.isInteger(n) || n < 1 || n > columns * rows) return;
    const x = ((n - 1) % columns + .5) * pitch;
    const y = (Math.floor((n - 1) / columns) + .5) * pitch;
    for (const plot of plots) {
      plot.cursor.setAttribute("transform", `translate(${x} ${y})`);
    }
    for (const button of shortcuts) {
      button.setAttribute("aria-pressed", String(Number(button.value) === n));
    }
    const names = plots.filter(plot => plot.copied.has(n)).map(plot => plot.name);
    input.value = n;
    summary.value = names.length ? names.join(" + ") : "All skipped";
  }

  for (const { svg } of plots) {
    function inspect(event) {
      // Use the rendered SVG transform rather than rounded CSS pixel widths.
      const transform = svg.getScreenCTM();
      if (!transform) return;
      const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
      const col = Math.floor(p.x / pitch), row = Math.floor(p.y / pitch);
      if (col < 0 || col >= columns || row < 0 || row >= rows) return;
      select(row * columns + col + 1);
    }
    svg.addEventListener("click", inspect);
    svg.addEventListener("pointermove", event => {
      if (event.pointerType === "mouse") inspect(event);
    });
  }
  input.addEventListener("input", () => {
    if (input.validity.valid) select(input.valueAsNumber);
  });
  input.addEventListener("change", () => {
    if (!input.validity.valid) select(Number(input.defaultValue));
  });
  for (const button of shortcuts) button.addEventListener("click", () => select(Number(button.value)));
  controls.hidden = false;
  select(Number(input.defaultValue));
});
