#!/usr/bin/env node
/*
 * Avengers-themed renderer: markdown sections -> branded day-1 readiness pack (.docx).
 *
 *   node render_pack.js <sections_dir> <output.docx>
 *
 * Sections are *.md files rendered in filename order. The file key (name without
 * the numeric prefix) selects the hero banner: summary, recruiter, it, buddy, welcome.
 * The first "# " heading of 00-summary.md becomes the cover subtitle.
 */
const fs = require("fs");
const path = require("path");

function loadDocx() {
  const tried = [process.env.DOCX_MODULE, "/opt/npm-tools/node_modules/docx", "docx"].filter(Boolean);
  for (const p of tried) {
    try { return require(p); } catch (e) { /* try next */ }
  }
  throw new Error("docx module not found (tried: " + tried.join(", ") + ")");
}
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, HeadingLevel,
  AlignmentType, WidthType, ShadingType, BorderStyle, Header, Footer, PageNumber,
} = loadDocx();
// Literal values work across docx v8 and v9 (some enums are not exported in v8).
const CLEAR = (ShadingType && ShadingType.CLEAR) || "clear";
const SINGLE = (BorderStyle && BorderStyle.SINGLE) || "single";
const DXA = (WidthType && WidthType.DXA) || "dxa";
const RIGHT = (AlignmentType && AlignmentType.RIGHT) || "right";
const CENTER = (AlignmentType && AlignmentType.CENTER) || "center";

const RED = "B71C1C", BRIGHT_RED = "E23636", GOLD = "B8860B", NAVY = "0B1A33", MUTED = "5F6B7A";
const CONTENT_WIDTH = 9638; // A4 width minus 2 x 2 cm margins, in twips

const HEROES = {
  summary:   { code: "NICK FURY",       label: "Mission briefing",        color: BRIGHT_RED },
  recruiter: { code: "BLACK WIDOW",     label: "Recruiter dossier",       color: "880E4F" },
  it:        { code: "IRON MAN",        label: "IT provisioning armoury", color: "F0B429" },
  buddy:     { code: "CAPTAIN AMERICA", label: "Buddy match",             color: "1F4FD1" },
  welcome:   { code: "SPIDER-MAN",      label: "Welcome packet",          color: "C62828" },
};

const clean = (s) => s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, "$1").replace(/<br\s*\/?>/gi, " ").trim();

function runs(text, base = {}) {
  const out = [];
  const src = clean(text);
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;
  let last = 0, m;
  while ((m = re.exec(src))) {
    if (m.index > last) out.push(new TextRun({ text: src.slice(last, m.index), ...base }));
    const tok = m[0];
    if (tok.startsWith("**")) out.push(new TextRun({ ...base, text: tok.slice(2, -2), bold: true }));
    else if (tok.startsWith("`")) out.push(new TextRun({ ...base, text: tok.slice(1, -1), font: "Consolas" }));
    else out.push(new TextRun({ ...base, text: tok.slice(1, -1), italics: true }));
    last = m.index + tok.length;
  }
  if (last < src.length) out.push(new TextRun({ text: src.slice(last), ...base }));
  return out.length ? out : [new TextRun({ text: "", ...base })];
}

function statusFill(t) {
  const s = t.toUpperCase();
  if (/🔴|\bRED\b|\bROUGE\b|BLOCKER|NOT CLEARED/.test(s)) return "F8D7DA";
  if (/🟡|\bAMBER\b|\bORANGE\b|AT RISK|CONDITIONS/.test(s)) return "FFF3CD";
  if (/🟢|✅|\bGREEN\b|\bVERT\b|\bREADY\b|\bCLEARED\b|\bDONE\b/.test(s)) return "D4EDDA";
  return null;
}

function heading(level, text) {
  const cfg = level === 1 ? { h: HeadingLevel.HEADING_1, size: 34, color: RED }
    : level === 2 ? { h: HeadingLevel.HEADING_2, size: 28, color: NAVY }
    : { h: HeadingLevel.HEADING_3, size: 23, color: GOLD };
  const opts = { heading: cfg.h, spacing: { before: 240, after: 120 },
    children: runs(text, { color: cfg.color, size: cfg.size, bold: true }) };
  if (level <= 2) {
    opts.border = { bottom: { color: BRIGHT_RED, space: 4, style: SINGLE, size: level === 1 ? 12 : 6 } };
  }
  return new Paragraph(opts);
}

function table(rows) {
  const ncol = Math.max(...rows.map((r) => r.length));
  const w = Math.floor(CONTENT_WIDTH / ncol);
  return new Table({
    width: { size: CONTENT_WIDTH, type: DXA },
    columnWidths: Array(ncol).fill(w),
    rows: rows.map((cells, ri) => new TableRow({
      tableHeader: ri === 0,
      children: Array.from({ length: ncol }, (_, ci) => {
        const txt = (cells[ci] || "").trim();
        const head = ri === 0;
        const fill = head ? NAVY : statusFill(txt);
        const cell = {
          width: { size: w, type: DXA },
          margins: { top: 60, bottom: 60, left: 100, right: 100 },
          children: [new Paragraph({ children: runs(txt, head ? { bold: true, color: "FFFFFF" } : {}) })],
        };
        if (fill) cell.shading = { type: CLEAR, color: "auto", fill };
        return new TableCell(cell);
      }),
    })),
  });
}

function markdown(md) {
  const out = [];
  const lines = md.replace(/\r/g, "").split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const t = line.trim();
    if (!t) continue;
    let m;
    if (t.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      i--;
      if (rows.length) out.push(table(rows), new Paragraph({ children: [] }));
      continue;
    }
    if ((m = t.match(/^(#{1,6})\s+(.*)$/))) { out.push(heading(Math.min(3, m[1].length), m[2])); continue; }
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(t)) {
      out.push(new Paragraph({ border: { bottom: { color: GOLD, space: 1, style: SINGLE, size: 6 } }, children: [] }));
      continue;
    }
    if ((m = t.match(/^>\s?(.*)$/))) {
      out.push(new Paragraph({
        indent: { left: 240 }, spacing: { before: 80, after: 80 },
        border: { left: { color: GOLD, space: 8, style: SINGLE, size: 18 } },
        children: runs(m[1], { italics: true, color: MUTED }),
      }));
      continue;
    }
    const level = Math.min(3, Math.floor(line.match(/^\s*/)[0].replace(/\t/g, "  ").length / 2));
    if ((m = t.match(/^[-*+]\s+(?:\[( |x|X)\]\s+)?(.*)$/))) {
      const box = m[1] === undefined ? "" : m[1].trim() ? "☑ " : "☐ ";
      out.push(new Paragraph({ bullet: { level }, children: runs(box + m[2]) }));
      continue;
    }
    if ((m = t.match(/^(\d+)[.)]\s+(.*)$/))) {
      out.push(new Paragraph({
        indent: { left: 360 + level * 360, hanging: 360 },
        children: [new TextRun({ text: m[1] + ". ", bold: true, color: RED }), ...runs(m[2])],
      }));
      continue;
    }
    out.push(new Paragraph({ spacing: { after: 100 }, children: runs(t) }));
  }
  return out;
}

function banner(hero, pageBreakBefore) {
  return new Paragraph({
    pageBreakBefore,
    spacing: { before: 120, after: 160 },
    shading: { type: CLEAR, color: "auto", fill: NAVY },
    border: { left: { color: hero.color, space: 6, style: SINGLE, size: 36 } },
    children: [
      new TextRun({ text: "★ " + hero.code, bold: true, color: "FFFFFF", size: 22 }),
      new TextRun({ text: "   //   " + hero.label.toUpperCase(), color: "F0B429", size: 18 }),
    ],
  });
}

function cover(subtitle) {
  const navy = { type: CLEAR, color: "auto", fill: NAVY };
  return [
    new Paragraph({ shading: navy, spacing: { after: 0 },
      children: [new TextRun({ text: "S.H.I.E.L.D.  //  CLASSIFIED  —  DAY-1 READINESS", color: "F0B429", bold: true, size: 18 })] }),
    new Paragraph({ shading: navy, spacing: { after: 0 },
      children: [new TextRun({ text: "AVENGERS ONBOARDING INITIATIVE", color: "FFFFFF", bold: true, size: 44 })] }),
    new Paragraph({ shading: navy, spacing: { after: 0 },
      children: [new TextRun({ text: subtitle, color: "FFFFFF", size: 26 })] }),
    new Paragraph({ border: { bottom: { color: BRIGHT_RED, space: 1, style: SINGLE, size: 24 } }, children: [] }),
    new Paragraph({ spacing: { before: 120, after: 240 }, children: [
      new TextRun({ text: "The squad: ", bold: true, color: NAVY }),
      new TextRun({ text: "Nick Fury (Onboarding Lead) · Black Widow (Recruiter) · Iron Man (IT) · Captain America (Buddy) · Spider-Man (Welcome)", italics: true, color: MUTED }),
    ] }),
  ];
}

function main() {
  const [dir, out] = process.argv.slice(2);
  if (!dir || !out) { console.error("usage: node render_pack.js <sections_dir> <output.docx>"); process.exit(2); }
  const files = fs.readdirSync(dir).filter((f) => f.endsWith(".md")).sort();
  if (!files.length) { console.error("No .md sections found in " + dir); process.exit(1); }
  const keys = files.map((f) => f.replace(/\.md$/, "").replace(/^\d+[-_]?/, "").toLowerCase());
  const missing = ["summary", "recruiter", "it", "buddy", "welcome"].filter((k) => !keys.includes(k));
  if (missing.length) console.warn("WARN missing sections: " + missing.join(", "));

  let subtitle = "Day-1 Readiness Pack";
  const body = [];
  files.forEach((f, idx) => {
    let md = fs.readFileSync(path.join(dir, f), "utf8");
    if (keys[idx] === "summary") {
      const h1 = md.match(/^\s*#\s+(.+)$/m);
      if (h1) { subtitle = clean(h1[1]); md = md.replace(h1[0], ""); }
    }
    const hero = HEROES[keys[idx]] || { code: "AVENGER", label: keys[idx], color: BRIGHT_RED };
    body.push(banner(hero, idx > 0), ...markdown(md));
  });

  const doc = new Document({
    creator: "Onboarding squad",
    title: subtitle,
    styles: { default: { document: { run: { font: "Calibri", size: 21 } } } },
    sections: [{
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, right: 1134, bottom: 1134, left: 1134 } } },
      headers: { default: new Header({ children: [new Paragraph({ alignment: RIGHT,
        children: [new TextRun({ text: "★ AVENGERS INITIATIVE · DAY-1 READINESS PACK", color: RED, bold: true, size: 16 })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: CENTER, children: [
        new TextRun({ text: "Capgemini onboarding squad · page ", color: MUTED, size: 16 }),
        new TextRun({ children: [PageNumber.CURRENT], color: MUTED, size: 16 }),
      ] })] }) },
      children: [...cover(subtitle), ...body],
    }],
  });

  Packer.toBuffer(doc).then((buf) => {
    fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
    fs.writeFileSync(out, buf);
    console.log(`OK ${out} — ${files.length} sections (${files.join(", ")}), ${buf.length} bytes`);
  }).catch((e) => { console.error("RENDER FAILED: " + e.message); process.exit(1); });
}

main();
