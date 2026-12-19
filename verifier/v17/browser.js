async page => {
  const base = 'http://127.0.0.1:8766';
  const widths = [320, 375, 390, 430, 768, 1440];
  const results = [], errors = [], screenshots = [];
  const check = (name, ok, value = '') => results.push({ name, ok: Boolean(ok), value });
  const browser = page.context().browser(), context = await browser.newContext(), p = await context.newPage();
  p.on('console', m => { if (m.type() === 'error') errors.push(`console: ${m.text()}`); });
  p.on('pageerror', e => errors.push(`pageerror: ${e.message}`));
  p.on('response', r => { if (r.status() === 404 && r.url().startsWith(base)) errors.push(`404: ${r.url()}`); });
  async function metrics(p, report = false) {
    return p.evaluate((isReport) => {
      const root = document.querySelector('.mr-library'), toc = document.querySelector('.mr-library__mobile-toc'), summary = document.querySelector('.mr-library__report-summary');
      return { viewport: innerWidth, scrollWidth: document.documentElement.scrollWidth, scoped: Boolean(root), globalCss: Array.from(document.styleSheets).some(s => s.href && s.href.includes('/static/app.css')), reports: document.querySelectorAll('.report-item').length, reportId: document.querySelector('.mr-library__report-narrative .mr-library__eyebrow')?.textContent.split('·')[0].trim() || '', title: document.querySelector('.mr-library__report-title')?.textContent || '', summaryTop: summary ? Math.round(summary.getBoundingClientRect().top) : null, summaryFirstScreen: summary ? summary.getBoundingClientRect().top < innerHeight : null, tocOpen: toc ? toc.open : null, tocHeight: toc ? Math.round(toc.getBoundingClientRect().height) : null, pdf: isReport ? Boolean(document.querySelector('.mr-library__report-actions a[download]')) : document.querySelectorAll('a[download$=".pdf"]').length, publicShell: Boolean(document.querySelector('link[href*="/static/app.css"]')) };
    }, report);
  }
  try {
    let ids = [];
    for (const width of widths) {
      const height = width === 1440 ? 1000 : 844;
      await p.setViewportSize({ width, height });
      let response = await p.goto(`${base}/library`, { waitUntil: 'load' });
      const index = await metrics(p);
      if (!ids.length) ids = await p.locator('.report-item').evaluateAll(items => items.map(item => item.dataset.reportId));
      check(`production index ${width}px`, response.status() === 200 && index.scoped && index.globalCss && index.publicShell && index.scrollWidth <= width && index.reports === 36 && index.pdf === 36, JSON.stringify(index));
      const indexPath = `docs/showcase-001/screenshots/integration-index-${width}.png`; await p.screenshot({ path: indexPath }); screenshots.push(indexPath);
      response = await p.goto(`${base}/library/D01`, { waitUntil: 'load' });
      const report = await metrics(p, true), compact = width < 1100 ? report.tocOpen === false && report.tocHeight <= 60 : report.tocHeight === 0;
      check(`production D01 ${width}px`, response.status() === 200 && report.globalCss && report.scrollWidth <= width && report.summaryFirstScreen && report.pdf && compact, JSON.stringify(report));
      const reportPath = `docs/showcase-001/screenshots/integration-report-${width}.png`; await p.screenshot({ path: reportPath }); screenshots.push(reportPath);
    }
    check('manifest exposes 36 route ids', ids.length === 36, `ids=${ids.length}`);
    for (const width of [320, 390]) {
      await p.setViewportSize({ width, height: 844 });
      for (const id of ids) {
        const response = await p.goto(`${base}/library/${id}`, { waitUntil: 'load' }), report = await metrics(p, true);
        const ok = response.status() === 200 && report.reportId === id && report.title.length > 3 && report.scrollWidth <= width && report.tocOpen === false && report.tocHeight <= 60 && report.pdf;
        check(`all reports ${width}px ${id}`, ok, JSON.stringify(report));
        if (!ok) { const failurePath = `docs/showcase-001/screenshots/integration-failure-${width}-${id}.png`; await p.screenshot({ path: failurePath }); screenshots.push(failurePath); }
      }
    }
    await p.setViewportSize({ width: 390, height: 844 }); await p.goto(`${base}/library`, { waitUntil: 'load' }); await p.locator('input[name="q"]').fill('K262393 Voluson');
    await Promise.all([p.waitForURL(url => url.searchParams.get('q') === 'K262393 Voluson'), p.locator('button[type="submit"]').click()]);
    check('production GET filter', await p.locator('.report-item[data-report-id="D01"]').count() === 1 && await p.locator('.report-item').count() === 1, p.url());
    const noJsContext = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 320, height: 844 } }), nojs = await noJsContext.newPage();
    await nojs.goto(`${base}/library/D01`, { waitUntil: 'load' });
    check('production no-JS initial TOC', !(await nojs.locator('.mr-library__mobile-toc').evaluate(el => el.open)));
    await nojs.locator('.mr-library__mobile-toc summary').click();
    check('production no-JS native TOC opens', await nojs.locator('.mr-library__mobile-toc').evaluate(el => el.open));
    check('production no-JS width', await nojs.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await noJsContext.close(); check('zero production console/page/local-404 errors', errors.length === 0, errors.join(' | '));
  } catch (error) { errors.push(error.stack || String(error)); check('production browser run completed', false, error.message); }
  finally { await context.close(); }
  const failed = results.filter(item => !item.ok);
  const output = { timestamp: new Date().toISOString(), command: 'playwright-cli run-code --filename=verifier/v17/browser.js', exit_code: failed.length ? 1 : 0, values: { checks: results.length, passed: results.length - failed.length, failed: failed.length, reportViewportChecks: 72, screenshots: screenshots.length, errors: errors.length }, results, screenshots, errors };
  await p.close().catch(() => {}); return output;
}
