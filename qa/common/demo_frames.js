/* The frames in the demo. `frame.js` runs above this in the same scope: layout(), markup().
   Data: FRAMES = { "page-frame": { style: { slices, files, viewBox, sheet } },
                    "margin-frame": { style: { slices, files, marks } }, marks: { print: { id: words } } },
         LABELS = the label outlines. */

const SHAPES = { print: "Printed page", phone: "Phone", tablet: "Tablet", laptop: "Laptop", wide: "Ultrawide" };
const SIZES = { phone: [393, 852], tablet: [1024, 1366], laptop: [1440, 900], wide: [2560, 1080] };
const ROLES = { "surah-name": "surah name", "juz-name": "juz", "page-number": "page number" };

const pick = (selector, root = document) => root.querySelector(selector);
const all = (selector, root = document) => [...root.querySelectorAll(selector)];

/** One label, or a row of them, as SVG: `height` is the size of one printed point. */
function row(labels, point, gap = 0) {
  let x = 0, markup = "";
  for (const label of labels) {
    markup += `<g transform="translate(${x} ${-label.baseline * point}) scale(${point})"><g class="ink" fill="currentColor">${label.art}</g></g>`;
    x += (label.advance ?? label.view_box[0]) * point + gap * point;
  }
  return { markup, width: x - gap * point };
}

/** The three labels of the demo page, set in the free places inside a border. */
function inPlaques(slots) {
  const texts = { "surah-name": [LABELS.surah.slice(0, 1), 13.6], "juz-name": [LABELS.juz, 13.6], "page-number": [LABELS.number, 7.7] };
  return slots.filter((slot) => texts[slot.role]).map((slot) => {
    const [labels, tall] = texts[slot.role];
    const natural = row(labels, 1);
    const point = Math.min((slot.role === "page-number" ? 0.42 : 0.5) * slot.h / tall, (0.92 * slot.w) / natural.width);
    const set = row(labels, point);
    const middle = slot.role === "page-number" ? tall / 2 : labels[0].baseline - labels[0].view_box[1] / 2;
    return `<g transform="translate(${slot.x + (slot.w - set.width) / 2} ${slot.y + slot.h / 2 + middle * point})">${set.markup}</g>`;
  }).join("");
}

const NUMBERS = { juz: 23, hizb: 45, thumn: 3 }; // the numbers that the demo writes in a mark

/** The words of a mark with their numbers, in the free place of its frame: half way down, and
    as far beside the axis as in the print, if there is room. */
function inMargin(mark, { x, y, w, h }) {
  const [width, height] = mark.view_box;
  const room = (w - width) / 2, beside = Math.max(-room, Math.min(room, mark.offset));
  const numbers = mark.numbers.map((slot) => {
    const digits = [...String(NUMBERS[slot.number])].map((digit) => LABELS.digits[digit]);
    const set = row(digits, slot.scale, slot.digit_spacing / slot.scale);
    return `<g transform="translate(${slot.center_x - set.width / 2} ${slot.baseline})">${set.markup}</g>`;
  });
  return `<g transform="translate(${x + room + beside} ${y + (h - height) / 2})">` +
    `<g class="ink" fill="currentColor">${mark.art}</g>${numbers.join("")}</g>`;
}

/* ---- one panel per frame: any variant, any shape or words, every label place on or off ---- */
for (const panel of all(".p-drawn")) {
  const margin = panel.dataset.asset === "margin-frame";
  const frame = FRAMES[panel.dataset.asset][panel.dataset.m];
  const state = { variant: "color", shape: "print", labels: [], colors: {} };
  const stage = pick(".drawn", panel);
  const chosen = () => FRAMES.marks[frame.marks][pick("[data-mark]", panel).value];
  /** What `layout` takes. One unit of a margin frame is a printed point, as in its words. */
  function wanted() {
    if (margin) {
      const { medallion: [width, height], view_box: words, ends } = chosen();
      return { width, height, words, ends };
    }
    const [, , w, h] = frame.viewBox;
    const [width, height] = state.shape === "print" ? [w * 10, h * 10] : SIZES[state.shape];
    return { width, height, labels: state.labels };
  }
  function draw() {
    const options = { ...wanted(), variant: state.variant };
    const { box: [width, height], slots } = layout(frame.slices, options);
    stage.innerHTML = markup(frame.slices, frame.files, options);
    const svg = stage.firstElementChild;
    for (const [part, color] of Object.entries(state.variant === "grey" ? {} : state.colors)) {
      for (const group of all(`g.${part}`, svg)) group.setAttribute(part === "line" ? "stroke" : "fill", color);
    }
    svg.insertAdjacentHTML("beforeend", `<g class="labels">${margin ? inMargin(chosen(), slots[0]) : inPlaques(slots)}</g>`);
    stage.style.maxWidth = `${Math.round(margin ? 4.6 * width : Math.min(860, 620 * (width / height)))}px`;
    stage.style.color = state.variant === "color" || state.variant === "grey" ? "" : pick("[data-one]", panel).value;
  }
  function choose(group, name, value) {
    for (const button of all("button", group)) button.classList.toggle("on", button.dataset[name] === value);
  }
  pick(".variants", panel).addEventListener("click", ({ target }) => {
    const variant = target.dataset.v;
    if (!variant) return;
    choose(target.parentElement, "v", variant);
    const print = variant === "orig";
    stage.hidden = print;
    if (pick(".v-orig", panel)) pick(".v-orig", panel).hidden = !print;
    pick(".shapes", panel).hidden = print;
    pick(".chips-color", panel).hidden = variant !== "color";
    pick(".chips-one", panel).hidden = variant !== "mono" && variant !== "line";
    if (!print) { state.variant = variant; draw(); }
  });
  pick(".shapes", panel).addEventListener("click", ({ target }) => {
    if (!target.dataset.shape) return;
    state.shape = target.dataset.shape;
    choose(target.parentElement, "shape", state.shape);
    draw();
  });
  pick("[data-mark]", panel)?.addEventListener("input", draw);
  for (const box of all("[data-label]", panel)) {
    box.addEventListener("change", () => {
      state.labels = all("[data-label]", panel).filter((b) => b.checked).map((b) => b.dataset.label);
      draw();
    });
  }
  for (const input of all(".chips-color input", panel)) {
    input.addEventListener("input", () => {
      state.colors[input.dataset.cls] = input.value;
      pick(".sw", input.parentElement).style.background = input.value;
      draw();
    });
  }
  pick(".reset", panel).addEventListener("click", () => {
    state.colors = {};
    for (const input of all(".chips-color input", panel)) {
      input.value = input.dataset.default;
      pick(".sw", input.parentElement).style.background = input.dataset.default;
    }
    draw();
  });
  pick("[data-one]", panel).addEventListener("input", draw);
  pick(".copy", panel).addEventListener("click", async ({ target }) => {
    const copy = stage.firstElementChild.cloneNode(true);
    all(".labels", copy).forEach((g) => g.remove());
    try {
      await navigator.clipboard.writeText(`<?xml version="1.0" encoding="UTF-8"?>\n${copy.outerHTML}`);
      target.textContent = "Copied";
    } catch {
      target.textContent = "The browser blocked the copy";
    }
    setTimeout(() => { target.textContent = "Copy SVG"; }, 1600);
  });
  draw();
}

/* ---- the live page ---- */

/**
 * A border around a text block of W x H with at least `gap` of air. Returns the SVG text, the
 * size of the border's box, where the text goes in it, and the size of one printed point.
 */
function frameAround(style, W, H, gap, labels) {
  const { slices, files, sheet, viewBox } = FRAMES["page-frame"][style];
  const wanted = labels.filter((role) => slices.plaque && ROLES[role]);
  const band = slices.inset + slices.outset;
  const across = viewBox[2] / viewBox[3] * sheet.height;            // the printed border in drawing units
  const scale = (Math.min(W, H) + 2 * gap) / (across - 2 * band);
  let width = W + 2 * gap + 2 * band * scale, height = H + 2 * gap + 2 * band * scale;
  // The layout keeps its shape when the box grows, so one step is enough to reach the text.
  const first = layout(slices, { width, height, scale, labels: wanted }).slots[0];
  const grow = Math.max((W + 2 * gap) / first.w, (H + 2 * gap) / first.h);
  width *= grow;
  height *= grow;
  const options = { width, height, scale: scale * grow, labels: wanted };
  const placed = layout(slices, options);
  const [area] = placed.slots;
  let svg = markup(slices, files, options);
  if (wanted.length) svg = svg.replace("</svg>", `<g class="labels">${inPlaques(placed.slots)}</g></svg>`);
  return { svg, width, height, x: area.x + (area.w - W) / 2, y: area.y + (area.h - H) / 2, placed, inside: wanted };
}
globalThis.qaFrameAround = frameAround;
globalThis.qaLabelRow = row;
