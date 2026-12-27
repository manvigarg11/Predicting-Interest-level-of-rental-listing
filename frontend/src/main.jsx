import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, ArrowDownToLine, ArrowRight, BarChart3, Bath, BedDouble,
  Building2, Calculator, CheckCircle2, ChevronLeft, ChevronRight, CircleHelp,
  Database, History, Home, House, Layers3, LoaderCircle, MapPin, Menu,
  RefreshCw, Search, SlidersHorizontal, Square, Trash2, TrendingUp, X,
} from 'lucide-react'
import './styles.css'

const money = (value) => value == null ? '—' : new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
}).format(value)
const number = (value) => value == null ? '—' : new Intl.NumberFormat('en-IN').format(value)
const day = (value) => value ? new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'
const nav = [
  { key: 'estimate', label: 'Rent estimator', icon: Calculator },
  { key: 'market', label: 'Market insights', icon: BarChart3 },
  { key: 'models', label: 'Model performance', icon: Activity },
  { key: 'history', label: 'Prediction history', icon: History },
]

async function request(path, options) {
  const response = await fetch(path, options)
  if (response.status === 204) return null
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.detail
    throw new Error(typeof detail === 'string' ? detail : Array.isArray(detail)
      ? detail.map(item => item.msg).join('; ') : 'Something went wrong. Please try again.')
  }
  return body
}

function Sidebar({ active, setActive, open, setOpen }) {
  return <>
    {open && <button className="mobile-overlay" aria-label="Close navigation" onClick={() => setOpen(false)} />}
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <a className="brand" href="#" onClick={e => { e.preventDefault(); setActive('estimate'); setOpen(false) }}>
        <span className="brand-icon"><House size={24} strokeWidth={2.4}/></span>
        <span>Rent<span className="brand-accent">IQ</span><small>Rental intelligence</small></span>
      </a>
      <button className="mobile-close" onClick={() => setOpen(false)} aria-label="Close navigation"><X size={20}/></button>
      <div className="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">
        {nav.map(({ key, label, icon: Icon }) => <button key={key} className={`nav-item ${key === active ? 'selected' : ''}`} aria-current={key === active ? 'page' : undefined} onClick={() => { setActive(key); setOpen(false) }}><Icon size={19}/><span>{label}</span>{key === active && <ChevronRight size={15} className="nav-arrow"/>}</button>)}
      </nav>
      <div className="sidebar-bottom">
        <div className="dataset-card"><Database size={18}/><div><strong>Historical dataset</strong><span>Indian rental listings · 2022</span></div></div>
        <div className="side-note"><CircleHelp size={15}/><span>Estimates are educational, not live market quotes.</span></div>
      </div>
    </aside>
  </>
}

function Metric({ icon: Icon, label, value, detail, tone = 'teal' }) {
  return <div className="metric-card"><div className={`metric-icon ${tone}`}><Icon size={19}/></div><div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-detail">{detail}</div></div></div>
}

function Panel({ title, sub, action, children, className = '' }) {
  return <section className={`panel ${className}`}><div className="panel-heading"><div><h2>{title}</h2>{sub && <p>{sub}</p>}</div>{action}</div>{children}</section>
}

function CityBars({ cities, select, compact = false }) {
  const sorted = [...cities].sort((a,b) => b.median_rent - a.median_rent)
  const max = Math.max(1, ...sorted.map(city => city.median_rent))
  return <div className={`city-bars ${compact ? 'compact' : ''}`}>
    {sorted.map(city => <div className={`city-row ${city.city === select ? 'city-current' : ''}`} key={city.city}>
      <div className="city-line"><span>{city.city}</span><strong>{money(city.median_rent)}</strong></div>
      <div className="bar-track"><div className="bar-fill" style={{width: `${city.median_rent / max * 100}%`}} /></div>
      {!compact && <span className="bar-meta">{number(city.count)} listings</span>}
    </div>)}
  </div>
}

function SegmentedBars({ rows, total }) {
  const colors = ['#137c6e', '#a4c9ba', '#dbe8db', '#c2d4d5', '#e7be75', '#b4a6d0']
  return <div className="segmented">
    <div className="segmented-track" aria-hidden="true">{rows.map((item, index) => <div key={item.name} style={{width: `${item.count/total*100}%`, background: colors[index % colors.length]}}/>)}</div>
    {rows.map((item, index) => <div className="legend-row" key={item.name}><span className="legend-dot" style={{ background: colors[index % colors.length] }}/><span>{item.name}</span><strong>{number(item.count)}</strong><small>{Math.round(item.count / total * 100)}%</small></div>)}
  </div>
}

function defaultForm(data) {
  const city = data.localities.Mumbai ? 'Mumbai' : data.cities[0].city
  const locations = data.localities[city] || []
  return { city, locality: locations.includes('Bandra West') ? 'Bandra West' : locations[0] || '',
    furnishing: data.furnishing.includes('Semi-Furnished') ? 'Semi-Furnished' : data.furnishing[0],
    bhk: '2', size: '1000', bathrooms: '2' }
}

function Estimate({ info, history, form, setForm, result, setResult, refresh, setActive }) {
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const city = info.cities.find(x => x.city === form.city)
  const selected = info.metrics.find(x => x.name === info.selected_model)
  const change = (key, value) => { setError(''); setResult(null); setForm(old => ({ ...old, [key]: value, ...(key === 'city' ? { locality: info.localities[value]?.[0] || '' } : {}) })) }
  const submit = async e => {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const payload = {...form, bhk: Number(form.bhk), size: Number(form.size), bathrooms: Number(form.bathrooms)}
      const output = await request('/api/predict', { method:'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload) })
      setResult(output)
      await refresh()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <>
    <header className="page-heading"><div><div className="eyebrow"><span/> RENT ESTIMATOR</div><h1>Find a fair rent estimate.</h1><p>Enter property details to estimate monthly rent using your trained model.</p></div><div className="date-label"><Database size={16}/> {day(info.dataset_start)} – {day(info.dataset_end)}</div></header>
    <div className="metrics-grid">
      <Metric icon={Building2} label="Rental listings" value={number(info.source_rows)} detail={`${info.cities.length} Indian cities`} />
      <Metric icon={TrendingUp} label="Median monthly rent" value={money(info.median_rent)} detail="Modeling dataset" tone="gold"/>
      <Metric icon={Activity} label="Holdout MAE" value={money(selected?.mae)} detail={info.selected_model} tone="blue"/>
    </div>
    <div className="estimate-grid">
      <Panel title="Property details" sub="Choose the characteristics of your rental property." action={<SlidersHorizontal className="muted" size={19}/>}>
        <form onSubmit={submit} className="property-form">
          <div className="form-row">
            <label><span><MapPin size={15}/> City</span><select aria-label="City" value={form.city} onChange={e => change('city', e.target.value)} required>{info.cities.map(x => <option key={x.city}>{x.city}</option>)}</select></label>
            <label><span><Home size={15}/> Locality</span><select aria-label="Locality" value={form.locality} onChange={e => change('locality', e.target.value)} required>{(info.localities[form.city] || []).map(x => <option key={x}>{x}</option>)}</select></label>
          </div>
          <div className="form-row">
            <label><span><BedDouble size={15}/> Bedrooms (BHK)</span><input type="number" min={info.bounds.bhk[0]} max={info.bounds.bhk[1]} step="1" value={form.bhk} onChange={e => change('bhk',e.target.value)} required/></label>
            <label><span><Bath size={15}/> Bathrooms</span><input type="number" min={info.bounds.bathrooms[0]} max={info.bounds.bathrooms[1]} step="1" value={form.bathrooms} onChange={e => change('bathrooms',e.target.value)} required/></label>
          </div>
          <div className="form-row">
            <label><span><Square size={15}/> Property size (sq ft)</span><input type="number" min={info.bounds.size[0]} max={info.bounds.size[1]} step="any" value={form.size} onChange={e => change('size',e.target.value)} required/></label>
            <label><span><Layers3 size={15}/> Furnishing status</span><select aria-label="Furnishing status" value={form.furnishing} onChange={e => change('furnishing',e.target.value)} required>{info.furnishing.map(x => <option key={x}>{x}</option>)}</select></label>
          </div>
          {error && <div className="error" role="alert">{error}</div>}
          <button type="submit" className="primary-button" disabled={busy}>{busy ? <LoaderCircle className="spin" size={19}/> : <Calculator size={19}/>} {busy ? 'Estimating…' : 'Estimate monthly rent'} <ArrowRight size={19} className="button-arrow"/></button>
        </form>
      </Panel>
      <section className="result-panel" aria-live="polite">
        <div className="result-head"><div className="result-icon"><House size={25}/></div><span className="result-status"><span/> {result ? 'Prediction saved' : 'Model ready'}</span></div>
        <p className="result-label">Estimated monthly rent</p>
        <div className="result-value">{result ? money(result.estimated_rent) : '—'}</div>
        <p className="result-place">{result ? `${result.bhk} BHK · ${number(result.size)} sq ft · ${result.locality}, ${result.city}` : 'Complete the form to calculate an estimate.'}</p>
        <div className="result-divider"/>
        <div className="result-comparison"><span>City median {result ? `· ${result.city}` : `· ${form.city}`}</span><strong>{money(result?.city_median ?? city?.median_rent)}</strong></div>
        {result && <div className="result-comparison"><span>Locality median ({result.locality_count} listings)</span><strong>{money(result.locality_median)}</strong></div>}
        <div className="result-comparison"><span>Holdout mean absolute error</span><strong>{money(result?.holdout_mae ?? selected?.mae)}</strong></div>
        <div className="result-foot"><CircleHelp size={16}/><span>Based on historical 2022 data. Actual current rent may differ substantially.</span></div>
      </section>
    </div>
    <div className="bottom-grid">
      <Panel title="Rent across cities" sub="Median monthly rent from the modeling data" action={<button className="text-button" onClick={() => setActive('market')}>Explore <ArrowRight size={14}/></button>}>
        <CityBars cities={info.cities} select={form.city} compact/>
      </Panel>
      <Panel title="Recent predictions" sub="Your latest saved estimates" action={<button className="text-button" onClick={() => setActive('history')}>View all <ArrowRight size={14}/></button>}>
        {history.length ? <div className="recent-list">{history.slice(0,4).map(row => <div className="recent-row" key={row.id}><div className="recent-icon"><House size={18}/></div><div className="recent-info"><strong>{row.locality}, {row.city}</strong><span>{row.bhk} BHK · {number(row.size)} sq ft · {day(row.created_at)}</span></div><strong>{money(row.estimated_rent)}</strong></div>)}</div>
          : <div className="empty-state"><History size={28}/><strong>No predictions yet</strong><span>Your first estimate will appear here automatically.</span></div>}
      </Panel>
    </div>
  </>
}

function Market({ info }) {
  return <>
    <header className="page-heading"><div><div className="eyebrow"><span/> MARKET INSIGHTS</div><h1>Understand the rental dataset.</h1><p>Compare historical listings by city, furnishing and property size.</p></div><div className="date-label"><Database size={16}/> {day(info.dataset_start)} – {day(info.dataset_end)}</div></header>
    <div className="metrics-grid"><Metric icon={Building2} label="Modeling records" value={number(info.rows)} detail={`${info.excluded_rows} duplicate/invalid records excluded`}/><Metric icon={TrendingUp} label="Average rent" value={money(info.mean_rent)} detail="Per month" tone="gold"/><Metric icon={MapPin} label="Cities" value={info.cities.length} detail="Across India" tone="blue"/></div>
    <div className="bottom-grid"><Panel title="Median rent by city" sub="INR per month · historical data"><CityBars cities={info.cities}/></Panel>
      <div className="stack-panels"><Panel title="Furnishing distribution" sub="Number of listings by status"><SegmentedBars rows={info.furnishing_counts} total={info.rows}/></Panel><Panel title="Property configuration" sub="Listing count by BHK"><SegmentedBars rows={info.bhk_counts.map(r => ({...r,name: r.name+' BHK'}))} total={info.rows}/></Panel></div></div>
    <Panel title="City summary" sub="Listings retained for model training and evaluation"><div className="table-scroll"><table><thead><tr><th>City</th><th>Listings</th><th>Median monthly rent</th><th>Mean monthly rent</th></tr></thead><tbody>{info.cities.map(r => <tr key={r.city}><td><strong>{r.city}</strong></td><td>{number(r.count)}</td><td>{money(r.median_rent)}</td><td>{money(r.mean_rent)}</td></tr>)}</tbody></table></div></Panel>
  </>
}

function Models({ info }) {
  const model = info.metrics.find(x => x.name === info.selected_model)
  return <>
    <header className="page-heading"><div><div className="eyebrow"><span/> MODEL PERFORMANCE</div><h1>Transparent model evaluation.</h1><p>Compare the models using training cross-validation and independent holdout data.</p></div><div className="date-label"><CheckCircle2 size={16}/> {info.version}</div></header>
    <div className="metrics-grid"><Metric icon={Activity} label="Selected model" value={info.selected_model} detail="Lowest training CV MAE"/><Metric icon={Calculator} label="Holdout MAE" value={money(model.mae)} detail="Mean absolute error" tone="gold"/><Metric icon={TrendingUp} label="Holdout R²" value={model.r2.toFixed(3)} detail="Coefficient of determination" tone="blue"/></div>
    <Panel title="Model comparison" sub="Lower MAE / RMSE is better; higher R² is better.">
      <div className="table-scroll"><table><thead><tr><th>Model</th><th>Training CV MAE ↓</th><th>Holdout MAE ↓</th><th>Holdout RMSE ↓</th><th>Holdout R² ↑</th></tr></thead><tbody>{[...info.metrics].sort((a,b)=>a.cv_mae-b.cv_mae).map(r=><tr key={r.name}><td><strong>{r.name}</strong>{r.name===info.selected_model && <span className="selected-badge">Selected</span>}</td><td>{money(r.cv_mae)}</td><td>{money(r.mae)}</td><td>{money(r.rmse)}</td><td>{r.r2.toFixed(3)}</td></tr>)}</tbody></table></div>
    </Panel>
    <div className="bottom-grid"><Panel title="Evaluation design" sub="How leakage is reduced"><ul className="method-list"><li><CheckCircle2 size={17}/> Identical feature groups remain in the same split.</li><li><CheckCircle2 size={17}/> {number(info.train_rows)} training and {number(info.test_rows)} held-out listings.</li><li><CheckCircle2 size={17}/> Encoders and scaling are fitted inside each training fold.</li><li><CheckCircle2 size={17}/> Model selection is based on group-aware training CV MAE.</li><li><CheckCircle2 size={17}/> Selected model refitted on all modeling rows after evaluation.</li></ul></Panel><Panel title="Model limitations" sub="Interpret estimates carefully"><p className="body-copy">The dataset contains historical asking rents from 2022, not current agreed rents. Rare localities are pooled during encoding. The model does not use amenities, market changes, or property condition. MAE is an average absolute error, not a confidence interval or accuracy percentage.</p><div className="method-meta"><span>Model version</span><strong>{info.version}</strong></div><div className="method-meta"><span>Trained</span><strong>{day(info.trained_at)}</strong></div></Panel></div>
  </>
}

function HistoryPage({ rows, total, page, setPage, refresh, onDeleted }) {
  const [search,setSearch] = useState('')
  const [error,setError] = useState('')
  const [deleting,setDeleting] = useState(null)
  const visible = rows.filter(r => `${r.city} ${r.locality} ${r.furnishing}`.toLowerCase().includes(search.toLowerCase()))
  const remove = async id => {
    if (!window.confirm('Delete this saved prediction?')) return
    setDeleting(id); setError('')
    try { await request(`/api/history/${id}`,{method:'DELETE'}); onDeleted(id); await refresh() } catch(err){setError(err.message)} finally{setDeleting(null)}
  }
  return <>
    <header className="page-heading"><div><div className="eyebrow"><span/> PREDICTION HISTORY</div><h1>Review your saved estimates.</h1><p>Every successful prediction is stored in your local SQLite database.</p></div><a className="outline-button" href="/api/history.csv" download><ArrowDownToLine size={18}/> Export CSV</a></header>
    <Panel title="Prediction records" sub={`${number(total)} saved estimate${total === 1 ? '' : 's'}`} action={<div className="search-wrap"><Search size={17}/><input aria-label="Search current history page" placeholder="Search this page" value={search} onChange={e=>setSearch(e.target.value)}/></div>}>
      {error && <div className="error" role="alert">{error}</div>}
      {visible.length ? <div className="table-scroll"><table><thead><tr><th>Location</th><th>Details</th><th>Estimated rent</th><th>Date</th><th><span className="sr-only">Action</span></th></tr></thead><tbody>{visible.map(r=><tr key={r.id}><td><strong>{r.locality}</strong><small>{r.city}</small></td><td>{r.bhk} BHK · {number(r.size)} sq ft<small>{r.furnishing} · {r.bathrooms} bath</small></td><td><strong>{money(r.estimated_rent)}</strong><small>{r.model_version}</small></td><td>{day(r.created_at)}</td><td><button className="icon-button danger" aria-label={`Delete prediction ${r.id}`} disabled={deleting===r.id} onClick={()=>remove(r.id)}><Trash2 size={17}/></button></td></tr>)}</tbody></table></div> : <div className="empty-state"><History size={30}/><strong>{rows.length ? 'No matching records' : 'No saved estimates yet'}</strong><span>{rows.length ? 'Try a different search.' : 'Use the rent estimator to create your first prediction.'}</span></div>}
      <div className="pagination"><span>{total ? `Page ${page+1} of ${Math.ceil(total/100)}` : 'No records'}</span><div><button className="icon-button" aria-label="Previous page" disabled={page===0} onClick={()=>setPage(page-1)}><ChevronLeft size={18}/></button><button className="icon-button" aria-label="Next page" disabled={(page+1)*100>=total} onClick={()=>setPage(page+1)}><ChevronRight size={18}/></button></div></div>
    </Panel>
  </>
}

function App() {
  const [active, setActive] = useState('estimate')
  const [open,setOpen] = useState(false)
  const [info,setInfo] = useState(null)
  const [form,setForm] = useState(null)
  const [result,setResult] = useState(null)
  const [history,setHistory] = useState([])
  const [total,setTotal] = useState(0)
  const [page,setPage] = useState(0)
  const [error,setError] = useState('')
  const [loading,setLoading] = useState(true)
  const [historyError,setHistoryError] = useState('')
  const fetchHistory = async (p = page) => {
    try {
      const h = await request(`/api/history?limit=100&offset=${p*100}`)
      if (p > 0 && !h.items.length && h.total > 0) { setPage(p-1); return }
      if (p > 0 && !h.total) setPage(0)
      setHistory(h.items); setTotal(h.total); setHistoryError('')
    } catch(err) { setHistoryError(err.message) }
  }
  const load = async () => {
    setLoading(true); setError('')
    try { const data=await request('/api/overview'); setInfo(data); setForm(old=>old || defaultForm(data)); await fetchHistory(0) }
    catch(err) {setError(err.message)} finally{setLoading(false)}
  }
  useEffect(()=>{load()},[])
  useEffect(()=>{if(info)fetchHistory(page)},[page])
  const navigate = (key) => {setActive(key); if(key==='estimate')setPage(0)}
  return <div className="app-shell">
    <Sidebar active={active} setActive={navigate} open={open} setOpen={setOpen}/>
    <main className="main">
      <div className="topbar"><div className="topbar-name"><button className="menu-button icon-button" onClick={()=>setOpen(true)} aria-label="Open navigation"><Menu size={22}/></button><span>Workspace</span><ChevronRight size={15}/><strong>{nav.find(x=>x.key===active)?.label}</strong></div><span className={`connection ${info ? 'online' : ''}`}><span/>{info ? 'Model online' : loading ? 'Connecting' : 'Model unavailable'}</span></div>
      <div className="content">
        {historyError && <div className="error" role="alert">History: {historyError}</div>}
        {loading ? <div className="loading-state"><LoaderCircle className="spin" size={32}/><strong>Loading rental data…</strong></div> :
          error ? <div className="loading-state"><CircleHelp size={32}/><strong>Unable to connect to the model</strong><p>{error}</p><p>Run <code>python -m backend.train</code>, then start the API.</p><button className="outline-button" onClick={load}><RefreshCw size={17}/> Retry</button></div> :
          info && form && (active==='estimate' ? <Estimate info={info} form={form} setForm={setForm} result={result} setResult={setResult} history={history} refresh={()=>fetchHistory(0)} setActive={navigate}/> :
            active==='market' ? <Market info={info}/> : active==='models' ? <Models info={info}/> :
            <HistoryPage rows={history} total={total} page={page} setPage={setPage} refresh={()=>fetchHistory(page)} onDeleted={id=>setResult(old=>old?.id===id?null:old)}/>)}
      </div>
      <footer>RentIQ · Educational ML project <span>Historical listing data, not live market pricing.</span></footer>
    </main>
  </div>
}

createRoot(document.getElementById('root')).render(<App/>)
