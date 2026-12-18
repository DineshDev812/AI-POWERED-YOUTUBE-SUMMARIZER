import React, { useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

function renderInline(text, keyPrefix) {
  const tokens = /(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\*\*(.+?)\*\*|__(.+?)__|\*(.+?)\*|_(.+?)_|`([^`]+)`)/g;
  const nodes = [];
  let last = 0;
  let match;
  let index = 0;
  while ((match = tokens.exec(text))) {
    if (match.index > last) nodes.push(text.slice(last, match.index));
    const key = `${keyPrefix}-${index++}`;
    if (match[2]) nodes.push(<a key={key} href={match[3]} target="_blank" rel="noopener noreferrer">{match[2]}</a>);
    else if (match[4] || match[5]) nodes.push(<strong key={key}>{match[4] || match[5]}</strong>);
    else if (match[6] || match[7]) nodes.push(<em key={key}>{match[6] || match[7]}</em>);
    else nodes.push(<code key={key}>{match[8]}</code>);
    last = tokens.lastIndex;
  }
  if (last < text.length) nodes.push(text.slice(last));
  return nodes;
}

function MarkdownSummary({ content }) {
  const lines = String(content || '').replace(/\r\n?/g, '\n').split('\n');
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (/^```/.test(line.trim())) {
      const code = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i].trim())) code.push(lines[i++]);
      if (i < lines.length) i++;
      blocks.push(<pre key={`code-${i}`}><code>{code.join('\n')}</code></pre>);
      continue;
    }
    const heading = line.match(/^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (heading) {
      const level = Math.min(heading[1].length + 1, 6);
      const Tag = `h${level}`;
      blocks.push(<Tag key={`heading-${i}`}>{renderInline(heading[2], `h-${i}`)}</Tag>);
      i++;
      continue;
    }
    if (/^\s*(---+|\*\*\*+|___+)\s*$/.test(line)) { blocks.push(<hr key={`hr-${i++}`} />); continue; }
    const listMatch = line.match(/^\s*([-*+] |\d+[.)] )(.*)$/);
    if (listMatch) {
      const ordered = /^\s*\d/.test(line);
      const items = [];
      while (i < lines.length) {
        const item = lines[i].match(/^\s*([-*+] |\d+[.)] )(.*)$/);
        if (!item || /^\s*\d/.test(lines[i]) !== ordered) break;
        const text = [item[2]];
        i++;
        while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s{0,3}([-*+] |\d+[.)] )/.test(lines[i])) text.push(lines[i++].trim());
        items.push(<li key={`li-${i}`}>{renderInline(text.join(' '), `li-${i}`)}</li>);
      }
      const Tag = ordered ? 'ol' : 'ul';
      blocks.push(<Tag key={`list-${i}`}>{items}</Tag>);
      continue;
    }
    const paragraph = [line.trim()];
    i++;
    while (i < lines.length && lines[i].trim() && !/^\s{0,3}(#{1,6}\s|[-*+] |\d+[.)] |```|---+$|\*\*\*+$|___+$)/.test(lines[i])) paragraph.push(lines[i++].trim());
    blocks.push(<p key={`p-${i}`}>{renderInline(paragraph.join(' '), `p-${i}`)}</p>);
  }
  return <div className="markdown-content">{blocks}</div>;
}

function App() {
  const [tab, setTab] = useState('YouTube');
  const [url, setUrl] = useState('');
  const [file, setFile] = useState(null);
  const [results, setResults] = useState({ YouTube: null, PDF: null });
  const [thumbnail, setThumbnail] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [notice, setNotice] = useState('');
  const busyRef = useRef(false);
  const copyTimer = useRef(null);
  const noticeTimer = useRef(null);

  async function request(path, options) {
    if (!apiBase) throw new Error('The backend URL is not configured. Set VITE_API_BASE_URL in the frontend environment.');
    const response = await fetch(`${apiBase}${path}`, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Request failed. Please try again.');
    return data;
  }

  async function processRequest(action) {
    if (busyRef.current) return;
    busyRef.current = true;
    setError(''); setNotice(''); setBusy(true); setCopied(false);
    try { await action(); }
    catch (err) { setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.'); }
    finally { busyRef.current = false; setBusy(false); }
  }

  async function submitYoutube(event) {
    event.preventDefault();
    await processRequest(async () => {
      const data = await request('/api/youtube', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url }) });
      setResults(current => ({ ...current, YouTube: data.summary })); setThumbnail(data.thumbnail_url || null);
    });
  }

  async function submitPdf(event) {
    event.preventDefault();
    if (!file) return;
    await processRequest(async () => {
      const body = new FormData(); body.append('file', file);
      const data = await request('/api/pdf', { method: 'POST', body });
      setResults(current => ({ ...current, PDF: data.summary }));
    });
  }

  async function copySummary() {
    const text = String(summary || '');
    if (!text.trim()) { setError('There is no summary to copy yet.'); return; }
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(text);
      else {
        const textarea = document.createElement('textarea');
        textarea.value = text; textarea.setAttribute('readonly', '');
        textarea.style.position = 'fixed'; textarea.style.opacity = '0';
        document.body.appendChild(textarea); textarea.select();
        const successful = document.execCommand('copy'); textarea.remove();
        if (!successful) throw new Error('Copy command was not available.');
      }
      setCopied(true); setNotice('Summary copied to clipboard.');
      window.clearTimeout(copyTimer.current); window.clearTimeout(noticeTimer.current);
      copyTimer.current = window.setTimeout(() => setCopied(false), 2200);
      noticeTimer.current = window.setTimeout(() => setNotice(''), 3000);
    } catch {
      setError('Could not copy the summary. Check your browser clipboard permissions and try again.');
    }
  }

  const summary = results[tab];
  const isYoutube = tab === 'YouTube';
  const fileSize = file ? (file.size < 1024 * 1024 ? `${Math.max(1, Math.round(file.size / 1024))} KB` : `${(file.size / (1024 * 1024)).toFixed(1)} MB`) : '';
  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#workspace" aria-label="Clarity home"><span className="brand-mark" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 4.75A1.75 1.75 0 0 1 6.75 3h10.5A1.75 1.75 0 0 1 19 4.75v14.5A1.75 1.75 0 0 1 17.25 21H6.75A1.75 1.75 0 0 1 5 19.25V4.75Z"/><path d="M8.5 8h7M8.5 12h7M8.5 16h4"/></svg></span><span className="brand-name">clarity<span className="brand-dot">.</span><small>AI WORKSPACE</small></span></a>
      <div className="nav-label">WORKSPACE</div><nav className="side-nav" aria-label="Summarizers">
        <button className={`nav-item ${isYoutube ? 'active' : ''}`} type="button" aria-current={isYoutube ? 'page' : undefined} onClick={() => { setTab('YouTube'); setError(''); setNotice(''); setCopied(false); }}><span className="nav-icon youtube-icon">▶</span><span>YouTube</span>{isYoutube && <span className="nav-indicator" />}</button>
        <button className={`nav-item ${!isYoutube ? 'active' : ''}`} type="button" aria-current={!isYoutube ? 'page' : undefined} onClick={() => { setTab('PDF'); setError(''); setNotice(''); setCopied(false); }}><span className="nav-icon pdf-icon">▤</span><span>PDF documents</span>{!isYoutube && <span className="nav-indicator" />}</button>
      </nav>
      <div className="sidebar-bottom"><div className="about-card"><span className="about-sparkle">✦</span><h3>Less watching.<br/>More understanding.</h3><p>Turn long-form content into clear, useful insights.</p></div><div className="sidebar-footer"><span className="status-dot"/>Private workspace</div></div>
    </aside>
    <main className="main-area" id="workspace">
      <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <strong>{isYoutube ? 'YouTube summarizer' : 'PDF summarizer'}</strong></div><div className="topbar-badge"><span className="status-dot"/> AI-powered insights</div></header>
      <div className="workspace-content">
        <section className="welcome"><div className="welcome-copy"><div className="eyebrow"><span className="eyebrow-line"/>YOUR CONTENT, MADE CLEAR</div><h1>Turn information<br className="desktop-break"/> into <span>understanding.</span></h1><p>Summarize videos and documents into the ideas that matter.</p></div><div className="welcome-art" aria-hidden="true"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-core"><span>✦</span></div><div className="art-chip chip-one">Aa</div><div className="art-chip chip-two">▶</div><div className="art-chip chip-three">✧</div></div></section>
        <section className="tool-switch" aria-label="Choose a summarizer"><button type="button" className={isYoutube ? 'selected' : ''} onClick={() => { setTab('YouTube'); setError(''); setNotice(''); setCopied(false); }}><span className="switch-icon youtube-icon">▶</span>YouTube video</button><button type="button" className={!isYoutube ? 'selected' : ''} onClick={() => { setTab('PDF'); setError(''); setNotice(''); setCopied(false); }}><span className="switch-icon pdf-icon">▤</span>PDF document</button></section>
        <section className="input-card"><div className="input-card-heading"><span className={`tool-icon ${isYoutube ? 'youtube-icon' : 'pdf-icon'}`}>{isYoutube ? '▶' : '▤'}</span><div><h2>{isYoutube ? 'Summarize YouTube videos' : 'Summarize a PDF document'}</h2><p>{isYoutube ? 'Get the key ideas from any video with subtitles.' : 'Pull the important details from a document in seconds.'}</p></div></div>
          {isYoutube ? <form onSubmit={submitYoutube}><label htmlFor="youtube-url">YouTube video link</label><div className="url-field"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 13.5 14 10.5M8.2 15.8l-1.1 1.1a3.2 3.2 0 0 1-4.5-4.5l4-4a3.2 3.2 0 0 1 4.5 0M15.8 8.2l1.1-1.1a3.2 3.2 0 0 1 4.5 4.5l-4 4a3.2 3.2 0 0 1-4.5 0"/></svg><input id="youtube-url" type="url" required value={url} onChange={e => setUrl(e.target.value)} placeholder="https://www.youtube.com/watch?v=..."/></div><div className="form-hint"><span>ⓘ</span> Paste a link to a YouTube video with captions</div><button className="generate-button" type="submit" disabled={busy}>{busy && <span className="spinner" aria-hidden="true"/>}{busy ? 'Analyzing video...' : <>Generate summary <span aria-hidden="true">↗</span></>}</button></form> : <form onSubmit={submitPdf}><input id="pdf" className="visually-hidden" type="file" accept="application/pdf,.pdf" onChange={e => setFile(e.target.files?.[0] || null)}/><label className={`drop-zone ${file ? 'has-file' : ''}`} htmlFor="pdf" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); const dropped = e.dataTransfer.files?.[0]; if (dropped && (dropped.type === 'application/pdf' || dropped.name.toLowerCase().endsWith('.pdf'))) setFile(dropped); else setError('Please choose a PDF file.'); }}><span className="upload-icon">{file ? '✓' : '↑'}</span><span className="drop-copy">{file ? <><strong>{file.name}</strong><small>{fileSize} · PDF document</small></> : <><strong>Drop your PDF here, or <span>browse files</span></strong><small>PDF format · Select a document from your device</small></>}</span></label><button className="generate-button" type="submit" disabled={!file || busy}>{busy && <span className="spinner" aria-hidden="true"/>}{busy ? 'Analyzing document...' : <>Generate summary <span aria-hidden="true">↗</span></>}</button></form>}</section>
        {error && <div className="error" role="alert"><span>!</span>{error}</div>}{notice && <div className="success" role="status"><span>✓</span>{notice}</div>}
        {tab === 'YouTube' && summary && thumbnail && <img className="thumbnail" src={thumbnail} alt="YouTube video thumbnail" onError={e => { if (!e.currentTarget.dataset.fallback) { e.currentTarget.dataset.fallback = 'true'; e.currentTarget.src = thumbnail.replace('maxresdefault', 'hqdefault'); } }}/>}
        {summary ? <section className="summary" aria-labelledby="summary-heading"><div className="summary-header"><div className="summary-title"><span className="summary-check">✓</span><div><div className="section-overline">YOUR INSIGHTS</div><h2 id="summary-heading">Generated summary</h2></div></div><button className="copy" type="button" onClick={copySummary}><span aria-hidden="true">{copied ? '✓' : '▣'}</span>{copied ? 'Copied!' : 'Copy summary'}</button></div><div className="summary-box"><MarkdownSummary content={summary}/></div></section> : <section className={`empty-state ${busy ? 'is-loading' : ''}`} aria-live="polite"><span className="empty-icon">{busy ? <span className="spinner dark"/> : '✦'}</span><h2>{busy ? 'Finding the key ideas' : 'Your summary will appear here'}</h2><p>{busy ? 'We’re reading through your content and organizing the important points.' : 'Start with a video link or PDF above. Your insights will be ready here.'}</p></section>}
        <footer className="page-footer"><span>Built for clearer thinking.</span><span>YOUR CONTENT STAYS YOURS <i className="status-dot"/></span></footer>
      </div>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
