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
const MID = { top: "mid", side: "mid-side", bottom: "mid-bottom" };
// `axis_side` and `repeat_side`: a print whose upright sides have a spacing of their own
const step = (g, link, upright) =>
  isPlaque(link) ? link.plaque : g.run ? g.run.steps[link] : g.lengths?.[link] ?? (link === "edge" ? (upright && g.repeat_side) || g.repeat : g.repeat_short);
const start = (g, row, upright) => (g.run ? (row.includes(MID.side) ? g.run.axis_side : g.axis) : (upright && g.axis_side) || g.axis);
const sideLength = (g, row, upright) => row.reduce((sum, link) => sum + step(g, link, upright), 2 * start(g, row, upright));
const outset = (g, row) => (row.some(isPlaque) ? Math.max(g.outset, g.plaque.outset) : g.outset);

/** Every plain side up to a length, the shorter edges in even places. */
function runs(g, longest, upright) {
  const out = [];
  for (let short = 0; short < (g.repeat_short ? 4 : 1); short++) {
    for (let count = 0; ; count++) {
      const size = 2 * start(g, [], upright) + count * step(g, "edge", upright) + short * (g.repeat_short ?? 0);
      if (size > longest && count + short >= 2) break;
      if (!(count + short) || (count % 2 && short % 2)) continue;
      const some = (name, n) => Array(n).fill(name);
      const row = count % 2
        ? [...some("edge-short", short / 2), ...some("edge", count), ...some("edge-short", short / 2)]
        : [...some("edge", count / 2), ...some("edge-short", short), ...some("edge", count / 2)];
      out.push([sideLength(g, row, upright), row]);
    }
  }
  return out.sort((a, b) => a[0] - b[0] || a[1].length - b[1].length);
}

/** The sides of a drawing with a `run`: the print's units, some left out, or the spare one repeated. */
function variants(g, which, longest) {
  if (!g.run) return runs(g, longest, which === "side");
  if (which === "bottom" && !g.run.bottom) which = "top";
  const units = g.run[which], mid = MID[which], spare = g.run.spare[which];
  const full = (half) => [...half, mid, ...[...half].reverse()];
  const halves = [[...units]];
  for (const unit of g.run.drop[which]) {
    // one entry drops one unit, the outermost of that name
    const half = [...halves.at(-1)];
    half.splice(half.lastIndexOf(unit), 1);
    halves.push(half);
  }
  const after = g.run.after?.[which];
  const at = after ? units.indexOf(after) + 1 : units.indexOf(spare);
  for (let more = 1; ; more++) {
    const half = [...units.slice(0, at), ...Array(more).fill(spare), ...units.slice(at)];
    halves.push(half);
    if (sideLength(g, full(half)) > longest) break;
  }
  const out = halves.map((half) => [sideLength(g, full(half)), full(half)]);
  const even = g.run.even?.[which];
  if (even) {
    for (const half of halves) {
      const row = [...half, even, spare, ...[...half].reverse()];
      out.push([sideLength(g, row), row]);
    }
  }
  return out.sort((a, b) => a[0] - b[0] || a[1].length - b[1].length);
}

/** The bottom side that goes with a top side: the same, unless the `run` has units of its own for it. */
function bottomRow(g, top) {
  if (!g.run?.bottom) return top;
  const length = sideLength(g, top);
  return variants(g, "bottom", length + 1).find(([other]) => Math.abs(other - length) < 0.5)[1];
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
  const plain = top && bottom ? [null] : variants(g, "top", (1.4 * width) / wanted).map((run) => run[1]);
  const over = top ? outset(g, [{ plaque: 0 }]) : g.outset;
  const under = bottom ? outset(g, [{ plaque: 0 }]) : g.outset;
  const beside = 2 * g.outset;
  const stands = (row) => Math.max(0, ...row.map((link) => g.run.over?.[link] ?? 0)); // a run: what its cartouches add
  let best = [Infinity, null];
  for (const [upright, side] of variants(g, "side", (1.4 * height) / wanted)) {
    for (const flat of plain) {
      const above = g.run ? stands(flat) : over;
      const below = g.run ? stands(flat) : under;
      const tall = upright + above + below;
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
        if (flat && !bottom) rows[1] = bottomRow(g, flat);
        best = [price, { top: rows[0], side, bottom: rows[1], scale: size, width: across, height: upright, over: above, under: below, beside: g.outset }];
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
 * `ring: true` gives the oval between two caps, at its printed length, where a print has one
 * (`slices.files.ring`, or `slices.files.oval` for an oval in one piece).
 */
export function layout(slices, options) {
  return isMargin(slices) ? aroundWords(slices, options) : aroundPage(slices, options);
}

function aroundWords(g, { width = 0, height, words, ends = g.printed.ends, ring = false }) {
  if (ring) return aroundOval(g, width, words);
  const { half } = g.text;
  const top = ends === 2 ? g.text.end ?? g.text.top : g.text.top;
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

/** The oval keeps its printed length; only the scale grows with the words. */
function aroundOval(g, width, words) {
  if (!("ring" in g.files) && !("oval" in g.files)) throw new Error("this margin frame has no oval");
  const { half, height } = g.text.ring;
  const [across, down] = words ?? [0, 0];
  const scale = Math.max(width / g.width, across / (2 * half), down / height);
  if (!scale) throw new Error("a margin frame needs a width or words");
  const length = g.printed.two;
  const x = (scale * g.width) / 2;
  const place = { role: "margin-mark", x: x - scale * half, y: (scale * (length - height)) / 2, w: 2 * scale * half, h: scale * height };
  return { scale, x, y: 0, width: g.width, height: length, ends: 2, ring: true, bar: 0, box: [scale * g.width, scale * length], slots: [place] };
}

function aroundPage(slices, { width, height, scale, labels = [] }) {
  if (labels.length && !slices.plaque && !slices.run?.text) throw new Error("this border has no plaques for labels");
  const above = TOP.filter((role) => labels.includes(role));
  const below = BOTTOM.filter((role) => labels.includes(role));
  const border = fit(slices, width, height, scale, slices.run ? 0 : above.length, slices.run ? 0 : below.length);
  const s = border.scale;
  const x = (width - s * (border.width + 2 * border.beside)) / 2 + s * border.beside;
  const y = (height - s * (border.height + border.over + border.under)) / 2 + s * border.over;
  const box = (role, bx, by, w, h) => ({ role, x: x + s * bx, y: y + s * by, w: s * w, h: s * h });
  const inset = slices.inset;
  const slots = [box("text-area", inset, inset, border.width - 2 * inset, border.height - 2 * inset)];
  for (const [row, roles, upper] of [[border.top, above, true], [border.bottom, below, false]]) {
    let at = slices.axis;
    let i = 0;
    let n = 0;
    const named = upper ? ["surah-name", "juz-name"] : ["page-number"];
    for (const link of row) {
      const text = slices.run?.text?.[link];
      if (text) {
        const [x0, y0, x1, y1] = text;
        const mirrored = 2 * row.indexOf(link, n) + 1 > row.length;
        const from = mirrored ? at + step(slices, link) - x1 : at + x0;
        slots.push(box(named[i++], from, upper ? y0 : border.height - y1, x1 - x0, y1 - y0));
      }
      n++;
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
function placedMargin(g, { ends, height, bar, ring }) {
  if (ring && "oval" in g.files) return [["oval", [1, 0, 0, 1, 0, 0]]];
  const cap = ends === 2 && "cap2" in g.files ? "cap2" : "cap";
  // `pair`: a frame with two caps takes the left-right mirror image of the single cap.
  const hand = g.pair && ends === 2 ? -1 : 1;
  const last = ends === 2 ? [cap, [hand, 0, 0, -1, 0, height]] : ["foot", [1, 0, 0, 1, 0, height - g.foot]];
  // A `cap2` holds the ornament only: the side lines start under it.
  const [start, run] = cap === "cap2" ? [g.join, height - 2 * g.join] : [g.cap, bar];
  const middle = ring ? ["ring", [1, 0, 0, 1, 0, g.cap]] : ["bar", [1, 0, 0, run / BAR_LENGTH, 0, start]];
  return [[cap, [hand, 0, 0, 1, 0, 0]], middle, last];
}

/** `[piece, matrix]` for every piece of the border. The second half of a side mirrors the first. */
function placed(g, border) {
  const { width: w, height: h } = border;
  const out = [[1, 0, 0, 1, 0, 0], [-1, 0, 0, 1, w, 0], [1, 0, 0, -1, 0, h], [-1, 0, 0, -1, w, h]].map((m) => ["corner", m]);
  const sides = [[border.top, [1, 0, 0, 1, 0, 0]], [border.bottom, [1, 0, 0, -1, 0, h]],
    [border.side, [0, 1, 1, 0, 0, 0]], [border.side, [0, 1, -1, 0, w, 0]]];
  for (const [row, side] of sides) {
    const put = (name, start, stretch) => out.push([name, times(side, [stretch, 0, 0, 1, start, 0])]);
    const upright = side[0] === 0;
    let at = start(g, row, upright);
    row.forEach((link, i) => {
      const size = step(g, link, upright);
      const mirrored = 2 * i + 1 > row.length;
      if (isPlaque(link)) {
        // An end beside a joint may be drawn after the link on the other side of it.
        const [left, right] = [row[i - 1], row[i + 1]].map((name) => (typeof name === "string" && `plaque-${name}` in g.files ? `plaque-${name}` : "plaque"));
        put(left, at, 1);
        put(right, at + size, -1);
        put([left, right].map((name) => name.replace("plaque", "plaque-bar")).find((name) => name in g.files) ?? "plaque-bar", at + g.plaque.end, (size - 2 * g.plaque.end) / BAR_LENGTH);
      } else {
        const name = upright && link === "edge" && g.files?.["edge-side"] ? "edge-side" : link;
        put(name, mirrored ? at + size : at, mirrored ? -1 : 1);
      }
      at += size;
      if (!g.run && i < row.length - 1) {
        // Where the print draws the joint beside a link differently, that joint has the link on its right.
        const [before, after] = [link, row[i + 1]].map((name) => (isPlaque(name) ? "plaque" : name));
        if (`joint-${after}` in g.files) put(`joint-${after}`, at, 1);
        else if (`joint-${before}` in g.files) put(`joint-${before}`, at, -1);
        else put(upright && g.files["joint-side"] ? "joint-side" : "joint", at, 2 * (i + 1) > row.length ? -1 : 1);
      }
    });
    if (g.run) put("rail", start(g, row), (at - start(g, row)) / BAR_LENGTH);
  }
  return out;
}

const TOKEN = /[A-DF-Za-df-z]|-?(?:\d+\.?\d*|\.\d+)/g;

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
      if (!"Mlcz".includes(token)) throw new Error(`path command not handled: ${token}`);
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

const UNMOVED = [1, 0, 0, 1, 0, 0];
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

/** Open lines whose ends meet become one line, as in `path.strung`. Where the slices say `pointed`, a point sharper than 53
    degrees stays two lines: joined, the pen would draw a long mitre past it, which the two round ends of the pieces do not have. */
function strung(subpaths, keep, near = 0.03) {
  const done = subpaths.filter(([, closed]) => closed);
  const lines = subpaths.filter(([, closed]) => !closed).map(([segments]) => segments);
  const ends = lines.map((line) => [line[0][0], line.at(-1).at(-1)]);
  const cell = ([x, y]) => [Math.floor(x / near), Math.floor(y / near)];
  const cells = new Map();
  ends.forEach((pair, i) => pair.forEach((p, end) => {
    const key = cell(p).join();
    if (!cells.has(key)) cells.set(key, []);
    cells.get(key).push([i, end]);
  }));
  const partner = (i, end) => {                     // the one other line end at this place, if there is exactly one
    const p = ends[i][end], [x, y] = cell(p), found = [];
    for (const dx of [-1, 0, 1]) for (const dy of [-1, 0, 1]) {
      for (const [j, e] of cells.get([x + dx, y + dy].join()) ?? []) {
        if ((j !== i || e !== end) && Math.abs(ends[j][e][0] - p[0]) < near && Math.abs(ends[j][e][1] - p[1]) < near) found.push([j, e]);
      }
    }
    return found.length === 1 && found[0][0] !== i ? found[0] : null;
  };
  const away = (line, end) => {                     // the direction of a line as it leaves this end
    const points = end === 0 ? line[0] : [...line.at(-1)].reverse();
    for (const [x, y] of points.slice(1)) {
      const size = Math.hypot(x - points[0][0], y - points[0][1]);
      if (size > 1e-3) return [(x - points[0][0]) / size, (y - points[0][1]) / size];
    }
    return [0, 0];
  };
  const pointed = (one, end, other, far) => {
    const a = away(one, end), b = away(other, far);
    const half = Math.sqrt(Math.max(0, (1 - a[0] * b[0] - a[1] * b[1]) / 2));
    return keep && half > 0.125 && half < 0.45;
  };
  const links = new Map();
  lines.forEach((line, i) => [0, 1].forEach((end) => {
    const found = partner(i, end);
    if (!found) return;
    const back = partner(...found);
    if (back && back[0] === i && back[1] === end && !pointed(line, end, lines[found[0]], found[1])) links.set(`${i},${end}`, found);
  }));
  const seen = new Set();
  const walk = (i, end) => {                        // the line from this end on, through every joint
    const out = [];
    for (;;) {
      seen.add(i);
      out.push(...(end === 0 ? lines[i] : [...lines[i]].reverse().map((s) => [...s].reverse())));
      const next = links.get(`${i},${1 - end}`);
      if (!next) return [out, false];
      if (seen.has(next[0])) return [out, true];
      [i, end] = next;
    }
  };
  lines.forEach((_, i) => [0, 1].forEach((end) => { if (!seen.has(i) && !links.has(`${i},${end}`)) done.push(walk(i, end)); }));
  lines.forEach((_, i) => { if (!seen.has(i)) done.push(walk(i, 0)); });
  return done.map(([segments, closed]) => [straightened(segments), closed]);
}

/** Neighbouring straight segments on one line become one segment, as in `path.straightened`. */
function straightened(segments, near = 0.004) {
  const out = [];
  for (const s of segments) {
    const last = out.at(-1);
    if (last && s.length === 2 && last.length === 2) {
      const [ax, ay] = last[0], [bx, by] = s[0], [cx, cy] = s[1];
      const dx = cx - ax, dy = cy - ay, length = Math.hypot(dx, dy);
      if (length > 1e-9 && Math.abs((bx - ax) * dy - (by - ay) * dx) / length < near
          && (bx - ax) * dx + (by - ay) * dy > 0 && (cx - bx) * dx + (cy - by) * dy > 0) {
        out[out.length - 1] = [last[0], s[1]];
        continue;
      }
    }
    out.push(s);
  }
  return out;
}

/** Subpaths under a matrix, as points; rounding waits for `moved`. */
const placedAt = (subpaths, [a, b, c, d, e, f]) =>
  subpaths.map(([segments, closed]) => [segments.map((s) => s.map(([x, y]) => [a * x + c * y + e, b * x + d * y + f])), closed]);

const attribute = (text, name) => text.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1];

/** The layers of a slice, bottom first. Reads the form that `qa/frame/pieces.py` writes. */
function layers(svg) {
  const art = svg.replace(/<metadata>.*?<\/metadata>/s, "");
  const unknown = art.match(/<(?!\/|(?:svg|defs|linearGradient|radialGradient|stop|g|path)\b)[^>]{0,40}/)
    ?? art.match(/<(?:g|path)\b[^>]*\s(?:transform|clip-path|clip-rule|fill-rule|mask|opacity|style)=[^>]{0,40}/)
    ?? [...art.matchAll(/<(?:linear|radial)Gradient[^>]*>/g)].find(([head]) => !head.includes('gradientUnits="userSpaceOnUse"'));
  if (unknown) throw new Error(`not handled in a slice: ${unknown[0]}`);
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

// --- one outline -----------------------------------------------------------------------------

// Two pieces of one colour that meet in an edge are two outlines whose edges lie on each other, and a
// browser leaves a thin light line there. The same steps as `path.welded` in Python: at each joint the
// two edges are taken out and their ends connected. No point moves and no filled area changes.
// (All pieces are made to run the same way before this, so shared edges are opposite.)

const NEAR = 0.02;
const apart = ([x, y], [u, v]) => Math.hypot(u - x, v - y);

/** A curve whose handles lie on its chord is that line. */
function asLine(s) {
  if (s.length !== 4) return s;
  const [[ax, ay], , , [bx, by]] = s;
  const dx = bx - ax, dy = by - ay, size = Math.hypot(dx, dy);
  const on = ([px, py]) => {
    const along = (px - ax) * dx + (py - ay) * dy;
    return Math.abs((px - ax) * dy - (py - ay) * dx) <= NEAR * size && along >= -NEAR * size && along <= (size + NEAR) * size;
  };
  return size > NEAR && on(s[1]) && on(s[2]) ? [s[0], s[3]] : s;
}

/** Two straight lines that share a length, run opposite ways; or one curve and the same curve run backwards. */
function twin(one, other) {
  if (one.length !== other.length) return false;
  if (one.length === 4) {
    return one.every((p, n) => {
      const q = other[3 - n], near = n === 0 || n === 3 ? NEAR : 3 * NEAR;
      return Math.abs(p[0] - q[0]) <= near && Math.abs(p[1] - q[1]) <= near;
    });
  }
  const [[ax, ay], [bx, by]] = one;
  const size = Math.hypot(bx - ax, by - ay);
  if (size <= NEAR) return false;
  const ux = (bx - ax) / size, uy = (by - ay) / size;
  if (other.some(([x, y]) => Math.abs((y - ay) * ux - (x - ax) * uy) > NEAR)) return false;
  const [from, to] = other.map(([x, y]) => (x - ax) * ux + (y - ay) * uy);
  return to < from && Math.min(size, from) - Math.max(0, to) > NEAR;
}

/** Straight lines that go on in one direction become one, the start of the outline included. */
function straightOn(loop) {
  const goesOn = (one, two) => {
    if (one.length !== 2 || two.length !== 2) return false;
    const [ax, ay] = one[0], [bx, by] = one[1], [cx, cy] = two[1];
    const size = Math.hypot(cx - ax, cy - ay);
    return size > NEAR && Math.abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / size < 0.004 &&
      (bx - ax) * (cx - bx) + (by - ay) * (cy - by) >= 0;
  };
  const out = [];
  for (const segment of loop) {
    if (out.length && goesOn(out.at(-1), segment)) out[out.length - 1] = [out.at(-1)[0], segment[1]];
    else out.push(segment);
  }
  while (out.length > 2 && goesOn(out.at(-1), out[0])) out[0] = [out.pop()[0], out[0][1]];
  return out;
}

/** `[subpaths, joints]`: the outlines of one fill with every shared edge taken out. */
function joinedOnce(subpaths) {
  const segments = [], after = [];
  for (const [one] of subpaths) {                          // a fill closes every outline
    const loop = [...one];
    if (apart(loop.at(-1).at(-1), loop[0][0]) > 1e-9) loop.push([loop.at(-1).at(-1), loop[0][0]]);
    const first = segments.length;
    loop.forEach((segment, i) => {
      segments.push(segment);
      after.push(first + ((i + 1) % loop.length));
    });
  }
  const before = Array(segments.length).fill(0);
  after.forEach((j, i) => { before[j] = i; });
  const alive = Array(segments.length).fill(true);
  const cell = 16, grid = new Map();
  const cells = (i) => {
    const xs = segments[i].map((p) => p[0]), ys = segments[i].map((p) => p[1]);
    const out = [];
    for (let x = Math.floor((Math.min(...xs) - NEAR) / cell); x <= Math.floor((Math.max(...xs) + NEAR) / cell); x++) {
      for (let y = Math.floor((Math.min(...ys) - NEAR) / cell); y <= Math.floor((Math.max(...ys) + NEAR) / cell); y++) out.push(`${x},${y}`);
    }
    return out;
  };
  const add = (i) => {
    for (const key of cells(i)) {
      if (!grid.has(key)) grid.set(key, []);
      grid.get(key).push(i);
    }
  };
  segments.forEach((_, i) => add(i));

  const touched = new Set();
  const waiting = segments.map((_, i) => i).reverse();
  let joints = 0;
  const find = (a) => {
    for (const key of cells(a)) {
      for (const j of grid.get(key) ?? []) if (j !== a && alive[j] && twin(segments[a], segments[j])) return j;
    }
    return -1;
  };
  while (waiting.length) {
    const a = waiting.pop();
    if (!alive[a]) continue;
    const b = find(a);
    if (b < 0) continue;
    joints++;
    const c = segments.length, d = c + 1;                  // a's start to b's end, b's start to a's end
    segments.push([segments[a][0], segments[b].at(-1)], [segments[b][0], segments[a].at(-1)]);
    const renamed = (i) => (i === a ? c : i === b ? d : i);
    const follow = [renamed(after[b]), renamed(after[a])];
    const lead = [[before[a], c], [before[b], d]];
    after.push(...follow);
    before.push(0, 0);
    alive.push(true, true);
    alive[a] = alive[b] = false;
    for (const [i, j] of lead) if (alive[i]) after[i] = j;
    for (const i of [c, d]) before[after[i]] = i;
    for (const [i, j] of lead) if (alive[i]) before[j] = i;
    for (const i of [c, d]) {
      if (apart(segments[i][0], segments[i][1]) <= NEAR) {  // nothing is left of the edge here
        alive[i] = false;
        if (after[i] !== i) {
          after[before[i]] = after[i];
          before[after[i]] = before[i];
          touched.add(after[i]);
        }
      } else {
        add(i);
        touched.add(i);
        waiting.push(i);
      }
    }
  }
  if (!joints) return [subpaths, 0];

  const out = [], seen = new Set();
  for (let first = 0; first < segments.length; first++) {
    if (!alive[first] || seen.has(first)) continue;
    const loop = [];
    for (let i = first; !seen.has(i); i = after[i]) {
      seen.add(i);
      loop.push(i);
    }
    let kept = loop.map((i) => segments[i]);
    if (loop.some((i) => touched.has(i))) {
      kept = straightOn(kept);
      if (kept.every((s) => s.length === 2) && kept.length < 3) continue;   // there and back: no area
    }
    out.push([kept, true]);
  }
  return [out, joints];
}

/** The subpaths of one paint as one outline wherever they meet; unchanged when nothing meets. */
function welded(subpaths) {
  let current = subpaths.filter(([segments]) => segments.length).map(([segments, closed]) => [segments.map(asLine), closed]);
  let total = 0;
  for (;;) {
    const [next, joints] = joinedOnce(current);
    current = next;
    total += joints;
    if (!joints) return total ? current : subpaths;
  }
}

/** A piece in place, every one running the same way, as in `pieces.joined`: a mirrored loop is run back,
    and a unit that is drawn the other way round is turned. */
function alike(shape, matrix) {
  const [a, b, c, d] = matrix;
  let out = placedAt(shape, matrix);
  if (a * d - b * c < 0) out = out.map(turned);
  return out.reduce((sum, subpath) => sum + area(subpath), 0) < 0 ? out.map(turned) : out;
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
/** A subpath that runs the other way round: cut out of a shape that it lies in. */
const turned = ([segments, closed]) => [segments.map((points) => [...points].reverse()).reverse(), closed];

/** The signed area of a subpath, near enough to tell its way round and which subpath is the largest. */
function area([segments]) {
  const points = segments.flatMap((segment) => segment.slice(0, -1));
  return points.reduce((sum, [x, y], i) => {
    const [u, v] = points[(i + 1) % points.length];
    return sum + (x * v - u * y) / 2;
  }, 0);
}

/** `holes` are the layers that are cut out of an ink silhouette, as in `recolored` of the Python version. */
function inOneColor(stack, solid, holes = []) {
  const cut = stack.filter((layer) => holes.includes(layer.order)).flatMap((layer) => layer.paths.flatMap(({ shape }) => shape));
  stack = stack.map((layer) => {
    if (layer.pen || layer.part !== "line" || !cut.length) return layer;
    // a hole runs the other way round than the shape it lies in
    const way = area(layer.paths.flatMap(({ shape }) => shape).reduce((a, b) => (Math.abs(area(b)) > Math.abs(area(a)) ? b : a)));
    return { ...layer, paths: [...layer.paths, { shape: cut.map((subpath) => (area(subpath) * way > 0 ? turned(subpath) : subpath)) }] };
  });
  return stack
    .filter((layer) => layer.pen || (solid.includes(layer.order) && !layer.paths[0].gradient))
    .map((layer) => (layer.pen
      ? { ...layer, head: layer.head.replace(/ stroke="[^"]*"/, ' stroke="currentColor"') }
      : { ...layer, order: -1, part: "ink", head: INK }));
}

/** A piece in its greys: the table of the frame says which grey each of its colours becomes. */
const greyed = (text, grey) => text.replace(/\b(fill|stroke|stop-color)="(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})"/g, (all, name, color) => {
  const full = color.length === 4 ? `#${[...color.slice(1)].map((c) => c + c).join("")}` : color;
  return `${name}="${grey[full.toLowerCase()] ?? color}"`;
});

let drawn = 0; // ids stay unique when several frames are inlined in one document

/**
 * The frame as SVG markup. `files` holds the text of every slice by name; the other options
 * are those of `layout`. The groups and classes are those of the finished file of the same
 * `variant` (`color`, `grey`, `mono` or `line`), and `data-slot` is the first free place, so everything
 * written for the finished files works here too.
 */
export function markup(slices, files, { variant = "color", id = `qa-frame-${++drawn}`, ...options }) {
  const frame = layout(slices, options);
  const margin = isMargin(slices);
  const coloured = variant === "color" || variant === "grey";
  if (variant === "grey" && !slices.grey) throw new Error("these slices have no grey table");
  const pieces = Object.fromEntries(Object.entries(files).map(([name, text]) => {
    const stack = layers(variant === "grey" ? greyed(text, slices.grey) : text);
    return [name, coloured ? stack : inOneColor(stack, slices.solid[variant], slices.holes?.[variant])];
  }));
  const stack = new Map();
  const defs = [];
  for (const [name, matrix] of (margin ? placedMargin : placed)(slices, frame)) {
    for (const layer of pieces[name]) {
      // as in `pieces.joined`: lines of another width are another shape, even in a layer of the same place
      const place = `${String(layer.order + 1).padStart(4, "0")} ${layer.part}`;
      const key = `${place}\n${layer.pen ?? ""}`;
      if (!stack.has(key)) stack.set(key, { place, head: layer.head, pen: layer.pen, lines: [], fills: [], data: "", shades: "" });
      const joined = stack.get(key);
      // `one_outline`: the flat shapes of a layer are one shape, holes included, and turn together
      const flats = slices.one_outline && !layer.pen ? layer.paths.filter((path) => !path.gradient) : [];
      if (flats.length) joined.fills.push(...alike(flats.flatMap((path) => path.shape), matrix));
      for (const { gradient: paint, shape } of layer.paths) {
        if (flats.length && !paint) continue;
        if (layer.pen) {
          joined.lines.push(...placedAt(shape, matrix));
          continue;
        }
        if (paint) {
          const data = slices.one_outline ? moved(welded(alike(shape, matrix)), UNMOVED, false) : moved(shape, matrix, true);
          defs.push(gradient(paint, matrix, `${id}-${defs.length + 1}`));
          joined.shades += `<path fill="url(#${id}-${defs.length})" d="${data}"/>`;
        } else {
          joined.data += moved(shape, matrix, true);
        }
      }
    }
  }
  // by place only: shapes of the same place keep the order in which the pieces brought them
  const bottomUp = [...stack.values()].sort((a, b) => (a.place < b.place ? -1 : a.place > b.place ? 1 : 0));
  const groups = bottomUp.map(({ head, pen, lines, fills, data: plain, shades }) => {
    const data = pen ? moved(strung(lines, slices.pointed), UNMOVED, false) : slices.one_outline ? moved(welded(fills), UNMOVED, false) : plain;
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
