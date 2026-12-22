// Draw a Mermaid source as SVG in the look of style.d2. render.sh runs it in its temp folder, with mmdc on the PATH.
// Reads in.mmd, puppeteer.json and, for the hand-drawn look, hand.woff2; writes out.svg.
import { existsSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { delimiter, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// The mmdc command cannot load a font before it draws; the API of the same package can.
const mmdc = process.env.PATH.split(delimiter).map(folder => join(folder, 'mmdc')).find(existsSync);
const { run } = await import(pathToFileURL(createRequire(realpathSync(mmdc)).resolve('@mermaid-js/mermaid-cli')));
const sketch = existsSync('hand.woff2');

const ink = '#0f172a', blue = '#2563eb', lightBlue = '#dbeafe', line = '#1e40af', grey = '#94a3b8', white = '#ffffff';
const themeVariables = {
  primaryColor: lightBlue, primaryBorderColor: blue, primaryTextColor: ink, textColor: ink, titleColor: ink, lineColor: line,
  secondaryColor: '#f1f5f9', tertiaryColor: '#f8fafc', clusterBkg: '#f8fafc', clusterBorder: grey, edgeLabelBackground: white,
  noteBkgColor: '#fef9c3', noteBorderColor: '#ca8a04', signalColor: line, signalTextColor: ink, sequenceNumberColor: white,
  // Gantt: done is grey, active is blue, planned is white, critical is red.
  doneTaskBkgColor: '#e2e8f0', doneTaskBorderColor: grey, activeTaskBkgColor: lightBlue, activeTaskBorderColor: blue,
  taskBkgColor: white, taskBorderColor: blue, critBkgColor: '#fee2e2', critBorderColor: '#dc2626',
  taskTextColor: ink, taskTextDarkColor: ink, taskTextOutsideColor: ink,
  sectionBkgColor: grey, sectionBkgColor2: grey, altSectionBkgColor: white,
  git0: blue, gitBranchLabel0: white,   // the root of a mind map
};
// The branches of a mind map.
['#bfdbfe', '#bbf7d0', '#fde68a', '#fecaca', '#ddd6fe', '#e2e8f0'].forEach((colour, i) => {
  for (const n of [i, i + 6]) Object.assign(themeVariables, { [`cScale${n}`]: colour, [`cScaleLabel${n}`]: ink });
});
const mermaidConfig = {
  theme: 'base', themeVariables, themeCSS: '.grid .tick line { stroke: #cbd5e1 } .grid .tick text { font-size: 14px }',
  gantt: { fontSize: 15, sectionFontSize: 15, barHeight: 28, barGap: 6, leftPadding: 90 },   // still readable in a narrow page
};
const customFontCSS = [];
if (sketch) {
  // render.sh turns `my-svg` into the name of the picture, so two pictures on a page keep their own font.
  themeVariables.fontFamily = 'my-svg-hand';
  mermaidConfig.look = 'handDrawn';
  writeFileSync('hand.css', '@font-face { font-family: my-svg-hand; src: url(hand.woff2) }');
  customFontCSS.push({ cssUrl: pathToFileURL(resolve('hand.css')) });   // loaded before drawing, so the boxes fit the text
}
await run('in.mmd', 'out.svg', {
  quiet: true, puppeteerConfig: JSON.parse(readFileSync('puppeteer.json', 'utf8')),
  parseMMDOptions: { backgroundColor: 'white', mermaidConfig, customFontCSS, fontEmbed: !sketch },
}).catch(error => { console.error(error.message.split(/\n.*https?:/)[0]); process.exit(1); });   // the parse error, without the stack
if (sketch) {
  const face = `<style>@font-face{font-family:my-svg-hand;src:url(data:font/woff2;base64,${readFileSync('hand.woff2', 'base64')})}</style>`;
  writeFileSync('out.svg', readFileSync('out.svg', 'utf8').replace(/<svg[^>]*>/, tag => tag + face));
}
