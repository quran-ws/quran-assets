/**
 * A page border at any size, and a margin frame around its words, from the pieces in `slices/`.
 * No DOM is needed.
 *
 * The ornament never changes its shape: the side of a border is a whole number of repeats, both
 * directions use one scale, and what is left over stays blank around the border. A margin frame
 * grows by its bar, which is a run of straight lines. Equal layers of all pieces become one
 * shape, so no joint can show at any zoom.
 *
 * The same steps as `qa/frame/border.py` and `qa/frame/strip.py`, in the same order.
 * `tests/test_frame_js.py` holds the two versions together: change both or neither.
 */

const SPARE = 0.01; // a blank strip of 1 % of the short side costs as much as …
const SCALE = 0.06; // … a scale 6 % off the wanted one, or …
const LONGER = 0.2; // … a plaque 20 % longer than the printed one, or …
const SHORTER = 0.1; // … one 10 % shorter: a name has to fit in
const BAR_LENGTH = 10; // a stretch of straight lines that takes up a length is drawn this long, and stretched
const TOP = ["surah-name", "juz-name"];
const BOTTOM = ["page-number"];

const isPlaque = (link) => typeof link === "object";
const links = (value) => (typeof value === "number" ? Array(value).fill("edge") : value);
const step = (g, link) => (isPlaque(link) ? link.plaque : link === "edge" ? g.repeat : g.repeat_short);
const sideLength = (g, row) => row.reduce((sum, link) => sum + step(g, link), 2 * g.axis);
const outset = (g, row) => (row.some(isPlaque) ? Math.max(g.outset, g.plaque.outset) : g.outset);

/** Every plain side up to a length, the shorter edges in even places. */
function runs(g, longest) {
  const out = [];
  for (let short = 0; short < (g.repeat_short ? 4 : 1); short++) {
    for (let count = 0; ; count++) {
      const size = 2 * g.axis + count * g.repeat + short * (g.repeat_short ?? 0);
      if (size > longest && count + short >= 2) break;
      if (!(count + short) || (count % 2 && short % 2)) continue;
      const some = (name, n) => Array(n).fill(name);
      const row = count % 2
        ? [...some("edge-short", short / 2), ...some("edge", count), ...some("edge-short", short / 2)]
        : [...some("edge", count / 2), ...some("edge-short", short), ...some("edge", count / 2)];
      out.push([sideLength(g, row), row]);
    }
  }
  return out.sort((a, b) => a[0] - b[0] || a[1].length - b[1].length);
}

/** A side of an exact length with one plaque in its middle, or two at its ends: `[price, links]`. */
function withPlaques(g, length, count, wanted) {
  const room = length - 2 * g.axis;
  let best = [Infinity, null];
  for (const [, row] of [[0, []], ...runs(g, length)]) {
    const filled = row.reduce((sum, link) => sum + step(g, link), 0);
    const size = count === 2 ? (room - filled) / 2 : room - 2 * filled;
    if (size < g.plaque.least || (count === 2 && !row.length)) continue;
    const price = (Math.log(size / wanted) / (size > wanted ? LONGER : SHORTER)) ** 2;
    if (price < best[0]) {
      const plaque = { plaque: size };
      best = [price, count === 2 ? [plaque, ...row, plaque] : [...row, plaque, ...[...row].reverse()]];
    }
  }
  return best;
}

/** The counts and the scale that fill a box best. */
function fit(g, width, height, scale, top, bottom) {
  const short = Math.min(width, height);
  const row = links(g.printed.top);
  const wanted = scale ?? short / (sideLength(g, row) + 2 * g.outset);
  const plain = top && bottom ? [null] : runs(g, (1.4 * width) / wanted).map((run) => run[1]);
  const over = top ? outset(g, [{ plaque: 0 }]) : g.outset;
  const under = bottom ? outset(g, [{ plaque: 0 }]) : g.outset;
  const beside = 2 * g.outset;
  let best = [Infinity, null];
  for (const [upright, side] of runs(g, (1.4 * height) / wanted)) {
    for (const flat of plain) {
      const tall = upright + over + under;
      const size = flat ? Math.min(height / tall, width / (sideLength(g, flat) + beside)) : height / tall;
      const across = flat ? sideLength(g, flat) : width / size - beside;
      const spare = Math.max(width - size * (across + beside), height - size * tall) / short;
      let price = (spare / SPARE) ** 2 + (Math.log(size / wanted) / SCALE) ** 2;
      const rows = [[top, "name"], [bottom, "number"]].map(([count, holds]) => {
        if (!count) return flat;
        const [extra, found] = withPlaques(g, across, count, g.plaque[holds]);
        price += extra;
        return found;
      });
      if (price < best[0]) {
        best = [price, { top: rows[0], side, bottom: rows[1], scale: size, width: across, height: upright, over, under, beside: g.outset }];
      }
    }
  }
  if (!best[1]) throw new Error(`no border fits ${width} x ${height}`);
  return best[1];
}

/** A margin frame has a cap, a page border has a corner. */
const isMargin = (slices) => "cap" in slices.files;

/**
 * Where a frame and its free places go, in any unit. `slices` is the `slices` entry of a frame
 * in the catalog.
 *
 * Page frame: the border that fills a box of `width` x `height` best. `scale` is the wanted size
 * of one drawing unit; without it the band takes as much of the box as it takes of the printed
 * page. `labels` asks for places inside the border (`surah-name`, `juz-name`, `page-number`);
 * only a border with plaques has them, see `slices.plaque`.
 *
 * Margin frame: the smallest one that is at least `width` wide and `height` high and has room for
 * `words`, a `[width, height]`. Without `words` and `height` it has the length of the print.
 * `ends: 2` closes it with a second cap, `ends: 1` with a foot; without it, as in the print.
 */
export function layout(slices, options) {
  return isMargin(slices) ? aroundWords(slices, options) : aroundPage(slices, options);
}

function aroundWords(g, { width = 0, height, words, ends = g.printed.ends }) {
  const { half, top } = g.text;
  const bottom = ends === 2 ? top : g.text.bottom;
  const [across, down] = words ?? [0, 0];
  const scale = Math.max(width / g.width, across / (2 * half));
  if (!scale) throw new Error("a margin frame needs a width or words");
  const shortest = g.cap + (ends === 2 ? g.cap : g.foot);
  const wanted = height === undefined ? (words ? 0 : g.printed.length) : height / scale;
  const length = Math.max(shortest, wanted, top + down / scale + bottom);
  const x = (scale * g.width) / 2;
  const place = { role: "margin-mark", x: x - scale * half, y: scale * top, w: 2 * scale * half, h: scale * (length - top - bottom) };
  return { scale, x, y: 0, width: g.width, height: length, ends, bar: length - shortest, box: [scale * g.width, scale * length], slots: [place] };
}

function aroundPage(slices, { width, height, scale, labels = [] }) {
  if (labels.length && !slices.plaque) throw new Error("this border has no plaques for labels");
  const above = TOP.filter((role) => labels.includes(role));
  const below = BOTTOM.filter((role) => labels.includes(role));
  const border = fit(slices, width, height, scale, above.length, below.length);
  const s = border.scale;
  const x = (width - s * (border.width + 2 * border.beside)) / 2 + s * border.beside;
  const y = (height - s * (border.height + border.over + border.under)) / 2 + s * border.over;
  const box = (role, bx, by, w, h) => ({ role, x: x + s * bx, y: y + s * by, w: s * w, h: s * h });
  const inset = slices.inset;
  const slots = [box("text-area", inset, inset, border.width - 2 * inset, border.height - 2 * inset)];
  for (const [row, roles, upper] of [[border.top, above, true], [border.bottom, below, false]]) {
    let at = slices.axis;
    let i = 0;
    for (const link of row) {
      if (isPlaque(link)) {
        const [ends, y0, y1] = slices.plaque.text;
        slots.push(box(roles[i++], at + ends, upper ? y0 : border.height - y1, link.plaque - 2 * ends, y1 - y0));
      }
      at += step(slices, link);
    }
  }
  return { ...border, x, y, box: [width, height], slots };
}

// --- the pieces ------------------------------------------------------------------------------

const times = ([a, b, c, d, e, f], [g, h, i, j, k, l]) =>
  [a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * l + e, b * k + d * l + f];

/** `[piece, matrix]` for every piece of a margin frame: a second cap is the first one, turned over. */
function placedMargin(g, { ends, height, bar }) {
  const last = ends === 2 ? ["cap", [1, 0, 0, -1, 0, height]] : ["foot", [1, 0, 0, 1, 0, height - g.foot]];
  return [["cap", [1, 0, 0, 1, 0, 0]], ["bar", [1, 0, 0, bar / BAR_LENGTH, 0, g.cap]], last];
}

/** `[piece, matrix]` for every piece of the border. The second half of a side mirrors the first. */
function placed(g, border) {
  const { width: w, height: h } = border;
  const out = [[1, 0, 0, 1, 0, 0], [-1, 0, 0, 1, w, 0], [1, 0, 0, -1, 0, h], [-1, 0, 0, -1, w, h]].map((m) => ["corner", m]);
  const sides = [[border.top, [1, 0, 0, 1, 0, 0]], [border.bottom, [1, 0, 0, -1, 0, h]],
    [border.side, [0, 1, 1, 0, 0, 0]], [border.side, [0, 1, -1, 0, w, 0]]];
  for (const [row, side] of sides) {
    const put = (name, start, stretch) => out.push([name, times(side, [stretch, 0, 0, 1, start, 0])]);
    let at = g.axis;
    row.forEach((link, i) => {
      const size = step(g, link);
      const mirrored = 2 * i + 1 > row.length;
      if (isPlaque(link)) {
        put("plaque", at, 1);
        put("plaque", at + size, -1);
        put("plaque-bar", at + g.plaque.end, (size - 2 * g.plaque.end) / BAR_LENGTH);
      } else {
        put(link, mirrored ? at + size : at, mirrored ? -1 : 1);
      }
      at += size;
      if (i < row.length - 1) put("joint", at, 2 * (i + 1) > row.length ? -1 : 1);
    });
  }
  return out;
}

const TOKEN = /[Mlcz]|-?(?:\d+\.?\d*|\.\d+)/g;

/** Path data of a slice as `[segments, closed]`; a segment is 2 or 4 points. */
function read(data) {
  const out = [];
  let segments = [], at = [0, 0], start = at, command = "", numbers = [];
  const flush = (closed) => {
    if (closed && segments.length && (at[0] !== start[0] || at[1] !== start[1])) segments.push([at, start]);
    if (segments.length) out.push([segments, closed]);
    segments = [];
  };
  for (const token of data.match(TOKEN)) {
    if (/[a-z]/i.test(token)) {
      if (token === "z") flush(true);
      command = token;
      continue;
    }
    numbers.push(+token);
    if (numbers.length < (command === "c" ? 6 : 2)) continue;
    const points = [];
    for (let i = 0; i < numbers.length; i += 2) {
      points.push(command === "M" ? [numbers[i], numbers[i + 1]] : [numbers[i] + at[0], numbers[i + 1] + at[1]]);
    }
    numbers = [];
    if (command === "M") {
      flush(false);
      at = start = points[0];
    } else {
      segments.push([at, ...points]);
      at = points[points.length - 1];
    }
  }
  flush(false);
  return out;
}

const digits = (value, places = 2) => String(+value.toFixed(places)).replace(/^(-?)0\./, "$1.");

/** Path data under a matrix. A mirrored loop gets its old direction back, so overlaps stay filled. */
function moved(subpaths, [a, b, c, d, e, f], loops) {
  const map = ([x, y]) => [+(a * x + c * y + e).toFixed(2), +(b * x + d * y + f).toFixed(2)];
  const turned = loops && a * d - b * c < 0;
  let out = "";
  for (const [segments, closed] of subpaths) {
    let list = segments.map((s) => s.map(map));
    if (turned) list = list.map((s) => s.reverse()).reverse();
    let at = list[0][0];
    out += `M${digits(at[0])} ${digits(at[1])}`;
    let last = "";
    for (const [, ...points] of list) {
      const letter = points.length > 1 ? "c" : "l";
      const from = at;
      out += (letter === last ? " " : letter) +
        points.map((p) => `${digits(p[0] - from[0])} ${digits(p[1] - from[1])}`).join(" ");
      last = letter;
      at = points[points.length - 1];
    }
    if (closed) out += "z";
  }
  return out;
}

const attribute = (text, name) => text.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1];

/** The layers of a slice, bottom first. Reads the form that `qa/frame/pieces.py` writes. */
function layers(svg) {
  const gradients = {};
  for (const [, kind, head, stops] of svg.matchAll(/<(linear|radial)Gradient([^>]*)>(.*?)<\/\1Gradient>/gs)) {
    const value = (name) => +(attribute(head, name) ?? 0);
    const own = kind === "linear"
      ? [value("x2") - value("x1"), value("y2") - value("y1"), value("y1") - value("y2"), value("x2") - value("x1"), value("x1"), value("y1")]
      : [value("r"), 0, 0, value("r"), value("cx"), value("cy")];
    const extra = attribute(head, "gradientTransform")?.match(/-?[\d.]+/g).map(Number);
    gradients[attribute(head, "id")] = { kind, matrix: extra ? times(extra, own) : own, stops };
  }
  return [...svg.matchAll(/<g([^>]*data-layer[^>]*)>(.*?)<\/g>/gs)].map(([, head, body]) => ({
    order: +attribute(head, "data-layer"),
    part: attribute(head, "data-part"),
    head: head.replace(/\sdata-layer="[^"]*"/, ""),
    pen: attribute(head, "stroke-width"),
    paths: [...body.matchAll(/<path([^>]*)\/>/g)].map(([, text]) => ({
      gradient: gradients[attribute(text, "fill")?.slice(5, -1)],
      shape: read(attribute(text, "d")),
    })),
  }));
}

function gradient({ kind, matrix, stops }, under, id) {
  const m = times(under, matrix);
  const n = (value) => digits(value);
  let place;
  if (kind === "linear") place = `x1="${n(m[4])}" y1="${n(m[5])}" x2="${n(m[4] + m[0])}" y2="${n(m[5] + m[1])}"`;
  else if (Math.abs(Math.hypot(m[0], m[1]) - Math.hypot(m[2], m[3])) < 1e-3) place = `cx="${n(m[4])}" cy="${n(m[5])}" r="${n(Math.hypot(m[0], m[1]))}"`;
  else place = `cx="0" cy="0" r="1" gradientTransform="matrix(${m.map((v) => digits(v, 3)).join(" ")})"`;
  return `<${kind}Gradient id="${id}" gradientUnits="userSpaceOnUse" ${place}>${stops}</${kind}Gradient>`;
}

const INK = ' class="ink" data-part="ink" fill="currentColor"';

/** The layers of one piece as `mono` or `line` draws them: pen lines and solid shapes in one colour. */
function inOneColor(stack, solid) {
  return stack
    .filter((layer) => layer.pen || (solid.includes(layer.order) && !layer.paths[0].gradient))
    .map((layer) => (layer.pen
      ? { ...layer, head: layer.head.replace(/ stroke="[^"]*"/, ' stroke="currentColor"') }
      : { ...layer, order: -1, part: "ink", head: INK }));
}

let drawn = 0; // ids stay unique when several frames are inlined in one document

/**
 * The frame as SVG markup. `files` holds the text of every slice by name; the other options
 * are those of `layout`. The groups and classes are those of the finished file of the same
 * `variant` (`color`, `mono` or `line`), and `data-slot` is the first free place, so everything
 * written for the finished files works here too.
 */
export function markup(slices, files, { variant = "color", id = `qa-frame-${++drawn}`, ...options }) {
  const frame = layout(slices, options);
  const margin = isMargin(slices);
  const pieces = Object.fromEntries(Object.entries(files).map(([name, text]) => {
    const stack = layers(text);
    return [name, variant === "color" ? stack : inOneColor(stack, slices.solid[variant])];
  }));
  const stack = new Map();
  const defs = [];
  for (const [name, matrix] of (margin ? placedMargin : placed)(slices, frame)) {
    for (const layer of pieces[name]) {
      const key = `${String(layer.order + 1).padStart(4, "0")} ${layer.part}`;
      if (!stack.has(key)) stack.set(key, { head: layer.head, data: "", shades: "" });
      const joined = stack.get(key);
      for (const { gradient: paint, shape } of layer.paths) {
        const data = moved(shape, matrix, !layer.pen);
        if (paint) {
          defs.push(gradient(paint, matrix, `${id}-${defs.length + 1}`));
          joined.shades += `<path fill="url(#${id}-${defs.length})" d="${data}"/>`;
        } else {
          joined.data += data;
        }
      }
    }
  }
  const groups = [...stack.keys()].sort().map((key) => {
    const { head, data, shades } = stack.get(key);
    return `<g${head}>${data ? `<path d="${data}"/>` : ""}${shades}</g>`;
  });
  const n = (value) => digits(value, 4);
  const area = frame.slots[0];
  const slot = [area.x, area.y, area.w, area.h].map(n);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${frame.box.map(n).join(" ")}" ` +
    `data-asset="${margin ? "margin" : "page"}-frame" data-variant="${variant}" data-assembled-from="slices" data-slot="${slot.join(" ")}">` +
    (defs.length ? `<defs>${defs.join("")}</defs>` : "") +
    `<g class="slot" data-part="slot" fill="none"><path d="M${slot[0]} ${slot[1]}h${slot[2]}v${slot[3]}h${n(-area.w)}z"/></g>` +
    `<g transform="translate(${n(frame.x)} ${n(frame.y)}) scale(${digits(frame.scale, 6)})">${groups.join("")}</g></svg>`;
}
