import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Activity, ArrowRight, Bell, Building2, Check, ChevronDown, ClipboardCheck,
  Clock3, Download, FlaskConical, LogOut, Menu, PanelLeftClose, PanelLeftOpen,
  Play, Plus, Save, Search, ShieldCheck, Users, X
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { MetricCard } from "@/components/ui/MetricCard";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { NAV_GROUPS } from "@/config/navigation";
import { getAllowedPages, getDefaultPageForRole, ROLE_AVATARS, ROLES } from "@/config/roles";
import {
  FACULTY_WORKLOAD_BARS,
  HEATMAP_BASE_VALUES,
  OBJECTIVE_TRACE_MARKERS,
  OBJECTIVE_TRACE_POINTS,
} from "@/data/analyticsData";
import { BENCHMARK_METHODS, REPRODUCIBILITY_RECORDS } from "@/data/benchmarksData";
import { PORTAL_PREFERENCE_OPTIONS, PORTAL_PREFERENCE_SUMMARY } from "@/data/portalData";
import { CatalogPage } from "@/pages/catalog/CatalogPage";
import { ConstraintsPage } from "@/pages/constraints/ConstraintsPage";
import { DashboardPage } from "@/pages/dashboard/DashboardPage";
import { DiagnosticsPage } from "@/pages/diagnostics/DiagnosticsPage";
import { FacultyPage } from "@/pages/faculty/FacultyPage";
import { GenerationPage } from "@/pages/generation/GenerationPage";
import { RepairPage } from "@/pages/repair/RepairPage";
import { RoomsPage } from "@/pages/rooms/RoomsPage";
import { TermsPage } from "@/pages/terms/TermsPage";
import { WorkspacePage } from "@/pages/workspace/WorkspacePage";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";
import { cn } from "@/utils/cn";
import { days, scheduleEvents, times } from "./data/mockData";

function Analytics() {
  return <><PageHeader page="analytics" action={<Select><option>Draft v8</option><option>Published v7</option></Select>}/>
    <div className="metrics-grid"><MetricCard label="Coverage" value="98.4%" delta="4 unassigned meetings" icon={<ClipboardCheck/>}/><MetricCard label="Mean faculty load" value="16.2" delta="MAD 1.8 units" icon={<Users/>} tone="violet"/><MetricCard label="Room utilization" value="76.2%" delta="Peak Wednesday · 82%" icon={<Building2/>} tone="gold"/><MetricCard label="Soft penalty" value="1,284" delta="−12.6% from v7" icon={<Activity/>} tone="green"/></div>
    <div className="analytics-grid"><Card><div className="card-head"><div><h2>Faculty workload distribution</h2><p>Units by comparable full-time faculty cohort</p></div><Badge tone="neutral">Mean 16.2</Badge></div><div className="bar-chart">{FACULTY_WORKLOAD_BARS.map(({name,units})=><div key={name}><span>{name}</span><i><b style={{width:`${units/21*100}%`}}/></i><strong>{units}</strong></div>)}</div></Card>
      <Card><div className="card-head"><div><h2>Room utilization</h2><p>Used compatible hours by weekday</p></div></div><div className="heatmap">{days.map((d,di)=><div key={d}><strong>{d.slice(0,3)}</strong>{HEATMAP_BASE_VALUES.map((v,i)=><span key={i} style={{opacity:.25+(v+(di*3))*.007}} title={`${Math.min(v+di*3,96)}%`}>{Math.min(v+di*3,96)}</span>)}</div>)}</div><div className="heat-legend"><span>Lower</span><i/><i/><i/><i/><span>Higher</span></div></Card>
      <Card className="span-2"><div className="card-head"><div><h2>Objective improvement trace</h2><p>Simulated best incumbent over elapsed time</p></div><Badge tone="warning">Simulated</Badge></div><svg className="line-chart" viewBox="0 0 900 190" role="img" aria-label="Objective penalty decreasing over time"><path className="gridline" d="M40 30H880M40 75H880M40 120H880M40 165H880"/><polyline points={OBJECTIVE_TRACE_POINTS}/><g>{OBJECTIVE_TRACE_MARKERS.map((p,i)=><circle key={i} cx={p[0]} cy={p[1]} r="4"/>)}</g></svg></Card>
    </div>
  </>;
}

function Benchmarks() {
  const [running,setRunning]=useState(false);
  return <><PageHeader page="benchmarks" action={<Button onClick={()=>setRunning(!running)} icon={running?<X size={15}/>:<Play size={15}/>}>{running?"Cancel simulated run":"New experiment"}</Button>}/>
    <div className="notice"><FlaskConical size={16}/><strong>Research mode</strong><span>Outcomes are fictional prototype data. No comparative performance claim is established.</span></div>
    <Card><div className="experiment-head"><div><Badge tone="blue">EXP-026</Badge><h2>Matched algorithm comparison · Campus Pilot S1</h2><p>30 seeded repetitions · 5 min budget · SNAP-2026-1-008 · identical policy and hardware</p></div><Badge tone={running?"blue":"success"}>{running?"RUNNING 3/30":"COMPLETE"}</Badge></div>
      <DataTable headers={["Method","Feasibility rate","Median penalty","Median runtime","Hard conflicts"]} rows={BENCHMARK_METHODS.map((m)=>[
        <div><strong>{m.name}</strong><small>{m.role}</small></div>,m.feasibilityRate,m.medianPenalty,m.medianRuntime,<Badge tone={m.hardConflicts==="0"?"success":"danger"}>{m.hardConflicts}</Badge>
      ])}/>
    </Card>
    <div className="benchmark-bottom"><Card><h2>Experiment controls</h2><div className="form-grid"><Select label="Dataset"><option>Campus Pilot S1</option></Select><label><span>Repetitions</span><input value="30" readOnly/></label><label><span>Time budget</span><input value="300 seconds" readOnly/></label><label><span>Seed sequence</span><input value="104729 + run index" readOnly/></label></div><div className="inline-note"><ShieldCheck size={17}/><span><strong>Matched comparison</strong><small>Same instance, objective definitions, policy, hardware, and stopping rules.</small></span></div></Card>
    <Card><h2>Reproducibility record</h2><div className="repro-list">{REPRODUCIBILITY_RECORDS.map(r=><span key={r.label}><small>{r.label}</small><code>{r.value}</code></span>)}</div><Button variant="secondary" icon={<Download size={15}/>}>Export thesis CSV</Button></Card></div>
  </>;
}

function FacultyPortal() {
  const [view,setView]=useState("schedule");
  return <><PageHeader page="portal" action={<Badge tone="success">Published v7</Badge>}/>
    <div className="portal-welcome"><div className="avatar big">MS</div><div><p>Welcome back,</p><h2>Dr. Maria Santos</h2><span>Information Technology · Full-time faculty</span></div><div><small>Current workload</small><strong>18 / 21 units</strong><div className="progress"><span style={{width:"86%"}}/></div></div></div>
    <div className="tabs portal-tabs"><button className={view==="schedule"?"active":""} onClick={()=>setView("schedule")}>My schedule</button><button className={view==="preferences"?"active":""} onClick={()=>setView("preferences")}>Availability & preferences</button><button className={view==="requests"?"active":""} onClick={()=>setView("requests")}>Change requests <span>1</span></button></div>
    {view==="schedule"?<div className="portal-grid"><Card><div className="card-head"><div><h2>This week</h2><p>AY 2026–2027 · First Semester</p></div><Button variant="secondary" icon={<Download size={15}/>}>Download</Button></div><div className="personal-list">{scheduleEvents.filter(e=>e.faculty.includes("Santos")).map(e=><div key={e.id}><span><strong>{e.day.slice(0,3)}</strong><small>{e.time}</small></span><i className={e.color}/><div><strong>{e.code} · {e.title}</strong><p>{e.section} · {e.room}</p></div><Badge tone="success">Confirmed</Badge></div>)}</div></Card><Card><h2>Preference summary</h2><div className="preference-score"><strong>87%</strong><span>preferences satisfied</span></div><div className="summary-list">{PORTAL_PREFERENCE_SUMMARY.map(item=><span key={item}><Check size={15}/> {item}</span>)}</div><button className="text-action" onClick={()=>setView("preferences")}>Update preferences <ArrowRight size={14}/></button></Card></div>:
    view==="preferences"?<Card><div className="card-head"><div><h2>Availability submission</h2><p>Window closes August 2, 2026 · hard unavailability is distinct from preferences</p></div><Badge tone="success">Submitted</Badge></div><div className="preference-options">{PORTAL_PREFERENCE_OPTIONS.map((x,i)=><button className={i===0?"active":""} key={x}><i className={`p${i}`}/>{x}</button>)}</div><div className="availability-grid compact"><div/>{days.map(d=><strong key={d}>{d.slice(0,3)}</strong>)}{times.slice(0,6).map(t=><><span key={t}>{t}</span>{days.map((d,i)=><button className={(i+(t.charCodeAt(1)))%5===0?"unavailable":(i%3===0?"available":"")} key={d+t}/>)}</>)}</div><div className="modal-actions"><Button variant="secondary">Reset</Button><Button icon={<Save size={15}/>}>Save submission</Button></div></Card>:
    <Card><div className="card-head"><div><h2>Change requests</h2><p>Requests route to the scheduling administrator for review.</p></div><Button icon={<Plus size={15}/>}>New request</Button></div><div className="empty-state"><Clock3/><h3>One request is under review</h3><p>IT 311 · Request to avoid Friday afternoon · submitted Jul 28</p><Badge tone="warning">In review</Badge></div></Card>}
  </>;
}

function Login({onLogin}:{onLogin:(r:Role)=>void}) {
  const [role,setRole]=useState<Role>("Administrator");
  return <main className="login-page"><section className="login-brand"><div className="brand-mark"><img src="/assets/prmsu-seal.png"/><span><strong>SchedWeave</strong><small>PRMSU Sta. Cruz</small></span></div><div><Badge tone="warning">Academic scheduling intelligence</Badge><h1>Build better timetables.<br/>Protect every constraint.</h1><p>A unified workspace for explainable schedule generation, repair, and academic resource planning.</p></div><footer>Frontend prototype · Optimization outcomes are simulated</footer></section><section className="login-panel"><div className="login-card"><img src="/assets/prmsu-seal.png"/><h2>Welcome to SchedWeave</h2><p>Sign in to your role-based workspace</p><label><span>Email address</span><input defaultValue="admin@prmsu.edu.ph"/></label><label><span>Password</span><input type="password" defaultValue="prototype"/></label><Select label="Prototype role" value={role} onChange={v=>setRole(v as Role)}>{ROLES.map(r=><option key={r}>{r}</option>)}</Select><Button onClick={()=>onLogin(role)}>Sign in to prototype <ArrowRight size={16}/></Button><small>This prototype does not perform real authentication.</small></div></section></main>;
}

function App() {
  const [page,setPage]=useState<PageId>("dashboard"); const [collapsed,setCollapsed]=useState(false);
  const [mobile,setMobile]=useState(false); const [role,setRole]=useState<Role>("Administrator"); const [loggedIn,setLoggedIn]=useState(true);
  const allowed = useMemo(()=>getAllowedPages(role),[role]);
  useEffect(()=>{if(!allowed.includes(page))setPage(getDefaultPageForRole(role))},[role]);
  if(!loggedIn)return <Login onLogin={r=>{setRole(r);setLoggedIn(true)}}/>;
  const content:Record<PageId,ReactNode>={dashboard:<DashboardPage onNavigate={setPage}/>,terms:<TermsPage/>,catalog:<CatalogPage/>,faculty:<FacultyPage/>,rooms:<RoomsPage/>,constraints:<ConstraintsPage/>,generate:<GenerationPage/>,workspace:<WorkspacePage/>,repair:<RepairPage/>,diagnostics:<DiagnosticsPage/>,analytics:<Analytics/>,benchmarks:<Benchmarks/>,portal:<FacultyPortal/>};
  return <div className="app-shell">
    {mobile&&<button className="mobile-overlay" onClick={()=>setMobile(false)} aria-label="Close navigation"/>}
    <aside className={cn("sidebar",collapsed&&"collapsed",mobile&&"mobile-open")}>
      <div className="logo"><img src="/assets/prmsu-seal.png"/>{!collapsed&&<span><strong>SchedWeave</strong><small>PRMSU Sta. Cruz</small></span>}</div>
      <nav>{NAV_GROUPS.map(group=>{const items=group.items.filter(i=>allowed.includes(i.id));return items.length?<div className="nav-group" key={group.section}>{!collapsed&&<label>{group.section}</label>}{items.map(item=><button title={collapsed?item.label:undefined} key={item.id} className={page===item.id?"active":""} onClick={()=>{setPage(item.id);setMobile(false)}}><item.icon size={19}/>{!collapsed&&<span>{item.label}</span>}{item.id==="diagnostics"&&!collapsed&&<em>1</em>}</button>)}</div>:null})}</nav>
      <div className="sidebar-bottom"><button onClick={()=>setCollapsed(!collapsed)}>{collapsed?<PanelLeftOpen size={19}/>:<PanelLeftClose size={19}/>} {!collapsed&&<span>Collapse sidebar</span>}</button></div>
    </aside>
    <div className={cn("main-wrap",collapsed&&"wide")}>
      <header className="topbar"><button className="menu-btn" onClick={()=>setMobile(true)}><Menu size={20}/></button><div className="term-context"><span>Active term</span><strong>AY 2026–2027 · First Semester</strong><ChevronDown size={14}/></div><div className="top-actions"><button className="icon-btn"><Search size={18}/></button><button className="icon-btn bell"><Bell size={18}/><i/></button><div className="role-switch"><span className="avatar">{ROLE_AVATARS[role]}</span><Select value={role} onChange={v=>setRole(v as Role)}>{ROLES.map(r=><option key={r}>{r}</option>)}</Select></div><button className="icon-btn" title="Sign out" onClick={()=>setLoggedIn(false)}><LogOut size={18}/></button></div></header>
      <main className="content">{content[page]}</main>
    </div>
  </div>;
}

export default App;
