#!/usr/bin/env node
// Turn a story (Markdown with SVG pictures) into one self-contained page, ready to publish as an Artifact.
// Usage: run it in the story's folder. It reads story.md and the SVGs beside it, and writes page.html there.
// The page is ../page.html; the first heading is its title, and every picture is drawn inline on a white sheet.
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

// Pinned for the same reason as mermaid-cli in render.sh.
const MARKED = 'marked@18.4.1';
const NPX = join(dirname(process.execPath), 'npx');   // the one that came with this node

if (!existsSync('story.md')) { console.error('no story.md here: run page.mjs in the folder of the story'); process.exit(2); }

let pictures = 0;
function picture(file, alt) {
  const n = ++pictures;
  let svg = readFileSync(file, 'utf8').replace(/^<\?xml[^>]*\?>\s*/, '');
  const width = Math.ceil(svg.match(/viewBox="\S+ \S+ (\S+)/)[1]);
  // An Artifact is often read in a panel about 700 px wide, where the picture shrinks to the column.
  const label = svg.includes('d2-svg') ? Math.min(...[...svg.matchAll(/font-size:(\d+)px/g)].map(m => +m[1])) : 16;
  const px = Math.min(label, label * 660 / width);
  if (px < 12) console.log(`SMALL ${file}: labels are ${px.toFixed(1)} px in a narrow page; keep the picture under ${Math.floor(label * 55)} units wide (it is ${width}): fewer parts, or stack them`);
  svg = svg
    .replaceAll('my-svg', `picture-${n}`)                       // Mermaid gives every picture the same id
    .replace(/background-color: white;/, '')
    .replace('<svg', () => `<svg role="img" aria-label="${alt}" style="width:100%;min-width:${Math.min(width, 640)}px;max-width:${width}px"`)
    .replace(/^(<svg [^>]*?style="[^"]*"[^>]*?) style="[^"]*"/, '$1')
    .replace(/^(<svg [^>]*?role="img"[^>]*?) role="[^"]*"/, '$1');
  return `<figure>${svg}</figure>`;
}

const html = execFileSync(NPX, ['-y', MARKED, '-i', 'story.md'], { encoding: 'utf8' });
const text = s => [...s.matchAll(/(?:^|>)([^<>]*)/g)].map(m => m[1]).join('').replace(/\s+/g, ' ').trim();   // what stands between the tags
const first = tag => text(html.match(new RegExp(String.raw`<${tag}>([\s\S]*?)</${tag}>`))?.[1] ?? '');
const body = html
  .replace(/<p>\s*<img src="([^"]+\.svg)" alt="([^"]*)"[^>]*>\s*<\/p>/g, (_, file, alt) => picture(file, alt))
  .replace(/<table>[\s\S]*?<\/table>/g, table => `<div class="table">${table}</div>`);
// The page lights arrow N for list item N, so say when the two do not match.
for (const [, svg, list] of body.matchAll(/<figure>([\s\S]*?)<\/figure>\s*<ol>([\s\S]*?)\n<\/ol>/g)) {
  const numbers = new Set([...svg.matchAll(/<t(?:ext|span)[^>]*>(\d+)\. /g)].map(m => +m[1]));
  let depth = 0, items = 0;
  for (const [tag] of list.matchAll(/<\/?(?:ol|ul|li)\b/g)) {
    if (tag === '<li' && depth === 0) items++;
    if (tag.endsWith('l')) depth += tag[1] === '/' ? -1 : 1;
  }
  if (numbers.size && (numbers.size !== items || Math.max(...numbers) !== items))
    console.log(`NOSTEP the list has ${items} items, the arrows are numbered ${[...numbers].sort((a, b) => a - b).join(', ')}`);
}
const values = { title: first('h1'), search: first('p').replaceAll('"', '&quot;').slice(0, 580), body };
const template = readFileSync(new URL('../page.html', import.meta.url), 'utf8');
writeFileSync('page.html', template.replace(/\{\{(\w+)\}\}/g, (_, name) => values[name]));
console.log(join(process.cwd(), 'page.html'));
