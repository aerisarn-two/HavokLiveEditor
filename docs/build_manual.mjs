import { mkdir, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import MarkdownIt from 'markdown-it';
import puppeteer from 'puppeteer-core';

const docs = import.meta.dirname;
const output = resolve(docs, '../dist');
const md = new MarkdownIt();
const source = process.argv.includes('--legacy') ? 'manual-0.1.md' : 'manual.md';
const html = md.render(await readFile(resolve(docs, source), 'utf8'));
const css = await readFile(resolve(docs, 'print.css'), 'utf8');
await mkdir(output, { recursive: true });
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome',
  args: ['--no-sandbox', '--disable-dev-shm-usage']
});
try {
  const page = await browser.newPage();
  await page.setRequestInterception(true);
  page.on('request', async request => {
    const url = new URL(request.url());
    if (url.origin !== 'https://manual.local' || !/^\/screenshots\/[\w/-]+\.png$/.test(url.pathname))
      return request.abort();
    const body = await readFile(resolve(docs, '..' + url.pathname));
    await request.respond({ contentType: 'image/png', body });
  });
  await page.setContent(`<!doctype html><html lang="en"><meta charset="utf-8">
    <base href="https://manual.local/docs/"><title>Havok Live Editor · Creature editing guide</title>
    <style>${css}</style><body>${html}</body></html>`);
  const repo = process.env.GITHUB_REPOSITORY || 'aerisarn-two/HavokLiveEditor';
  const revision = process.env.GITHUB_SHA || 'main';
  await page.evaluate(prefix => {
    if (!document.images.length || [...document.images].some(img => !img.naturalWidth))
      throw new Error('Missing manual illustrations');
    for (const link of document.links)
      if (link.origin === 'https://manual.local') link.href = prefix + link.pathname + link.hash;
  }, `https://github.com/${repo}/blob/${revision}`);
  await page.pdf({ path: resolve(output, 'HavokLiveEditor-Manual-EN.pdf'),
    preferCSSPageSize: true, printBackground: true, outline: true });
} finally {
  await browser.close();
}
