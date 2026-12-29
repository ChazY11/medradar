"""Scoped presentation assets for the MedRadar Research publication UI.

No network assets or third-party runtime dependencies are used. Every selector is
anchored under ``.mr-library`` so the host application's theme remains untouched.
"""

LIBRARY_CSS = r"""
.mr-library {
  --mr-lib-paper: #f2f2f2;
  --mr-lib-surface: #f8f8f6;
  --mr-lib-ink: #082d4f;
  --mr-lib-muted: #4b6072;
  --mr-lib-faint: #6b7c89;
  --mr-lib-line: #c7d0d6;
  --mr-lib-soft: #e5e9eb;
  --mr-lib-display: "Songti SC", "Noto Serif CJK SC", "Source Han Serif SC", "STSong", Georgia, serif;
  --mr-lib-body: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif;
  --mr-lib-mono: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
  box-sizing: border-box;
  width: 100%;
  min-height: 100dvh;
  background: var(--mr-lib-paper);
  color: var(--mr-lib-ink);
  font-family: var(--mr-lib-body);
  font-size: 16px;
  line-height: 1.6;
  color-scheme: light;
}
.mr-library *, .mr-library *::before, .mr-library *::after { box-sizing: border-box; }
.mr-library a { color: inherit; text-decoration-thickness: 1px; text-underline-offset: .2em; }
.mr-library a:hover { text-decoration-thickness: 2px; }
.mr-library a:focus-visible, .mr-library button:focus-visible, .mr-library input:focus-visible,
.mr-library select:focus-visible, .mr-library summary:focus-visible, .mr-library [tabindex]:focus-visible {
  outline: 3px solid var(--mr-lib-ink);
  outline-offset: 3px;
}
.mr-library button, .mr-library input, .mr-library select { font: inherit; }
.mr-library button, .mr-library select, .mr-library summary { cursor: pointer; }
.mr-library img { max-width: 100%; }
.mr-library [hidden] { display: none !important; }
.mr-library__skip { position: absolute; left: 16px; top: -80px; z-index: 60; padding: 12px 16px; background: var(--mr-lib-ink); color: var(--mr-lib-paper); }
.mr-library__skip:focus { top: 12px; }
.mr-library__shell { width: min(1440px, 100%); margin: 0 auto; padding: 0 clamp(20px, 4.5vw, 72px); }
.mr-library__utility { min-height: 64px; display: flex; align-items: center; justify-content: space-between; gap: 16px; border-bottom: 1px solid var(--mr-lib-line); font-size: 13px; letter-spacing: .04em; }
.mr-library__utility a { font-weight: 700; text-decoration: none; }
.mr-library__utility-meta { font-family: var(--mr-lib-mono); color: var(--mr-lib-muted); text-align: right; }
.mr-library__eyebrow { margin: 0 0 16px; font-family: var(--mr-lib-mono); font-size: 12px; line-height: 1.5; letter-spacing: .1em; text-transform: uppercase; color: var(--mr-lib-muted); }
.mr-library__display { margin: 0; font-family: var(--mr-lib-display); font-size: clamp(40px, 5.8vw, 72px); font-weight: 600; line-height: 1.12; letter-spacing: -.035em; }
.mr-library__lede { max-width: 66ch; margin: 24px 0 0; font-size: 18px; line-height: 1.75; color: var(--mr-lib-muted); }
.mr-library__stats { display: flex; flex-wrap: wrap; gap: 8px 24px; margin: 28px 0 0; padding: 0; list-style: none; }
.mr-library__stats li { font-size: 13px; color: var(--mr-lib-muted); }
.mr-library__stats strong { display: block; font-family: var(--mr-lib-display); font-size: 28px; line-height: 1.2; color: var(--mr-lib-ink); }
.mr-library__index-hero { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(320px, .85fr); gap: clamp(40px, 7vw, 112px); padding-top: clamp(48px, 7vw, 104px); padding-bottom: 64px; border-bottom: 3px solid var(--mr-lib-ink); }
.mr-library__flagship { align-self: end; border-top: 1px solid var(--mr-lib-ink); padding-top: 20px; }
.mr-library__flagship h2 { margin: 0; font-family: var(--mr-lib-display); font-size: clamp(26px, 2.6vw, 40px); line-height: 1.3; font-weight: 600; }
.mr-library__flagship h2 a { text-decoration: none; }
.mr-library__flagship-summary { margin: 20px 0; color: var(--mr-lib-muted); line-height: 1.75; }
.mr-library__supporting { margin: 24px 0 0; padding: 16px 0 0; border-top: 1px solid var(--mr-lib-line); list-style: none; }
.mr-library__supporting li { display: grid; grid-template-columns: 48px 1fr; gap: 12px; padding: 8px 0; font-size: 14px; }
.mr-library__id { font-family: var(--mr-lib-mono); font-size: 12px; letter-spacing: .04em; }
.mr-library__section { padding: 56px 0; border-bottom: 1px solid var(--mr-lib-line); }
.mr-library__section-head { display: flex; align-items: baseline; justify-content: space-between; gap: 24px; margin-bottom: 28px; }
.mr-library__section-title { margin: 0; font-family: var(--mr-lib-display); font-size: clamp(26px, 3vw, 40px); line-height: 1.25; font-weight: 600; }
.mr-library__section-note { max-width: 52ch; margin: 0; color: var(--mr-lib-muted); font-size: 14px; }
.mr-library__discovery { display: grid; grid-template-columns: minmax(0, 1fr) 280px; gap: 48px; }
.mr-library__filters { display: grid; grid-template-columns: minmax(220px, 2fr) repeat(3, minmax(140px, 1fr)) auto; gap: 8px; }
.mr-library__filters input, .mr-library__filters select { width: 100%; min-height: 48px; border: 1px solid var(--mr-lib-line); border-radius: 0; background: var(--mr-lib-surface); color: var(--mr-lib-ink); padding: 10px 12px; }
.mr-library__filters input { min-width: 0; }
.mr-library__filters .mr-library__sort { grid-column: 1 / 3; }
.mr-library__button { min-height: 48px; display: inline-flex; align-items: center; justify-content: center; gap: 8px; border: 1px solid var(--mr-lib-ink); border-radius: 0; padding: 10px 18px; background: var(--mr-lib-ink); color: var(--mr-lib-paper); font-weight: 700; text-decoration: none; }
.mr-library__button:hover { background: var(--mr-lib-muted); color: var(--mr-lib-paper); }
.mr-library a.mr-library__button { color: var(--mr-lib-paper); }
.mr-library a.mr-library__button:hover { color: var(--mr-lib-paper); }
.mr-library__button--secondary { background: transparent; color: var(--mr-lib-ink); }
.mr-library a.mr-library__button--secondary { color: var(--mr-lib-ink); }
.mr-library__button--secondary:hover { background: var(--mr-lib-soft); color: var(--mr-lib-ink); }
.mr-library a.mr-library__button--secondary:hover { color: var(--mr-lib-ink); }
.mr-library__text-button { min-height: 44px; border: 0; border-bottom: 1px solid var(--mr-lib-ink); padding: 8px 0; background: transparent; color: var(--mr-lib-ink); font-size: 14px; }
.mr-library__facets { margin: 0; }
.mr-library__facets h3 { margin: 0 0 12px; font-size: 14px; }
.mr-library__facet-links { display: flex; flex-wrap: wrap; gap: 8px 16px; }
.mr-library__facet-links a { min-height: 36px; display: inline-flex; align-items: center; font-size: 13px; }
.mr-library__facet-links span { margin-left: 5px; color: var(--mr-lib-faint); font-family: var(--mr-lib-mono); }
.mr-library__result-line { margin: 20px 0 0; font-size: 14px; color: var(--mr-lib-muted); }
.mr-library__recent { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 48px; margin: 0; padding: 0; list-style: none; }
.mr-library__recent-item { display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 16px; padding: 22px 0; border-top: 1px solid var(--mr-lib-line); }
.mr-library__recent-item h3 { margin: 0 0 10px; font-family: var(--mr-lib-display); font-size: 21px; line-height: 1.45; font-weight: 600; }
.mr-library__recent-item h3 a { text-decoration: none; }
.mr-library__meta { margin: 8px 0 0; color: var(--mr-lib-muted); font-size: 13px; line-height: 1.7; }
.mr-library__report-link { display: inline-flex; align-items: center; min-height: 40px; font-size: 13px; font-weight: 700; }
.mr-library__track-nav { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; margin-bottom: 40px; }
.mr-library__track-nav a { display: block; min-height: 112px; padding: 16px 0; border-top: 3px solid var(--mr-lib-ink); text-decoration: none; }
.mr-library__track-nav strong { display: block; margin-bottom: 8px; font-family: var(--mr-lib-display); font-size: 20px; }
.mr-library__track-nav span { color: var(--mr-lib-muted); font-size: 13px; }
.mr-library__track-group { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 48px; padding: 36px 0; border-top: 1px solid var(--mr-lib-ink); }
.mr-library__track-group h3 { margin: 0; font-family: var(--mr-lib-display); font-size: 25px; line-height: 1.35; font-weight: 600; }
.mr-library__track-description { margin: 12px 0 0; color: var(--mr-lib-muted); font-size: 13px; }
.mr-library__report-list { margin: 0; padding: 0; list-style: none; }
.mr-library .report-item { display: grid; grid-template-columns: 56px minmax(0, 1fr) 210px; gap: 20px; padding: 20px 0; border-top: 1px solid var(--mr-lib-line); }
.mr-library .report-item:first-child { border-top: 0; padding-top: 0; }
.mr-library .report-title { margin: 0; font-family: var(--mr-lib-display); font-size: 20px; line-height: 1.5; font-weight: 600; }
.mr-library .report-title a { text-decoration: none; }
.mr-library .report-summary { max-width: 76ch; margin: 12px 0 0; color: var(--mr-lib-muted); font-size: 14px; line-height: 1.75; }
.mr-library .report-actions { margin: 0; text-align: right; font-size: 13px; }
.mr-library .report-actions a { display: inline-flex; min-height: 36px; align-items: center; margin-left: 12px; }
.mr-library__quality { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; line-height: 1.5; color: var(--mr-lib-muted); }
.mr-library__quality::before { content: ""; width: 7px; height: 7px; flex: 0 0 7px; border: 1px solid currentColor; border-radius: 50%; }
.mr-library__quality[data-quality="verified"]::before { background: var(--mr-lib-ink); }
.mr-library__method-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 24px; }
.mr-library__method-grid h3 { margin: 0 0 10px; font-size: 14px; }
.mr-library__method-grid p { margin: 0; color: var(--mr-lib-muted); font-size: 13px; line-height: 1.7; }
.mr-library__method-note { margin: 28px 0 0; padding-top: 20px; border-top: 1px solid var(--mr-lib-line); color: var(--mr-lib-muted); font-size: 14px; }
.mr-library__footer { display: flex; justify-content: space-between; gap: 24px; padding-top: 32px; padding-bottom: 48px; color: var(--mr-lib-muted); font-size: 13px; }
"""
LIBRARY_CSS += r"""
.mr-library__progress { position: fixed; z-index: 50; inset: 0 0 auto; height: 3px; background: var(--mr-lib-soft); pointer-events: none; }
.mr-library__progress-bar { display: block; width: 100%; height: 100%; background: var(--mr-lib-ink); transform: scaleX(0); transform-origin: left center; }
.mr-library__report-hero { padding-top: clamp(40px, 6vw, 88px); padding-bottom: 48px; border-bottom: 3px solid var(--mr-lib-ink); }
.mr-library__report-grid { display: grid; grid-template-columns: 240px minmax(0, 1fr); grid-template-areas: "meta narrative"; gap: clamp(40px, 7vw, 104px); }
.mr-library__report-narrative { grid-area: narrative; min-width: 0; }
.mr-library__report-title { margin: 0; max-width: 22ch; font-family: var(--mr-lib-display); font-size: clamp(36px, 4.6vw, 66px); font-weight: 600; line-height: 1.22; letter-spacing: -.025em; }
.mr-library__report-summary { max-width: 68ch; margin: 28px 0 0; font-size: 19px; line-height: 1.75; color: var(--mr-lib-muted); }
.mr-library__publication-meta { grid-area: meta; margin: 0; padding-top: 4px; }
.mr-library__publication-meta div { padding: 0 0 18px; margin: 0 0 18px; border-bottom: 1px solid var(--mr-lib-line); }
.mr-library__publication-meta dt { margin: 0 0 5px; color: var(--mr-lib-faint); font-size: 12px; letter-spacing: .04em; }
.mr-library__publication-meta dd { margin: 0; font-size: 14px; line-height: 1.7; overflow-wrap: anywhere; }
.mr-library__contributors { font-weight: 700; }
.mr-library__tags { display: flex; flex-wrap: wrap; gap: 8px 16px; margin-top: 28px; }
.mr-library .chip { display: inline-flex; align-items: center; min-height: 32px; border-bottom: 1px solid var(--mr-lib-line); font-size: 12px; text-decoration: none; overflow-wrap: anywhere; }
.mr-library .chip.k { font-family: var(--mr-lib-mono); }
.mr-library__report-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 20px; margin-top: 32px; }
.mr-library__copy-feedback { min-height: 20px; margin: 0; font-size: 13px; color: var(--mr-lib-muted); }
.mr-library__quality-panel { margin-top: 32px; padding-top: 20px; border-top: 1px solid var(--mr-lib-line); }
.mr-library__quality-panel p { margin: 8px 0 0; color: var(--mr-lib-muted); font-size: 13px; }
.mr-library__flags { display: flex; flex-wrap: wrap; gap: 6px 12px; margin: 12px 0 0; padding: 0; list-style: none; }
.mr-library__flags li { font-family: var(--mr-lib-mono); font-size: 11px; overflow-wrap: anywhere; }
.mr-library__reading-layout { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: clamp(40px, 7vw, 104px); padding-top: 48px; padding-bottom: 80px; }
.mr-library__side { min-width: 0; }
.mr-library__desktop-toc { position: sticky; top: 24px; max-height: calc(100dvh - 48px); overflow: auto; padding-right: 12px; scrollbar-width: thin; }
.mr-library__toc-title { margin: 0 0 16px; font-family: var(--mr-lib-body); font-size: 13px; letter-spacing: .06em; }
.mr-library__toc-list { margin: 0; padding: 0; list-style: none; }
.mr-library__toc-list li { margin: 0; }
.mr-library__toc-link { display: block; min-height: 36px; padding: 7px 0 7px 12px; border-left: 1px solid var(--mr-lib-line); color: var(--mr-lib-muted); font-size: 13px; line-height: 1.55; text-decoration: none; }
.mr-library__toc-list .toc-l3 .mr-library__toc-link { padding-left: 24px; font-size: 12px; }
.mr-library__toc-link:hover, .mr-library__toc-link[aria-current="location"] { border-left-color: var(--mr-lib-ink); color: var(--mr-lib-ink); font-weight: 700; }
.mr-library__toc-aux { margin: 20px 0 0; padding-top: 12px; border-top: 1px solid var(--mr-lib-line); font-size: 13px; }
.mr-library__mobile-toc { display: none; margin: 0 0 32px; border-top: 1px solid var(--mr-lib-ink); border-bottom: 1px solid var(--mr-lib-ink); }
.mr-library__mobile-toc summary { min-height: 52px; display: flex; align-items: center; justify-content: space-between; gap: 16px; font-weight: 700; }
.mr-library__mobile-toc summary::after { content: "展开"; font-size: 12px; font-weight: 400; }
.mr-library__mobile-toc[open] summary::after { content: "收起"; }
.mr-library__mobile-toc .mr-library__toc-list { padding-bottom: 20px; }
.mr-library__content { min-width: 0; }
.mr-library__takeaways { max-width: 76ch; margin: 0 0 56px; padding: 24px 0; border-top: 3px solid var(--mr-lib-ink); border-bottom: 1px solid var(--mr-lib-line); }
.mr-library__takeaways h2 { margin: 0 0 8px; font-family: var(--mr-lib-body); font-size: 14px; letter-spacing: .04em; }
.mr-library__takeaways-note { margin: 0 0 16px; color: var(--mr-lib-faint); font-size: 12px; }
.mr-library__takeaways p:not(.mr-library__takeaways-note) { margin: 12px 0; font-size: 17px; line-height: 1.75; }
.mr-library__prose { max-width: 74ch; font-size: 18px; line-height: 1.75; overflow-wrap: anywhere; }
.mr-library__prose h2, .mr-library__prose h3 { position: relative; scroll-margin-top: 32px; color: var(--mr-lib-ink); font-family: var(--mr-lib-display); font-weight: 600; }
.mr-library__prose h2 { margin: 64px 0 24px; padding-top: 24px; border-top: 1px solid var(--mr-lib-ink); font-size: 31px; line-height: 1.4; }
.mr-library__prose h2:first-child { margin-top: 0; }
.mr-library__prose h3 { margin: 40px 0 16px; font-size: 23px; line-height: 1.5; }
.mr-library__prose p { margin: 0 0 24px; }
.mr-library__prose strong { font-weight: 750; }
.mr-library__prose em { font-style: normal; font-weight: 600; }
.mr-library__prose ul, .mr-library__prose ol { margin: 0 0 24px; padding-left: 1.4em; }
.mr-library__prose li { margin-bottom: 10px; }
.mr-library__prose a { overflow-wrap: anywhere; }
.mr-library__prose :target { animation: mr-library-target 1.6s ease-out; }
@keyframes mr-library-target { from { background: var(--mr-lib-soft); } to { background: transparent; } }
.mr-library__figure { margin: 40px 0; padding: 20px 0; border-top: 1px solid var(--mr-lib-line); border-bottom: 1px solid var(--mr-lib-line); }
.mr-library__figure a { display: block; cursor: zoom-in; }
.mr-library__figure img { display: block; width: 100%; height: auto; background: var(--mr-lib-surface); }
.mr-library__figure figcaption { margin-top: 12px; color: var(--mr-lib-muted); font-size: 13px; line-height: 1.6; }
.mr-library__table-wrap { max-width: 100%; margin: 32px 0; overflow-x: auto; overscroll-behavior-inline: contain; border-top: 2px solid var(--mr-lib-ink); border-bottom: 1px solid var(--mr-lib-ink); -webkit-overflow-scrolling: touch; }
.mr-library__table-wrap table { width: 100%; min-width: 640px; border-collapse: collapse; font-size: 14px; line-height: 1.65; }
.mr-library__table-wrap th, .mr-library__table-wrap td { padding: 14px 12px; border-bottom: 1px solid var(--mr-lib-line); text-align: left; vertical-align: top; overflow-wrap: anywhere; }
.mr-library__table-wrap th { background: var(--mr-lib-soft); font-size: 13px; font-weight: 700; }
.mr-library__table-wrap tr:last-child td { border-bottom: 0; }
.mr-library__table-wrap .num { font-family: var(--mr-lib-mono); }
.mr-library__back-section { max-width: 74ch; margin-top: 64px; padding-top: 32px; border-top: 3px solid var(--mr-lib-ink); }
.mr-library__back-section h2 { margin: 0 0 24px; font-family: var(--mr-lib-display); font-size: 30px; line-height: 1.4; }
.mr-library__back-section h3 { margin: 28px 0 12px; font-size: 16px; }
.mr-library__back-section p, .mr-library__back-section li { font-size: 15px; line-height: 1.75; }
.mr-library__back-section li { margin-bottom: 12px; }
.mr-library__source-intro { max-width: 74ch; color: var(--mr-lib-muted); }
.mr-library__related-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px 32px; margin: 0; padding: 0; list-style: none; }
.mr-library__related-list li { padding: 16px 0; border-top: 1px solid var(--mr-lib-line); }
.mr-library__related-list a { font-family: var(--mr-lib-display); font-size: 18px; line-height: 1.55; text-decoration: none; }
.mr-library__anchor-copy { margin-left: 10px; border: 0; padding: 4px; background: transparent; color: var(--mr-lib-muted); font-family: var(--mr-lib-body); font-size: 11px; vertical-align: middle; }
.mr-library__return-reading { position: fixed; z-index: 35; right: 24px; bottom: 24px; max-width: calc(100vw - 48px); box-shadow: 0 4px 20px rgba(8,45,79,.18); }
.mr-library__dialog { width: min(1200px, calc(100% - 32px)); max-width: none; max-height: calc(100dvh - 32px); border: 0; padding: 0; background: var(--mr-lib-surface); color: var(--mr-lib-ink); }
.mr-library__dialog::backdrop { background: rgba(8,45,79,.82); }
.mr-library__dialog-bar { display: flex; align-items: center; justify-content: space-between; gap: 16px; min-height: 56px; padding: 8px 16px; border-bottom: 1px solid var(--mr-lib-line); }
.mr-library__dialog-close { min-width: 44px; min-height: 44px; border: 1px solid var(--mr-lib-ink); background: transparent; color: var(--mr-lib-ink); }
.mr-library__dialog img { display: block; width: 100%; max-height: calc(100dvh - 120px); object-fit: contain; }
.mr-library__dialog--actual { overflow: auto; }
.mr-library__dialog--actual img { width: auto; max-width: none; min-width: 900px; max-height: none; }
.mr-library__dialog--actual .mr-library__dialog-bar { position: sticky; top: 0; left: 0; z-index: 2; background: var(--mr-lib-surface); }
.mr-library__dialog-caption { margin: 0; padding: 12px 16px; font-size: 13px; }
.mr-library__mobile-actions { display: none; }
/* Production-shell resets: scoped wins over the legacy library/global selectors. */
.mr-library .library-content { max-width: none; margin: 0; padding: 0; border: 0; background: transparent; }
.mr-library .report-head { position: static; z-index: auto; margin: 0; }
.mr-library .mr-library__report-hero { padding-top: clamp(40px, 6vw, 88px); padding-bottom: 48px; }
.mr-library .mr-library__track-nav span { white-space: normal; overflow-wrap: anywhere; }
.mr-library .mr-library__mobile-toc { padding: 0; border: 0; border-top: 1px solid var(--mr-lib-ink); border-bottom: 1px solid var(--mr-lib-ink); border-radius: 0; background: transparent; box-shadow: none; }
.mr-library .mr-library__mobile-toc summary { padding: 0; border: 0; background: transparent; color: var(--mr-lib-ink); font-size: 14px; }
.mr-library .mr-library__report-summary { margin: 28px 0 0; color: var(--mr-lib-muted); font-size: 19px; line-height: 1.75; }
.mr-library .mr-library__toc-link { border: 0; border-left: 1px solid var(--mr-lib-line); border-radius: 0; background: transparent; box-shadow: none; }
.mr-library .chip, .mr-library .tag { padding: 0; border: 0; border-bottom: 1px solid var(--mr-lib-line); border-radius: 0; background: transparent; color: var(--mr-lib-muted); box-shadow: none; }
.mr-library .chip:hover { background: transparent; color: var(--mr-lib-ink); }
.mr-library .mr-library__button, .mr-library a.mr-library__button { padding: 10px 18px; border: 1px solid var(--mr-lib-ink); border-radius: 0; background: var(--mr-lib-ink); color: var(--mr-lib-paper); box-shadow: none; }
.mr-library a.mr-library__button--secondary { background: transparent; color: var(--mr-lib-ink); }
.mr-library .mr-library__text-button { padding: 8px 0; border: 0; border-bottom: 1px solid var(--mr-lib-ink); border-radius: 0; background: transparent; color: var(--mr-lib-ink); box-shadow: none; }
@media (max-width: 1100px) {
  .mr-library__filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mr-library__filters input { grid-column: 1 / -1; }
  .mr-library__filters .mr-library__sort { grid-column: auto; }
  .mr-library__method-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .mr-library__track-nav { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mr-library__reading-layout { grid-template-columns: minmax(0, 1fr); }
  .mr-library__side { display: none; }
  .mr-library__mobile-toc { display: block; }
  .mr-library__report-grid { grid-template-columns: 200px minmax(0, 1fr); gap: 48px; }
}
@media (max-width: 760px) {
  .mr-library { font-size: 16px; padding-bottom: calc(64px + env(safe-area-inset-bottom)); }
  .mr-library__shell { padding: 0 20px; }
  .mr-library__utility { flex-direction: column; align-items: flex-start; justify-content: center; gap: 2px; min-height: 56px; padding: 10px 0; }
  .mr-library__utility > a { white-space: nowrap; font-size: 12px; }
  .mr-library__utility-meta { max-width: none; overflow: visible; font-size: 11px; white-space: normal; text-overflow: clip; line-height: 1.4; text-align: left; }
  .mr-library__index-hero { grid-template-columns: minmax(0, 1fr); gap: 48px; padding-top: 40px; padding-bottom: 40px; }
  .mr-library__display { font-size: 43px; line-height: 1.16; }
  .mr-library__lede { margin-top: 20px; font-size: 16px; }
  .mr-library__flagship h2 { font-size: 28px; }
  .mr-library__section { padding: 40px 0; }
  .mr-library__section-head { display: block; }
  .mr-library__section-note { margin-top: 12px; }
  .mr-library__discovery { grid-template-columns: minmax(0, 1fr); gap: 28px; }
  .mr-library__filters { grid-template-columns: minmax(0, 1fr); }
  .mr-library__filters input, .mr-library__filters .mr-library__sort { grid-column: auto; }
  .mr-library__filters input, .mr-library__filters select, .mr-library__filters button { min-height: 48px; }
  .mr-library__facet-links a { min-height: 44px; }
  .mr-library__recent { grid-template-columns: minmax(0, 1fr); }
  .mr-library__recent-item { grid-template-columns: 42px minmax(0, 1fr); }
  .mr-library__track-nav { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .mr-library__track-nav a { min-height: 88px; }
  .mr-library__track-group { grid-template-columns: minmax(0, 1fr); gap: 24px; padding: 32px 0; }
  .mr-library .report-item { grid-template-columns: 40px minmax(0, 1fr); gap: 12px; padding: 20px 0; }
  .mr-library .report-title { font-size: 19px; }
  .mr-library .report-actions { grid-column: 2; text-align: left; }
  .mr-library .report-actions a { margin: 0 16px 0 0; min-height: 44px; }
  .mr-library__method-grid { grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .mr-library__method-grid > div { padding-top: 12px; border-top: 1px solid var(--mr-lib-line); }
  .mr-library__footer { display: block; padding-bottom: 24px; }
  .mr-library__report-hero { padding-top: 32px; padding-bottom: 36px; }
  .mr-library .mr-library__report-hero { padding-top: 32px; padding-bottom: 36px; }
  .mr-library__report-grid { grid-template-columns: minmax(0, 1fr); grid-template-areas: "narrative" "meta"; gap: 32px; }
  .mr-library__report-title { max-width: none; font-size: 35px; line-height: 1.28; }
  .mr-library__report-summary { margin-top: 20px; font-size: 17px; line-height: 1.75; }
  .mr-library .mr-library__report-summary { margin: 20px 0 0; font-size: 17px; line-height: 1.75; }
  .mr-library__publication-meta { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
  .mr-library__publication-meta div { margin: 0; padding: 0 0 12px; }
  .mr-library__publication-meta div:first-child { grid-column: 1 / -1; }
  .mr-library__tags { margin-top: 24px; }
  .mr-library .chip { min-height: 40px; }
  .mr-library__report-actions { gap: 12px 16px; }
  .mr-library__report-actions .mr-library__button { min-height: 48px; }
  .mr-library .mr-library__report-actions .mr-library__button { min-height: 48px; }
  .mr-library__reading-layout { padding-top: 32px; padding-bottom: 48px; }
  .mr-library__takeaways { margin-bottom: 32px; padding: 20px 0; }
  .mr-library__takeaways p:not(.mr-library__takeaways-note) { font-size: 16px; }
  .mr-library__prose { font-size: 17px; line-height: 1.75; }
  .mr-library__prose h2 { margin: 48px 0 20px; padding-top: 20px; font-size: 27px; scroll-margin-top: 20px; }
  .mr-library__prose h3 { font-size: 21px; }
  .mr-library__figure { margin: 32px -20px; padding: 16px 0; }
  .mr-library__figure figcaption { padding: 0 20px; }
  .mr-library__table-wrap { margin: 28px 0; }
  .mr-library__table-wrap table { min-width: 600px; font-size: 13px; }
  .mr-library__back-section { margin-top: 48px; }
  .mr-library__related-list { grid-template-columns: minmax(0, 1fr); }
  .mr-library__return-reading { right: 16px; bottom: calc(72px + env(safe-area-inset-bottom)); }
  .mr-library__mobile-actions { position: fixed; z-index: 30; inset: auto 0 0; display: grid; grid-template-columns: 1fr 1fr; padding: 8px 16px calc(8px + env(safe-area-inset-bottom)); border-top: 1px solid var(--mr-lib-ink); background: var(--mr-lib-surface); }
  .mr-library__mobile-actions a { min-height: 44px; display: flex; align-items: center; justify-content: center; font-size: 14px; font-weight: 700; text-decoration: none; }
  .mr-library__mobile-actions a + a { border-left: 1px solid var(--mr-lib-line); }
}
@media (prefers-reduced-motion: reduce) {
  .mr-library *, .mr-library *::before, .mr-library *::after { scroll-behavior: auto !important; animation: none !important; transition: none !important; }
}
@media print {
  .mr-library { background: var(--mr-lib-surface); }
  .mr-library__progress, .mr-library__side, .mr-library__mobile-toc, .mr-library__mobile-actions, .mr-library__report-actions, .mr-library__return-reading, .mr-library__anchor-copy { display: none !important; }
  .mr-library__report-grid, .mr-library__reading-layout { display: block; }
  .mr-library__publication-meta { margin: 24px 0; }
  .mr-library__prose { max-width: none; }
  .mr-library__figure, .mr-library__table-wrap { break-inside: avoid; }
}
"""
LIBRARY_JS = r"""
(() => {
  'use strict';
  const root = document.querySelector('.mr-library--report');
  if (!root) return;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const progress = root.querySelector('.mr-library__progress');
  const progressBar = root.querySelector('.mr-library__progress-bar');
  const tocLinks = Array.from(root.querySelectorAll('.mr-library__toc-link[href^="#"]'));
  const headings = tocLinks.map(link => document.getElementById(link.hash.slice(1))).filter(Boolean);
  let ticking = false;
  let savedPosition = null;
  let savedTrigger = null;
  function updateReadingState() {
    const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const ratio = Math.min(1, Math.max(0, window.scrollY / max));
    if (progressBar) progressBar.style.transform = `scaleX(${ratio})`;
    let current = null;
    for (const heading of headings) { if (heading.getBoundingClientRect().top <= 140) current = heading; else break; }
    tocLinks.forEach(link => { if (current && link.hash === `#${current.id}`) link.setAttribute('aria-current', 'location'); else link.removeAttribute('aria-current'); });
    ticking = false;
  }
  function requestReadingState() { if (!ticking) { ticking = true; window.requestAnimationFrame(updateReadingState); } }
  if (progress) progress.hidden = false;
  window.addEventListener('scroll', requestReadingState, { passive: true });
  window.addEventListener('resize', requestReadingState, { passive: true });
  updateReadingState();
  async function copyText(text, feedback) {
    try {
      if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
      else {
        const field = document.createElement('textarea'); field.value = text; field.setAttribute('readonly', ''); field.style.position = 'fixed'; field.style.opacity = '0'; document.body.appendChild(field); field.select();
        const copied = document.execCommand('copy'); field.remove(); if (!copied) throw new Error('copy unavailable');
      }
      if (feedback) feedback.textContent = '链接已复制';
    } catch (_) { if (feedback) feedback.textContent = '无法自动复制，请从地址栏复制链接'; }
  }
  root.querySelectorAll('[data-copy-link]').forEach(button => { button.hidden = false; button.addEventListener('click', () => copyText(window.location.href, root.querySelector('[data-copy-feedback]'))); });
  root.querySelectorAll('.mr-library__prose h2[id], .mr-library__prose h3[id]').forEach(heading => {
    const button = document.createElement('button'); button.type = 'button'; button.className = 'mr-library__anchor-copy'; button.textContent = '复制本节链接'; button.setAttribute('aria-label', `复制 ${heading.textContent} 的链接`);
    button.addEventListener('click', () => { const url = `${window.location.origin}${window.location.pathname}#${heading.id}`; copyText(url, root.querySelector('[data-copy-feedback]')); button.textContent = '已复制'; window.setTimeout(() => { button.textContent = '复制本节链接'; }, 1600); });
    heading.appendChild(button);
  });
  const returnButton = root.querySelector('[data-return-reading]');
  root.querySelectorAll('a[href^="#"]').forEach(link => { link.addEventListener('click', () => { savedPosition = window.scrollY; savedTrigger = link; if (returnButton && link.hash !== '#mr-report-top') returnButton.hidden = false; const details = link.closest('details'); if (details) details.open = false; }); });
  if (returnButton) returnButton.addEventListener('click', () => { if (savedPosition !== null) window.scrollTo({ top: savedPosition, behavior: reducedMotion ? 'auto' : 'smooth' }); returnButton.hidden = true; if (savedTrigger) savedTrigger.focus({ preventScroll: true }); });
  const dialog = root.querySelector('.mr-library__dialog');
  if (dialog && typeof dialog.showModal === 'function') {
    const dialogImage = dialog.querySelector('img'); const dialogCaption = dialog.querySelector('.mr-library__dialog-caption'); const close = dialog.querySelector('.mr-library__dialog-close:not([data-dialog-zoom])'); const zoom = dialog.querySelector('[data-dialog-zoom]'); let imageTrigger = null;
    root.querySelectorAll('a[data-image-zoom]').forEach(link => { link.addEventListener('click', event => { const image = link.querySelector('img'); if (!image) return; event.preventDefault(); imageTrigger = link; dialogImage.src = link.href; dialogImage.alt = image.alt; dialogCaption.textContent = image.alt; dialog.classList.remove('mr-library__dialog--actual'); zoom.textContent = '原始尺寸'; dialog.showModal(); }); });
    zoom.addEventListener('click', () => { const actual = dialog.classList.toggle('mr-library__dialog--actual'); zoom.textContent = actual ? '适应宽度' : '原始尺寸'; dialog.scrollLeft = 0; dialog.scrollTop = 0; });
    close.addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
    dialog.addEventListener('close', () => { dialogImage.src = ''; if (imageTrigger) imageTrigger.focus(); });
  }
})();
"""
