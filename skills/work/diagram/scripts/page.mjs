#!/usr/bin/env node
// Turn a story (Markdown with SVG pictures) into one self-contained page, ready to publish as an Artifact.
// Usage: page.mjs <story.md> [out.html]   (default: page.html beside the story)
// The page is ../page.html; the first heading is its title, and every picture is drawn inline on a white sheet.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// Pinned for the same reason as mermaid-cli in render.sh.
const MARKED = 'marked@18.4.1';

const story = process.argv[2];
if (!story) { console.error('usage: page.mjs <story.md> [out.html]'); process.exit(2); }
const folder = dirname(resolve(story)), out = process.argv[3] ?? join(folder, 'page.html');

let pictures = 0;
function picture(file, alt) {
  const n = ++pictures;
  let svg = readFileSync(join(folder, file), 'utf8').replace(/^<\?xml[^>]*\?>\s*/, '');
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

const html = execFileSync('npx', ['-y', MARKED, '-i', resolve(story)], { encoding: 'utf8' });
const text = s => s.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
const first = tag => text(html.match(new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`))?.[1] ?? '');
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
const template = readFileSync(join(dirname(fileURLToPath(import.meta.url)), '..', 'page.html'), 'utf8');
writeFileSync(out, template.replace(/\{\{(\w+)\}\}/g, (_, name) => values[name]));
console.log(out);
