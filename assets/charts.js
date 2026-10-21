/* Charts for the site. Plain SVG, no libraries. Colors come from CSS custom
   properties so light/dark switching needs no re-render. */
(function () {
  "use strict";
  var D = window.SITE_DATA;
  if (!D) return;
  var NS = "http://www.w3.org/2000/svg";

  function el(tag, attrs, parent) {
    var n = document.createElementNS(NS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function text(parent, x, y, str, attrs) {
    var t = el("text", Object.assign({ x: x, y: y, "font-size": 12, style: "fill:var(--axis-text)" }, attrs || {}), parent);
    t.textContent = str;
    return t;
  }
  function money(v) { return "$" + v.toFixed(2); }
  function yearly(v) { return "$" + Math.round(v * 2080).toLocaleString("en-US") + "/yr"; }
  function pctStr(n, of) { return Math.round((100 * n) / of) + "%"; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function fixTitle(t) { return t.replace(/^It /, "IT "); }

  /* rounded-end bar: radius r on the data end(s) only */
  function barPath(x, y, w, h, r, ends) {
    r = Math.min(r, w / 2, h / 2);
    var tl = ends.indexOf("tl") > -1 ? r : 0, tr = ends.indexOf("tr") > -1 ? r : 0;
    var br = ends.indexOf("br") > -1 ? r : 0, bl = ends.indexOf("bl") > -1 ? r : 0;
    return "M" + (x + tl) + "," + y + "H" + (x + w - tr) + (tr ? "A" + tr + "," + tr + " 0 0 1 " + (x + w) + "," + (y + tr) : "") +
      "V" + (y + h - br) + (br ? "A" + br + "," + br + " 0 0 1 " + (x + w - br) + "," + (y + h) : "") +
      "H" + (x + bl) + (bl ? "A" + bl + "," + bl + " 0 0 1 " + x + "," + (y + h - bl) : "") +
      "V" + (y + tl) + (tl ? "A" + tl + "," + tl + " 0 0 1 " + (x + tl) + "," + y : "") + "Z";
  }

  /* tooltip shared by every mark in one plot; works with mouse, touch and keyboard focus */
  function bindTip(plot, mark, html) {
    var tip = plot.querySelector(".tip");
    if (!tip) { tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("aria-hidden", "true"); plot.appendChild(tip); }
    function place(ev) {
      var pr = plot.getBoundingClientRect(), x, y;
      if (ev && ev.clientX != null && ev.type !== "focus") { x = ev.clientX - pr.left; y = ev.clientY - pr.top; }
      else { var mr = mark.getBoundingClientRect(); x = mr.left - pr.left + mr.width / 2; y = mr.top - pr.top; }
      var tw = tip.offsetWidth, th = tip.offsetHeight, left = x + 14;
      if (left + tw > pr.width) left = x - tw - 14;
      if (left < 0) left = Math.max(0, Math.min(pr.width - tw, x - tw / 2));
      var top = y - th - 12;
      if (top < -8) top = y + 18;
      tip.style.left = left + "px"; tip.style.top = top + "px";
    }
    function show(ev) { tip.innerHTML = html; tip.classList.add("on"); place(ev); }
    function hide() { tip.classList.remove("on"); }
    mark.setAttribute("tabindex", "0");
    mark.setAttribute("role", "img");
    mark.setAttribute("aria-label", html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim());
    mark.style.outline = "none";
    mark.addEventListener("pointerenter", show);
    mark.addEventListener("pointermove", place);
    mark.addEventListener("pointerleave", hide);
    mark.addEventListener("focus", show);
    mark.addEventListener("blur", hide);
  }

  function niceTicks(max, target) {
    var steps = [1, 2, 2.5, 5, 10, 20, 25, 50, 100], raw = max / (target || 4), step = steps[steps.length - 1];
    for (var i = 0; i < steps.length; i++) if (steps[i] >= raw) { step = steps[i]; break; }
    var ticks = [];
    for (var v = 0; v <= max + step * 0.999; v += step) ticks.push(v);
    return ticks;
  }

  function onResize(plot, draw) {
    var last = 0;
    function run() { var w = plot.clientWidth; if (w && w !== last) { last = w; draw(w); } }
    if (window.ResizeObserver) new ResizeObserver(run).observe(plot); else window.addEventListener("resize", run);
    run();
  }

  function table(targetId, head, rows) {
    var host = document.getElementById(targetId);
    if (!host) return;
    var h = "<table class='data'><thead><tr>" + head.map(function (c, i) { return "<th" + (i ? " class='r'" : "") + ">" + c + "</th>"; }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (r) { h += "<tr>" + r.map(function (c, i) { return "<td" + (i ? " class='r'" : "") + ">" + esc(c) + "</td>"; }).join("") + "</tr>"; });
    host.innerHTML = h + "</tbody></table>";
  }

  /* ---------- 1. filings per fiscal quarter (single-series columns) ---------- */
  (function () {
    var plot = document.getElementById("chart-quarters");
    if (!plot) return;
    var data = D.by_quarter.map(function (q) { return { fy: q[0].slice(0, 6), q: q[0].slice(7), v: q[1] }; });
    var months = { Q1: "Oct–Dec", Q2: "Jan–Mar", Q3: "Apr–Jun", Q4: "Jul–Sep" };
    var maxV = Math.max.apply(null, data.map(function (d) { return d.v; }));
    onResize(plot, function (W) {
      plot.querySelectorAll("svg").forEach(function (s) { s.remove(); });
      var H = 250, m = { l: 34, r: 6, t: 18, b: 46 }, iw = W - m.l - m.r, ih = H - m.t - m.b;
      var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "group", "aria-label": "Approved H-1B filings naming the State of Michigan, by fiscal quarter" });
      plot.insertBefore(svg, plot.firstChild);
      var ticks = niceTicks(maxV, 4), top = ticks[ticks.length - 1], y = function (v) { return m.t + ih - (v / top) * ih; };
      ticks.forEach(function (t) {
        el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), "stroke-width": 1, style: "stroke:" + (t ? "var(--grid)" : "var(--baseline)") }, svg);
        text(svg, m.l - 6, y(t) + 4, t, { "text-anchor": "end", class: "num" });
      });
      var band = iw / data.length, bw = Math.min(24, band * 0.62);
      data.forEach(function (d, i) {
        var cx = m.l + band * i + band / 2, h = (d.v / top) * ih;
        el("path", { d: barPath(cx - bw / 2, y(d.v), bw, h, 4, "tl tr"), style: "fill:var(--series-1)" }, svg);
        text(svg, cx, H - m.b + 16, d.q, { "text-anchor": "middle" });
        if (d.v === maxV) text(svg, cx, y(d.v) - 6, d.v, { "text-anchor": "middle", style: "fill:var(--ink-2)", "font-weight": 600 });
        var hit = el("rect", { x: cx - band / 2, y: m.t, width: band, height: ih, fill: "transparent" }, svg);
        bindTip(plot, hit, "<b>" + d.fy + " " + d.q + "</b><span class='k'>" + months[d.q] + " " + (d.q === "Q1" ? +d.fy.slice(2) - 1 : d.fy.slice(2)) + "</span><br>" + d.v + " approved filings");
      });
      ["FY2024", "FY2025", "FY2026"].forEach(function (fy) {
        var idx = data.map(function (d, i) { return d.fy === fy ? i : -1; }).filter(function (i) { return i > -1; });
        if (!idx.length) return;
        var x0 = m.l + band * idx[0], x1 = m.l + band * (idx[idx.length - 1] + 1);
        el("line", { x1: x0 + 4, x2: x1 - 4, y1: H - m.b + 24, y2: H - m.b + 24, "stroke-width": 1, style: "stroke:var(--baseline)" }, svg);
        text(svg, (x0 + x1) / 2, H - m.b + 40, fy + (fy === "FY2026" ? " (through June)" : ""), { "text-anchor": "middle", style: "fill:var(--ink-2)" });
      });
    });
    table("table-quarters", ["Fiscal quarter", "Approved filings"], data.map(function (d) { return [d.fy + " " + d.q + " (" + months[d.q] + ")", d.v]; }));
  })();

  /* ---------- 2. H-1B wages vs State civil service pay (range bars) ---------- */
  (function () {
    var plot = document.getElementById("chart-wages");
    if (!plot) return;
    var sp = D.som_pay, w = D.wage_hourly;
    var rows = [
      { c: "var(--series-1)", label: "State IT Programmer/Analyst P11", lo: sp["Info Tech Programmer/Analyst P11 (experienced)"][0], hi: sp["Info Tech Programmer/Analyst P11 (experienced)"][1], kind: "State pay range, min–max" },
      { c: "var(--series-1)", label: "State IT Programmer/Analyst 12", lo: sp["Info Tech Programmer/Analyst 12 (advanced)"][0], hi: sp["Info Tech Programmer/Analyst 12 (advanced)"][1], kind: "State pay range, min–max" },
      { c: "var(--series-1)", label: "State IT Specialist 15", lo: sp["Info Tech Specialist 15"][0], hi: sp["Info Tech Specialist 15"][1], kind: "State pay range, min–max" },
      { c: "var(--series-2)", label: "H-1B contractors at the State", lo: w.p25, hi: w.p75, mid: w.median, kind: "Middle half of filed wages" }
    ];
    onResize(plot, function (W) {
      plot.querySelectorAll("svg").forEach(function (s) { s.remove(); });
      var narrow = W < 560, rowH = narrow ? 66 : 52, m = { l: 8, r: 14, t: 6, b: 28 }, H = m.t + rows.length * rowH + m.b, iw = W - m.l - m.r;
      var lo = 20, hi = 65, x = function (v) { return m.l + ((v - lo) / (hi - lo)) * iw; };
      var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "group", "aria-label": "Hourly pay ranges: State IT classifications compared with H-1B contractor wages" });
      plot.insertBefore(svg, plot.firstChild);
      for (var t = 20; t <= 60; t += 10) {
        el("line", { x1: x(t), x2: x(t), y1: m.t, y2: H - m.b + 4, "stroke-width": 1, style: "stroke:var(--grid)" }, svg);
        text(svg, x(t), H - 8, "$" + t, { "text-anchor": "middle", class: "num" });
      }
      rows.forEach(function (r, i) {
        var y0 = m.t + i * rowH;
        var lab = text(svg, m.l, y0 + 16, r.label, { style: "fill:var(--ink)", "font-size": 13, "font-weight": 600 });
        var tsp = el("tspan", narrow ? { x: m.l, dy: 16, style: "fill:var(--ink-2)", "font-weight": 400 } : { style: "fill:var(--ink-2)", "font-weight": 400 }, lab);
        tsp.textContent = (narrow ? "" : "  ") + money(r.lo) + "–" + money(r.hi) + (r.mid ? " · median " + money(r.mid) : "");
        var by = y0 + (narrow ? 40 : 26), bh = 12;
        el("path", { d: barPath(x(r.lo), by, x(r.hi) - x(r.lo), bh, 4, "tl tr br bl"), style: "fill:" + r.c }, svg);
        if (r.mid) el("circle", { cx: x(r.mid), cy: by + bh / 2, r: 6, style: "fill:var(--ink);stroke:var(--surface)", "stroke-width": 2 }, svg);
        var hit = el("rect", { x: m.l, y: y0, width: iw, height: rowH, fill: "transparent" }, svg);
        bindTip(plot, hit, "<b>" + r.label + "</b><span class='k'>" + r.kind + "</span><br>" + money(r.lo) + " – " + money(r.hi) + "/hr<br><span class='k'>" + yearly(r.lo) + " – " + yearly(r.hi) + "</span>" + (r.mid ? "<br>Median " + money(r.mid) + " (" + yearly(r.mid) + ")" : ""));
      });
    });
    table("table-wages", ["Group", "Low ($/hr)", "High ($/hr)", "Median ($/hr)"], rows.map(function (r) { return [r.label + " (" + r.kind.toLowerCase() + ")", r.lo.toFixed(2), r.hi.toFixed(2), r.mid ? r.mid.toFixed(2) : "—"]; }));
  })();

  /* ---------- 3. wage level mix (100% stacked bar, ordinal blue) ---------- */
  (function () {
    var plot = document.getElementById("chart-levels");
    if (!plot) return;
    var L = D.wage_levels, total = 0;
    var lv = [
      { k: "I", name: "Level I", desc: "entry (about the 17th percentile of local pay)" },
      { k: "II", name: "Level II", desc: "qualified (about the 34th percentile)" },
      { k: "III", name: "Level III", desc: "experienced (about the median)" },
      { k: "IV", name: "Level IV", desc: "fully competent (about the 67th percentile)" }
    ];
    lv.forEach(function (d, i) { d.n = L[d.k] || 0; d.c = "var(--ord-" + (i + 1) + ")"; d.ink = "var(--ord-ink-" + (i + 1) + ")"; total += d.n; });
    var leg = document.getElementById("legend-levels");
    if (leg) leg.innerHTML = lv.map(function (d) { return "<li><span class='sw' style='background:" + d.c + "'></span>" + d.name + " · " + d.n + " (" + pctStr(d.n, total) + ")</li>"; }).join("");
    onResize(plot, function (W) {
      plot.querySelectorAll("svg").forEach(function (s) { s.remove(); });
      var H = 40, bh = 24, gap = 2, iw = W - gap * (lv.length - 1);
      var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "group", "aria-label": "Share of filings at each federal wage level" });
      plot.insertBefore(svg, plot.firstChild);
      var xx = 0;
      lv.forEach(function (d, i) {
        var w = (d.n / total) * iw, ends = (i === 0 ? "tl bl " : "") + (i === lv.length - 1 ? "tr br" : "");
        el("path", { d: barPath(xx, 8, Math.max(w, 1), bh, 4, ends), style: "fill:" + d.c }, svg);
        var label = pctStr(d.n, total);
        if (w > label.length * 8 + 16) text(svg, xx + w / 2, 8 + bh / 2 + 4, label, { "text-anchor": "middle", style: "fill:" + d.ink, "font-weight": 600 });
        var hit = el("rect", { x: xx, y: 0, width: Math.max(w, 6), height: H, fill: "transparent" }, svg);
        bindTip(plot, hit, "<b>" + d.name + "</b><span class='k'>" + d.desc + "</span><br>" + d.n + " of " + total + " filings (" + label + ")");
        xx += w + gap;
      });
    });
    table("table-levels", ["Wage level", "Filings", "Share"], lv.map(function (d) { return [d.name + " — " + d.desc, d.n, pctStr(d.n, total)]; }));
  })();

  /* ---------- 4. worker wage vs the State's max vendor rate (dumbbell) ---------- */
  (function () {
    var plot = document.getElementById("chart-spread");
    if (!plot) return;
    var rows = D.rate_card_matches.by_title.filter(function (r) { return r.n >= 3; });
    onResize(plot, function (W) {
      plot.querySelectorAll("svg").forEach(function (s) { s.remove(); });
      var narrow = W < 560, rowH = narrow ? 60 : 46, m = { l: 8, r: 14, t: 4, b: 28 }, H = m.t + rows.length * rowH + m.b, iw = W - m.l - m.r;
      var top = 120, x = function (v) { return m.l + (v / top) * iw; };
      var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "group", "aria-label": "Median H-1B wage compared with the State's maximum vendor bill rate, by job title" });
      plot.insertBefore(svg, plot.firstChild);
      for (var t = 0; t <= top; t += 20) {
        el("line", { x1: x(t), x2: x(t), y1: m.t, y2: H - m.b + 4, "stroke-width": 1, style: "stroke:" + (t ? "var(--grid)" : "var(--baseline)") }, svg);
        text(svg, x(t), H - 8, "$" + t, { "text-anchor": t ? "middle" : "start", class: "num" });
      }
      rows.forEach(function (r, i) {
        var y0 = m.t + i * rowH, cy = y0 + (narrow ? 46 : 32), title = fixTitle(r.title);
        var lab = text(svg, m.l, y0 + 15, title, { style: "fill:var(--ink)", "font-size": 13, "font-weight": 600 });
        var tsp = el("tspan", narrow ? { x: m.l, dy: 16, style: "fill:var(--ink-2)", "font-weight": 400 } : { style: "fill:var(--ink-2)", "font-weight": 400 }, lab);
        tsp.textContent = (narrow ? "" : "  ") + r.n + " filings · worker gets " + Math.round((100 * r.median_wage) / r.nte) + "% of max";
        el("line", { x1: x(r.median_wage), x2: x(r.nte), y1: cy, y2: cy, "stroke-width": 2, "stroke-linecap": "round", style: "stroke:var(--baseline)" }, svg);
        el("circle", { cx: x(r.median_wage), cy: cy, r: 6, "stroke-width": 2, style: "fill:var(--series-2);stroke:var(--surface)" }, svg);
        el("circle", { cx: x(r.nte), cy: cy, r: 6, "stroke-width": 2, style: "fill:var(--series-3);stroke:var(--surface)" }, svg);
        var hit = el("rect", { x: m.l, y: y0, width: iw, height: rowH, fill: "transparent" }, svg);
        bindTip(plot, hit, "<b>" + title + "</b>" + r.n + " filings<br><span class='k'>Median H-1B wage</span> " + money(r.median_wage) + "/hr<br><span class='k'>State's max rate to vendor</span> " + money(r.nte) + "/hr<br><span class='k'>Difference</span> " + money(r.nte - r.median_wage) + "/hr");
      });
    });
    table("table-spread", ["Rate-card job title", "Filings", "Median H-1B wage", "State max rate", "Worker share"],
      rows.map(function (r) { return [fixTitle(r.title), r.n, money(r.median_wage), money(r.nte), Math.round((100 * r.median_wage) / r.nte) + "%"]; }));
  })();

  /* ---------- 5. HTML bar lists ---------- */
  function barList(id, pairs, unit) {
    var host = document.getElementById(id);
    if (!host) return;
    var max = Math.max.apply(null, pairs.map(function (p) { return p[1]; }));
    host.innerHTML = pairs.map(function (p) {
      return "<li><div class='row'><span>" + esc(p[0]) + "</span><span class='v'>" + p[1] + (unit || "") + "</span></div>" +
        "<div class='track' aria-hidden='true'><div class='bar' style='width:" + (100 * p[1] / max).toFixed(1) + "%'></div></div></li>";
    }).join("");
  }
  barList("bars-agencies", D.agencies);
  barList("bars-firms", D.top_employers.slice(0, 10));
  barList("bars-occupations", D.occupations.slice(0, 6));
})();

/* ---------- page utilities ---------- */
(function () {
  "use strict";
  var root = document.documentElement, btn = document.getElementById("theme-btn");
  var modes = ["auto", "light", "dark"], labels = { auto: "Theme: auto", light: "Theme: light", dark: "Theme: dark" };
  function apply(m) {
    if (m === "auto") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", m);
    if (btn) btn.textContent = labels[m];
  }
  var cur = "auto";
  try { cur = localStorage.getItem("theme") || "auto"; } catch (e) { /* storage unavailable */ }
  apply(cur);
  if (btn) btn.addEventListener("click", function () {
    cur = modes[(modes.indexOf(cur) + 1) % modes.length];
    apply(cur);
    try { localStorage.setItem("theme", cur); } catch (e) { /* storage unavailable */ }
  });

  document.querySelectorAll("[data-copy]").forEach(function (b) {
    b.addEventListener("click", function () {
      var src = document.getElementById(b.getAttribute("data-copy"));
      var txt = src ? src.innerText : "";
      function done() { var o = b.textContent; b.textContent = "Copied"; setTimeout(function () { b.textContent = o; }, 1600); }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, fallback); else fallback();
      function fallback() {
        var r = document.createRange(); r.selectNodeContents(src);
        var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
        try { document.execCommand("copy"); done(); } catch (e) { /* user can copy the selected text */ }
      }
    });
  });
})();
