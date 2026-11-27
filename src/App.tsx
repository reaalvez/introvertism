import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Activity, AlertTriangle, ArrowRight, BarChart3, Bell, BookOpen, Building2,
  CalendarDays, Check, ChevronDown, ChevronLeft, ChevronRight, CircleHelp,
  ClipboardCheck, Clock3, Download, FlaskConical, GraduationCap, Grid3X3,
  LayoutDashboard, LockKeyhole, LogOut, Menu, MoreHorizontal, PanelLeftClose,
  PanelLeftOpen, Pencil, Play, Plus, RefreshCw, Save, Search, Settings2,
  ShieldCheck, SlidersHorizontal, Sparkles, Table2, UserRound, Users, Wrench,
  X, Zap
} from "lucide-react";
import {
  constraints, courses, days, faculty, rooms, scheduleEvents, times,
  type ScheduleEvent
} from "./data/mockData";

type PageId = "dashboard" | "terms" | "catalog" | "faculty" | "rooms" | "constraints" |
  "generate" | "workspace" | "repair" | "diagnostics" | "analytics" | "benchmarks" | "portal";
type Role = "Administrator" | "Coordinator" | "Faculty" | "Researcher";

const nav = [
  { section: "Overview", items: [{ id: "dashboard", label: "Dashboard", icon: LayoutDashboard }] },
  { section: "Academic setup", items: [
    { id: "terms", label: "Academic terms", icon: CalendarDays },
    { id: "catalog", label: "Programs & courses", icon: BookOpen },
    { id: "faculty", label: "Faculty", icon: Users },
    { id: "rooms", label: "Rooms", icon: Building2 },
    { id: "constraints", label: "Constraints", icon: SlidersHorizontal },
  ]},
  { section: "Scheduling", items: [
    { id: "generate", label: "Generation console", icon: Zap },
    { id: "workspace", label: "Timetable workspace", icon: Grid3X3 },
    { id: "repair", label: "Repair center", icon: Wrench },
    { id: "diagnostics", label: "Infeasibility", icon: CircleHelp },
  ]},
  { section: "Insights", items: [
    { id: "analytics", label: "Analytics", icon: BarChart3 },
    { id: "benchmarks", label: "Benchmark lab", icon: FlaskConical },
    { id: "portal", label: "Faculty portal", icon: UserRound },
  ]},
] as const;

const pageMeta: Record<PageId, [string, string]> = {
  dashboard: ["Administrative dashboard", "Monitor schedule readiness, active jobs, and publication health."],
  terms: ["Academic term management", "Configure teaching windows, slot granularity, holidays, and term status."],
  catalog: ["Programs, courses & sections", "Maintain the academic structure and offering requirements for this term."],
  faculty: ["Faculty management", "Manage qualifications, teaching load, and availability constraints."],
  rooms: ["Room management", "Track room suitability, availability, capacity, and closures."],
  constraints: ["Constraint configuration center", "Version and tune the hard rules and soft preferences used by each run."],
  generate: ["Schedule generation console", "Configure a reproducible joint-model run and monitor its lifecycle."],
  workspace: ["Interactive timetable workspace", "Review, filter, and safely adjust a versioned schedule."],
  repair: ["Minimal-change repair center", "Resolve disruptions while preserving unaffected published classes."],
  diagnostics: ["Infeasibility explanation", "Review proof-aware conflict evidence and candidate relaxations."],
  analytics: ["Analytics & visualization", "Assess utilization, fairness, conflict density, and objective quality."],
  benchmarks: ["Algorithm benchmarking laboratory", "Compare matched methods with fixed instances, seeds, and compute budgets."],
  portal: ["Faculty portal", "Manage your availability and review your personal published timetable."],
};

function cn(...v: Array<string | false | undefined>) { return v.filter(Boolean).join(" "); }

function Button({ children, variant = "primary", icon, onClick, disabled = false }: {
  children: ReactNode; variant?: "primary" | "secondary" | "ghost" | "danger"; icon?: ReactNode;
  onClick?: () => void; disabled?: boolean;
}) {
  return <button disabled={disabled} onClick={onClick} className={cn("btn", `btn-${variant}`)}>{icon}{children}</button>;
}

function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: string }) {
  return <span className={cn("badge", `badge-${tone}`)}>{children}</span>;
}

function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={cn("card", className)}>{children}</section>;
}

function PageHeader({ page, action }: { page: PageId; action?: ReactNode }) {
  return <div className="page-header">
    <div><h1>{pageMeta[page][0]}</h1><p>{pageMeta[page][1]}</p></div>{action}
  </div>;
}

function Select({ children, value, onChange, label }: {
  children: ReactNode; value?: string; onChange?: (v: string) => void; label?: string
}) {
  return <label className="select-wrap">{label && <span>{label}</span>}<select value={value} onChange={e => onChange?.(e.target.value)}>{children}</select><ChevronDown size={14}/></label>
}

function Metric({ label, value, delta, icon, tone = "blue" }: { label: string; value: string; delta: string; icon: ReactNode; tone?: string }) {
  return <Card className="metric">
    <div className={cn("metric-icon", tone)}>{icon}</div>
    <div className="metric-copy"><span>{label}</span><strong>{value}</strong><small>{delta}</small></div>
  </Card>;
}

function Dashboard({ go }: { go: (p: PageId) => void }) {
  return <><PageHeader page="dashboard" action={<Button icon={<Download size={16}/>} variant="secondary">Export summary</Button>}/>
    <div className="notice"><span className="notice-dot"/><strong>Prototype dataset</strong><span>All records and optimization outcomes shown are fictional and simulated.</span><X size={16}/></div>
    <div className="metrics-grid">
      <Metric label="Schedule coverage" value="98.4%" delta="246 of 250 meetings placed" icon={<ClipboardCheck/>}/>
      <Metric label="Hard conflicts" value="0" delta="Independent validation passed" icon={<ShieldCheck/>} tone="green"/>
      <Metric label="Faculty assigned" value="42 / 44" delta="2 qualification gaps" icon={<Users/>} tone="violet"/>
      <Metric label="Room utilization" value="76.2%" delta="+4.8% vs. previous draft" icon={<Building2/>} tone="gold"/>
    </div>
    <div className="dashboard-grid">
      <Card className="span-2">
        <div className="card-head"><div><h2>Schedule readiness</h2><p>AY 2026–2027 · 1st Semester</p></div><Badge tone="warning">Draft v8</Badge></div>
        <div className="readiness">
          {[
            ["Master data validated", "250 offerings, 44 faculty, 18 rooms", true],
            ["Policy snapshot approved", "POL-2026-1.4 · approved by Office of the Dean", true],
            ["Joint schedule generated", "FEASIBLE · simulated run SW-0842", true],
            ["Department review", "3 of 4 departments approved", false],
            ["Official publication", "Blocked until all reviews are complete", false],
          ].map(([a,b,ok], i) => <div className="readiness-row" key={String(a)}>
            <span className={cn("step-dot", ok && "done")}>{ok ? <Check size={14}/> : i + 1}</span>
            <div><strong>{a}</strong><small>{b}</small></div>{ok ? <Badge tone="success">Complete</Badge> : <Badge tone="neutral">Pending</Badge>}
          </div>)}
        </div>
        <button className="text-action" onClick={() => go("workspace")}>Open review workspace <ArrowRight size={14}/></button>
      </Card>
      <Card>
        <div className="card-head"><div><h2>Active solver job</h2><p>Simulated optimization</p></div><MoreHorizontal size={18}/></div>
        <div className="job-ring"><div><strong>74%</strong><span>ALNS refinement</span></div></div>
        <div className="job-meta"><span><small>Elapsed</small><strong>06:42</strong></span><span><small>Best penalty</small><strong>1,284</strong></span><span><small>Iteration</small><strong>312</strong></span></div>
        <div className="progress"><span style={{width:"74%"}}/></div>
        <div className="job-status"><Activity size={15}/><span>Room bottleneck destroy improved incumbent by 1.7%</span></div>
      </Card>
      <Card className="span-2">
        <div className="card-head"><div><h2>Recent activity</h2><p>Audit-ready administrative actions</p></div><button className="link">View audit log</button></div>
        <div className="activity-list">
          {[
            ["MR", "Maria Reyes", "Submitted BSIT schedule for department review", "12 min ago", "Review"],
            ["AS", "Admin Santos", "Approved policy snapshot POL-2026-1.4", "1 hr ago", "Policy"],
            ["SW", "SchedWeave", "Completed independent hard-constraint validation", "2 hrs ago", "System"],
            ["LC", "Liza Cruz", "Updated faculty availability for Fridays", "Yesterday", "Faculty"],
          ].map(r => <div className="activity-row" key={r[2]}><span className="avatar">{r[0]}</span><div><strong>{r[1]}</strong><p>{r[2]}</p></div><Badge>{r[4]}</Badge><time>{r[3]}</time></div>)}
        </div>
      </Card>
      <Card>
        <div className="card-head"><div><h2>Attention needed</h2><p>Items blocking publication</p></div><Badge tone="danger">3</Badge></div>
        <div className="alerts">
          <button onClick={() => go("faculty")}><span className="alert-icon amber"><AlertTriangle size={17}/></span><span><strong>2 unassigned offerings</strong><small>No qualified faculty available</small></span><ChevronRight size={16}/></button>
          <button onClick={() => go("diagnostics")}><span className="alert-icon red"><CircleHelp size={17}/></span><span><strong>Lab capacity warning</strong><small>Wednesday 10:00–12:00</small></span><ChevronRight size={16}/></button>
          <button onClick={() => go("terms")}><span className="alert-icon blue"><Clock3 size={17}/></span><span><strong>Review deadline</strong><small>Closes in 2 days</small></span><ChevronRight size={16}/></button>
        </div>
      </Card>
    </div>
  </>;
}

function Terms() {
  const [active, setActive] = useState("AY 2026–2027");
  return <><PageHeader page="terms" action={<Button icon={<Plus size={16}/>}>Create term</Button>}/>
    <div className="two-col">
      <Card><div className="card-head"><div><h2>Academic terms</h2><p>3 configured terms</p></div><Search size={17}/></div>
        <div className="term-list">{["AY 2026–2027","AY 2025–2026","Summer 2026"].map((t,i)=><button key={t} onClick={()=>setActive(t)} className={cn("term-item", active===t&&"active")}><span className="term-icon"><CalendarDays size={18}/></span><span><strong>{t}</strong><small>{i===0?"1st Semester · Aug 10–Dec 18":"Archived term"}</small></span>{i===0&&<Badge tone="success">Active</Badge>}<ChevronRight size={16}/></button>)}</div>
      </Card>
      <Card><div className="card-head"><div><h2>{active}</h2><p>Term configuration</p></div><Button variant="secondary" icon={<Pencil size={14}/>}>Edit</Button></div>
        <div className="form-grid">
          <label><span>Semester</span><input value="First Semester" readOnly/></label>
          <label><span>Timezone</span><input value="Asia/Manila" readOnly/></label>
          <label><span>Teaching begins</span><input type="date" value="2026-08-10" readOnly/></label>
          <label><span>Teaching ends</span><input type="date" value="2026-12-18" readOnly/></label>
          <label><span>Slot granularity</span><input value="30 minutes" readOnly/></label>
          <label><span>Campus hours</span><input value="07:30 – 19:30" readOnly/></label>
        </div>
        <h3 className="subhead">Teaching days & windows</h3>
        <div className="day-pills">{days.map(d=><button className="active" key={d}>{d.slice(0,3)}</button>)}<button>Sat</button></div>
        <div className="inline-note"><ShieldCheck size={17}/><span><strong>Validated slot grid</strong><small>120 teaching slots · 3 holidays excluded · no overlap detected</small></span></div>
      </Card>
    </div>
  </>;
}

function Catalog() {
  const [tab,setTab]=useState("Courses");
  return <><PageHeader page="catalog" action={<><Button variant="secondary" icon={<Download size={16}/>}>Import CSV</Button><Button icon={<Plus size={16}/>}>Add {tab.slice(0,-1)}</Button></>}/>
    <Card><div className="tabs">{["Programs","Courses","Sections"].map(t=><button key={t} className={tab===t?"active":""} onClick={()=>setTab(t)}>{t}<span>{t==="Programs"?4:t==="Courses"?52:18}</span></button>)}</div>
      <div className="toolbar"><div className="search"><Search size={16}/><input placeholder={`Search ${tab.toLowerCase()}...`}/></div><Select><option>All programs</option><option>BSIT</option><option>BSCS</option></Select><Button variant="secondary" icon={<SlidersHorizontal size={15}/>}>Filters</Button></div>
      {tab==="Courses" ? <DataTable headers={["Course","Program","Units","Contact hours","Room requirement","Status"]} rows={courses.map(c=>[
        <div><strong>{c.code}</strong><small>{c.title}</small></div>,c.program,c.units,c.hours,c.room,<Badge tone="success">Ready</Badge>
      ])}/> : tab==="Programs" ? <DataTable headers={["Program","Code","Department","Offerings","Sections","Readiness"]} rows={[
        ["Bachelor of Science in Information Technology","BSIT","College of Communication & Information Technology","28","8",<Badge tone="success">100%</Badge>],
        ["Bachelor of Science in Computer Science","BSCS","College of Communication & Information Technology","24","6",<Badge tone="success">96%</Badge>],
        ["Bachelor of Science in Accountancy","BSA","College of Accountancy & Business Administration","31","4",<Badge tone="warning">Review</Badge>],
      ]}/> : <DataTable headers={["Section","Program","Year level","Students","Offerings","Status"]} rows={[
        ["BSIT 1A","BSIT","1st year","38","9",<Badge tone="success">Complete</Badge>],
        ["BSIT 2A","BSIT","2nd year","35","10",<Badge tone="success">Complete</Badge>],
        ["BSCS 2A","BSCS","2nd year","32","9",<Badge tone="warning">1 issue</Badge>],
        ["BSIT 4A","BSIT","4th year","29","8",<Badge tone="success">Complete</Badge>],
      ]}/>}
      <div className="table-footer"><span>Showing 1–5 of {tab==="Courses"?52:tab==="Programs"?4:18}</span><div><button><ChevronLeft size={15}/></button><button className="active">1</button><button>2</button><button><ChevronRight size={15}/></button></div></div>
    </Card>
  </>;
}

function DataTable({headers,rows}:{headers:string[];rows:ReactNode[][]}) {
  return <div className="table-scroll"><table><thead><tr>{headers.map(h=><th key={h}>{h}</th>)}<th/></tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{r.map((c,j)=><td key={j}>{c}</td>)}<td><button className="icon-btn"><MoreHorizontal size={17}/></button></td></tr>)}</tbody></table></div>;
}

function FacultyPage() {
  const [selected,setSelected]=useState(0);
  const [slots,setSlots]=useState(new Set(["Monday-08:00","Monday-09:00","Tuesday-10:00","Wednesday-08:00","Thursday-13:00","Friday-10:00"]));
  const toggle=(s:string)=>setSlots(p=>{const n=new Set(p);n.has(s)?n.delete(s):n.add(s);return n});
  return <><PageHeader page="faculty" action={<Button icon={<Plus size={16}/>}>Add faculty</Button>}/>
    <div className="faculty-layout">
      <Card><div className="toolbar"><div className="search"><Search size={16}/><input placeholder="Search faculty..."/></div></div>
        <div className="faculty-list">{faculty.map((f,i)=><button key={f.name} onClick={()=>setSelected(i)} className={cn("faculty-item",selected===i&&"active")}><span className="avatar">{f.initials}</span><span><strong>{f.name}</strong><small>{f.department}</small></span><span className="load"><strong>{f.load}/{f.max}</strong><small>units</small></span></button>)}</div>
      </Card>
      <Card className="availability-card"><div className="card-head"><div><h2>{faculty[selected].name}</h2><p>{faculty[selected].department} · {faculty[selected].status}</p></div><Button variant="secondary" icon={<Save size={15}/>}>Save availability</Button></div>
        <div className="load-strip"><span><strong>{faculty[selected].load} units</strong><small>Current assigned load</small></span><div className="progress"><span style={{width:`${faculty[selected].load/faculty[selected].max*100}%`}}/></div><span>{faculty[selected].max} max</span></div>
        <div className="legend"><span><i className="available"/>Available / preferred</span><span><i className="unavailable"/>Unavailable</span><span><i className="neutral"/>No preference</span></div>
        <div className="availability-grid"><div/>{days.map(d=><strong key={d}>{d.slice(0,3)}</strong>)}{times.slice(0,7).map(t=><><span key={t}>{t}</span>{days.map(d=>{const k=`${d}-${t}`;return <button aria-label={`${d} ${t}`} className={slots.has(k)?"available":""} onClick={()=>toggle(k)} key={k}>{slots.has(k)&&<Check size={14}/>}</button>})}</>)}</div>
        <div className="qualification-row"><div><h3>Qualified courses</h3><p>Approved course–faculty matrix</p></div>{["IT 311","CS 214","IT 325","IT 412"].map(c=><Badge key={c} tone="blue">{c}</Badge>)}<Button variant="ghost" icon={<Plus size={14}/>}>Edit</Button></div>
      </Card>
    </div>
  </>;
}

function RoomsPage() {
  return <><PageHeader page="rooms" action={<Button icon={<Plus size={16}/>}>Add room</Button>}/>
    <div className="metrics-grid room-metrics"><Metric label="Total rooms" value="18" delta="15 teaching · 3 laboratories" icon={<Building2/>}/><Metric label="Available today" value="16" delta="2 planned closures" icon={<Check/>} tone="green"/><Metric label="Peak utilization" value="91%" delta="ICT Lab 2 · Wednesday" icon={<Activity/>} tone="gold"/></div>
    <Card><div className="toolbar"><div className="search"><Search size={16}/><input placeholder="Search rooms or buildings..."/></div><Select><option>All room types</option></Select><Select><option>All buildings</option></Select></div>
      <DataTable headers={["Room","Type","Building","Capacity","Features","Utilization"]} rows={rooms.map(r=>[
        <div><strong>{r.room}</strong><small>{r.utilization>88?"High demand":"Available"}</small></div>,r.type,r.building,r.capacity,r.features,
        <div className="util-cell"><span>{r.utilization}%</span><div className="progress"><span style={{width:`${r.utilization}%`}}/></div></div>
      ])}/>
    </Card>
  </>;
}

function ConstraintsPage() {
  const [weights,setWeights]=useState<Record<string,number>>({S02:75,S04:45,S05:30});
  return <><PageHeader page="constraints" action={<><Badge tone="success">POL-2026-1.4 · Approved</Badge><Button icon={<Save size={15}/>}>Save new version</Button></>}/>
    <div className="constraint-top"><Card><small>ACTIVE PROFILE</small><h2>Balanced academic quality</h2><p>Prioritizes preference satisfaction and fairness while minimizing student and faculty gaps.</p><div><Badge tone="blue">6 hard rules</Badge><Badge tone="violet">8 soft rules</Badge></div></Card><Card><small>POLICY SNAPSHOT</small><h2>Immutable per solver run</h2><p>Every generation run stores this exact policy version, values, approval, and effective date.</p><button className="text-action">View version history <ArrowRight size={14}/></button></Card></div>
    <Card><div className="card-head"><div><h2>Constraint groups</h2><p>Human-readable labels also appear in diagnostic explanations.</p></div><Select><option>All constraints</option><option>Hard</option><option>Soft</option></Select></div>
      <div className="constraint-list">{constraints.map(c=><div className="constraint-row" key={c.code}><span className={cn("rule-code",c.type.toLowerCase())}>{c.code}</span><div><strong>{c.name}</strong><p>{c.detail}</p><small>Scope: {c.scope}</small></div><Badge tone={c.type==="Hard"?"danger":"blue"}>{c.type}</Badge>{c.type==="Hard"?<span className="locked"><LockKeyhole size={14}/> Protected</span>:<div className="weight"><span>Weight <strong>{weights[c.code]}</strong></span><input aria-label={`${c.name} weight`} type="range" min="0" max="100" value={weights[c.code]} onChange={e=>setWeights({...weights,[c.code]:+e.target.value})}/></div>}</div>)}</div>
    </Card>
  </>;
}

function GenerationPage() {
  const [running,setRunning]=useState(false); const [progress,setProgress]=useState(0); const [done,setDone]=useState(false);
  useEffect(()=>{if(!running)return;const id=setInterval(()=>setProgress(p=>{if(p>=100){clearInterval(id);setRunning(false);setDone(true);return 100}return p+4}),120);return()=>clearInterval(id)},[running]);
  return <><PageHeader page="generate" action={<Badge tone="warning"><Sparkles size={12}/> Simulation only</Badge>}/>
    <div className="generate-layout">
      <Card><div className="card-head"><div><h2>Run configuration</h2><p>Create a reproducible optimization job</p></div><Settings2 size={18}/></div>
        <div className="stack-form">
          <Select label="Frozen input snapshot"><option>SNAP-2026-1-008 · validated</option></Select>
          <Select label="Algorithm"><option>Joint CP-SAT + adaptive ALNS</option><option>Joint CP-SAT only</option><option>Phased CP-SAT baseline</option></Select>
          <div className="form-grid"><label><span>Time budget</span><input value="15 minutes" readOnly/></label><label><span>Random seed</span><input value="104729" readOnly/></label></div>
          <Select label="Policy profile"><option>POL-2026-1.4 · Balanced quality</option></Select>
          <label className="check-row"><input type="checkbox" defaultChecked/><span><strong>Use previous schedule as solution hint</strong><small>Warm-start from Approved v7</small></span></label>
          <label className="check-row"><input type="checkbox"/><span><strong>Allow partial diagnostic schedule</strong><small>Cannot be published without approved exception</small></span></label>
        </div>
        <Button disabled={running} onClick={()=>{setProgress(0);setDone(false);setRunning(true)}} icon={<Play size={16}/>}>{running?"Simulation running…":"Queue simulated generation"}</Button>
      </Card>
      <Card className="run-monitor"><div className="card-head"><div><h2>Run SW-0843</h2><p>Joint CP-SAT + adaptive ALNS</p></div><Badge tone={done?"success":running?"blue":"neutral"}>{done?"FEASIBLE":running?"RUNNING":"QUEUED"}</Badge></div>
        <div className="simulation-label"><Sparkles size={15}/><span><strong>Simulated result</strong> — no optimization engine is connected.</span></div>
        <div className="run-stage">
          <div className="progress large"><span style={{width:`${progress}%`}}/></div><strong>{progress}%</strong>
          <p>{done?"Validated incumbent ready for review":running?progress<28?"Building coordinated time, room, and faculty model…":progress<65?"Searching for first feasible incumbent…":"Adaptive neighborhood refinement…":"Waiting to begin"}</p>
        </div>
        <div className="run-stats"><span><small>Best objective</small><strong>{done?"1,196":running?Math.round(2800-progress*15).toLocaleString():"—"}</strong></span><span><small>Unassigned</small><strong>{progress>50?"2":"—"}</strong></span><span><small>Hard conflicts</small><strong>{progress>70?"0":"—"}</strong></span><span><small>Elapsed</small><strong>{running?"06:42":"00:00"}</strong></span></div>
        <div className="trace-chart">{[22,28,37,42,55,59,67,71,74,78,82,86].map((h,i)=><i key={i} style={{height:`${Math.min(h,progress)}%`}}/>)}</div>
        <div className="log-lines"><span><time>14:08:12</time> Input and policy hashes verified</span><span><time>14:08:14</time> Pre-solve sanity checks passed</span><span><time>14:09:36</time> Valid incumbent found · 0 hard conflicts</span><span><time>14:13:08</time> New global best · reward 5</span></div>
      </Card>
    </div>
  </>;
}

function Workspace() {
  const [events,setEvents]=useState(scheduleEvents); const [filter,setFilter]=useState("All sections"); const [edit,setEdit]=useState<ScheduleEvent|null>(null);
  const visible=filter==="All sections"?events:events.filter(e=>e.section===filter);
  return <><PageHeader page="workspace" action={<><Button variant="secondary" icon={<RefreshCw size={15}/>}>Version history</Button><Button icon={<Check size={15}/>}>Submit for review</Button></>}/>
    <div className="workspace-bar"><div><Badge tone="warning">Draft v8</Badge><span>Last saved 4 minutes ago</span></div><div><Select value={filter} onChange={setFilter}><option>All sections</option><option>BSIT 3A</option><option>BSCS 2A</option><option>BSIT 2A</option></Select><Button variant="secondary" icon={<SlidersHorizontal size={15}/>}>Filters</Button></div></div>
    <Card className="timetable-card">
      <div className="timetable"><div className="time-head"/>{days.map(d=><div className="day-head" key={d}><strong>{d}</strong><span>{d==="Monday"?"10 Aug":d==="Tuesday"?"11 Aug":d==="Wednesday"?"12 Aug":d==="Thursday"?"13 Aug":"14 Aug"}</span></div>)}{times.slice(0,7).map((t,ti)=><div className="time-row" style={{gridRow:ti+2}} key={t}>{t}</div>)}{days.map((d,di)=>times.slice(0,7).map((t,ti)=><div className="grid-cell" style={{gridColumn:di+2,gridRow:ti+2}} key={d+t}/>))}
        {visible.map(e=>{const di=days.indexOf(e.day),ti=times.indexOf(e.time);return <button onClick={()=>setEdit(e)} key={e.id} className={cn("event",e.color)} style={{gridColumn:di+2,gridRow:`${ti+2} / span 2`}}><span>{e.code}</span><strong>{e.title}</strong><small>{e.section} · {e.room}</small><small>{e.faculty}</small></button>})}
      </div>
      <div className="timetable-footer"><span><i className="blue"/>Lecture</span><span><i className="teal"/>Computer laboratory</span><span><i className="violet"/>Project / flexible</span><span><i className="gold"/>General education</span><span className="push"><ShieldCheck size={15}/> Independently validated · 0 hard conflicts</span></div>
    </Card>
    {edit&&<div className="modal-backdrop" onMouseDown={()=>setEdit(null)}><div className="modal" onMouseDown={e=>e.stopPropagation()}><div className="card-head"><div><Badge tone="blue">{edit.code}</Badge><h2>Edit scheduled event</h2></div><button className="icon-btn" onClick={()=>setEdit(null)}><X size={18}/></button></div><p>{edit.title} · {edit.section}</p><div className="form-grid"><Select label="Day" value={edit.day} onChange={v=>setEdit({...edit,day:v})}>{days.map(d=><option key={d}>{d}</option>)}</Select><Select label="Start time" value={edit.time} onChange={v=>setEdit({...edit,time:v})}>{times.map(t=><option key={t}>{t}</option>)}</Select><Select label="Room" value={edit.room} onChange={v=>setEdit({...edit,room:v})}>{rooms.map(r=><option key={r.room}>{r.room}</option>)}</Select><Select label="Faculty" value={edit.faculty} onChange={v=>setEdit({...edit,faculty:v})}>{faculty.map(f=><option key={f.name}>{f.name}</option>)}</Select></div><div className="inline-note success"><ShieldCheck size={17}/><span><strong>Proposed move is valid</strong><small>No hard conflicts · estimated soft penalty +8</small></span></div><label className="check-row"><input type="checkbox"/><span><strong>Pin this manual edit</strong><small>Future runs must respect this placement.</small></span></label><div className="modal-actions"><Button variant="secondary" onClick={()=>setEdit(null)}>Cancel</Button><Button onClick={()=>{setEvents(events.map(e=>e.id===edit.id?edit:e));setEdit(null)}} icon={<Save size={15}/>}>Commit change</Button></div></div></div>}
  </>;
}

function RepairPage() {
  const [step,setStep]=useState(1);
  return <><PageHeader page="repair" action={<Badge tone="warning"><Sparkles size={12}/> Simulated repair</Badge>}/>
    <div className="repair-steps">{["Declare disruption","Set protection scope","Review repair diff","Approve"].map((s,i)=><div className={cn(i+1<=step&&"active")} key={s}><span>{i+1<step?<Check size={14}/>:i+1}</span><strong>{s}</strong></div>)}</div>
    {step<3?<div className="generate-layout"><Card><div className="card-head"><div><h2>{step===1?"Disruption details":"Protection & movement budget"}</h2><p>Baseline: Published v7 · Aug 4, 2026</p></div></div>{step===1?<div className="stack-form"><Select label="Disruption type"><option>Room unavailable</option><option>Faculty unavailable</option><option>Slot blocked</option><option>Section added</option></Select><Select label="Affected resource"><option>ICT Lab 2</option></Select><div className="form-grid"><label><span>Effective from</span><input type="date" defaultValue="2026-08-17"/></label><label><span>Until</span><input type="date" defaultValue="2026-08-21"/></label></div><label><span>Reason</span><textarea defaultValue="Network infrastructure maintenance and laboratory rewiring."/></label></div>:<div className="stack-form"><label><span>Maximum changed classes</span><input type="range" min="2" max="20" defaultValue="8"/></label><label className="check-row"><input type="checkbox" defaultChecked/><span><strong>Freeze unaffected Monday classes</strong><small>Protect 38 scheduled events from movement.</small></span></label><label className="check-row"><input type="checkbox" defaultChecked/><span><strong>Escalating repair radius</strong><small>Widen neighborhood only when local repair fails.</small></span></label></div>}<Button onClick={()=>setStep(step+1)} icon={<ArrowRight size={15}/>}>Continue</Button></Card><Card><h2>Impact preview</h2><div className="impact-number">4</div><p className="center">sessions directly affected</p><div className="impact-list"><span><strong>2</strong> faculty</span><span><strong>3</strong> sections</span><span><strong>1</strong> room</span></div><div className="inline-note"><ShieldCheck size={17}/><span><strong>Published schedule remains authoritative</strong><small>No changes apply until the repair is reviewed and approved.</small></span></div></Card></div>:
      <Card><div className="card-head"><div><h2>Proposed minimal-change diff</h2><p>4 forced changes · 2 discretionary ripple changes · 244 events preserved</p></div><Badge tone="success">FEASIBLE</Badge></div><div className="simulation-label"><Sparkles size={15}/><span>This is a simulated repair proposal, not an actual solver result.</span></div>
        <div className="diff-list">{[
          ["CS 214 · BSCS 2A","Mon 10:00 · ICT Lab 2","Mon 13:00 · ICT Lab 1","Room closure","Forced"],
          ["IT 213 · BSIT 2A","Fri 10:00 · ICT Lab 2","Fri 10:00 · ICT Lab 1","Room closure","Forced"],
          ["IT 325 · BSIT 3A","Tue 09:00 · ICT Lab 1","Tue 10:00 · ICT Lab 1","Make room for displaced lab","Ripple"],
        ].map(r=><div className="diff-row" key={r[0]}><div><strong>{r[0]}</strong><Badge tone={r[4]==="Forced"?"danger":"warning"}>{r[4]}</Badge></div><span><small>Before</small>{r[1]}</span><ArrowRight size={17}/><span><small>After</small>{r[2]}</span><span><small>Reason</small>{r[3]}</span><button className="icon-btn"><LockKeyhole size={16}/></button></div>)}</div><div className="approval-bar"><span><ShieldCheck size={18}/><span><strong>Hard validation passed</strong><small>0 room, faculty, or section conflicts</small></span></span><div><Button variant="secondary" onClick={()=>setStep(1)}>Discard</Button><Button onClick={()=>setStep(4)} icon={<Check size={15}/>}>{step===4?"Approved":"Approve repair draft"}</Button></div></div>
      </Card>}
  </>;
}

function Diagnostics() {
  const [expanded,setExpanded]=useState(0);
  return <><PageHeader page="diagnostics" action={<Button variant="secondary" icon={<Download size={15}/>}>Export report</Button>}/>
    <div className="diagnostic-banner"><span><AlertTriangle size={22}/></span><div><Badge tone="danger">INFEASIBLE · PROVEN</Badge><h2>Lab capacity conflict for BSIT second-year offerings</h2><p>Under the exact policy snapshot and input model, the selected constraint groups cannot all hold simultaneously.</p></div><div><small>Diagnostic confidence</small><strong>High</strong><small>Sufficient core · not necessarily minimal</small></div></div>
    <div className="diagnostic-layout"><Card><div className="card-head"><div><h2>Conflicting rule groups</h2><p>Core extracted from controlled assumption groups</p></div></div>
      {[
        ["H05","Room suitability","14 required computer-lab hours exceed 12 compatible available hours during Mon–Wed.","4 offerings"],
        ["H07","Permitted teaching windows","BSIT 2A is restricted to the 08:00–15:00 teaching window.","1 section"],
        ["H08","Locked institutional events","Two compatible lab slots are blocked by fixed campus events.","2 locks"],
      ].map((x,i)=><button className="core-row" onClick={()=>setExpanded(i===expanded?-1:i)} key={x[0]}><span className="rule-code hard">{x[0]}</span><span><strong>{x[1]}</strong><small>{x[2]}</small>{expanded===i&&<p>Evidence verified against input snapshot SNAP-2026-1-008 and policy POL-2026-1.4.</p>}</span><Badge tone="danger">{x[3]}</Badge><ChevronDown size={16}/></button>)}
    </Card><Card><div className="card-head"><div><h2>Candidate relaxations</h2><p>Administrative options · not automatic policy changes</p></div></div>
      <div className="relaxations">{[
        ["Open ICT Lab 1 on Wednesday 15:00–17:00","Resolves estimated shortage","Low institutional impact"],
        ["Review one locked campus event","Releases 2 compatible lab-hours","Requires registrar approval"],
        ["Authorize Friday afternoon window","Adds 4 potential lab-hours","Affects BSIT 2A cohort"],
      ].map((r,i)=><div key={r[0]}><span>{i+1}</span><div><strong>{r[0]}</strong><p>{r[1]}</p><small>{r[2]}</small></div><button className="link">Evaluate</button></div>)}</div>
      <div className="proof-note"><CircleHelp size={18}/><p><strong>What this result means</strong>This run proves infeasibility only for the exact frozen model. Suggestions are candidate relaxations and require institutional review.</p></div>
    </Card></div>
  </>;
}

function Analytics() {
  return <><PageHeader page="analytics" action={<Select><option>Draft v8</option><option>Published v7</option></Select>}/>
    <div className="metrics-grid"><Metric label="Coverage" value="98.4%" delta="4 unassigned meetings" icon={<ClipboardCheck/>}/><Metric label="Mean faculty load" value="16.2" delta="MAD 1.8 units" icon={<Users/>} tone="violet"/><Metric label="Room utilization" value="76.2%" delta="Peak Wednesday · 82%" icon={<Building2/>} tone="gold"/><Metric label="Soft penalty" value="1,284" delta="−12.6% from v7" icon={<Activity/>} tone="green"/></div>
    <div className="analytics-grid"><Card><div className="card-head"><div><h2>Faculty workload distribution</h2><p>Units by comparable full-time faculty cohort</p></div><Badge tone="neutral">Mean 16.2</Badge></div><div className="bar-chart">{[["M. Santos",18],["A. Reyes",17],["L. Cruz",15],["J. Ramos",12],["P. Flores",19],["C. Garcia",16]].map(([n,v])=><div key={n}><span>{n}</span><i><b style={{width:`${Number(v)/21*100}%`}}/></i><strong>{v}</strong></div>)}</div></Card>
      <Card><div className="card-head"><div><h2>Room utilization</h2><p>Used compatible hours by weekday</p></div></div><div className="heatmap">{days.map((d,di)=><div key={d}><strong>{d.slice(0,3)}</strong>{[62,75,84,56,71,81].map((v,i)=><span key={i} style={{opacity:.25+(v+(di*3))*.007}} title={`${Math.min(v+di*3,96)}%`}>{Math.min(v+di*3,96)}</span>)}</div>)}</div><div className="heat-legend"><span>Lower</span><i/><i/><i/><i/><span>Higher</span></div></Card>
      <Card className="span-2"><div className="card-head"><div><h2>Objective improvement trace</h2><p>Simulated best incumbent over elapsed time</p></div><Badge tone="warning">Simulated</Badge></div><svg className="line-chart" viewBox="0 0 900 190" role="img" aria-label="Objective penalty decreasing over time"><path className="gridline" d="M40 30H880M40 75H880M40 120H880M40 165H880"/><polyline points="40,24 100,48 160,68 220,72 280,96 340,102 400,121 460,127 520,141 580,142 640,151 700,158 760,159 820,166 880,170"/><g>{[[40,24],[220,72],[400,121],[580,142],[760,159],[880,170]].map((p,i)=><circle key={i} cx={p[0]} cy={p[1]} r="4"/>)}</g></svg></Card>
    </div>
  </>;
}

function Benchmarks() {
  const [running,setRunning]=useState(false);
  const methods=[["Joint CP-SAT + adaptive ALNS","98.4%","1,284","06:42","0"],["Joint CP-SAT only","98.0%","1,472","05:00","0"],["Phased CP-SAT baseline","94.8%","1,986","05:00","0"],["Plain genetic algorithm","91.6%","2,341","05:00","2"],["Recorded manual schedule","96.0%","—","Descriptive","3"]];
  return <><PageHeader page="benchmarks" action={<Button onClick={()=>setRunning(!running)} icon={running?<X size={15}/>:<Play size={15}/>}>{running?"Cancel simulated run":"New experiment"}</Button>}/>
    <div className="notice"><FlaskConical size={16}/><strong>Research mode</strong><span>Outcomes are fictional prototype data. No comparative performance claim is established.</span></div>
    <Card><div className="experiment-head"><div><Badge tone="blue">EXP-026</Badge><h2>Matched algorithm comparison · Campus Pilot S1</h2><p>30 seeded repetitions · 5 min budget · SNAP-2026-1-008 · identical policy and hardware</p></div><Badge tone={running?"blue":"success"}>{running?"RUNNING 3/30":"COMPLETE"}</Badge></div>
      <DataTable headers={["Method","Feasibility rate","Median penalty","Median runtime","Hard conflicts"]} rows={methods.map((m,i)=>[
        <div><strong>{m[0]}</strong><small>{i===0?"Proposed condition D":i===4?"Descriptive reference":"Required baseline"}</small></div>,m[1],m[2],m[3],<Badge tone={m[4]==="0"?"success":"danger"}>{m[4]}</Badge>
      ])}/>
    </Card>
    <div className="benchmark-bottom"><Card><h2>Experiment controls</h2><div className="form-grid"><Select label="Dataset"><option>Campus Pilot S1</option></Select><label><span>Repetitions</span><input value="30" readOnly/></label><label><span>Time budget</span><input value="300 seconds" readOnly/></label><label><span>Seed sequence</span><input value="104729 + run index" readOnly/></label></div><div className="inline-note"><ShieldCheck size={17}/><span><strong>Matched comparison</strong><small>Same instance, objective definitions, policy, hardware, and stopping rules.</small></span></div></Card>
    <Card><h2>Reproducibility record</h2><div className="repro-list"><span><small>Input hash</small><code>f8a2…c91d</code></span><span><small>Policy hash</small><code>4e17…98bc</code></span><span><small>Model version</small><code>joint-v0.8.2</code></span><span><small>Compute profile</small><code>8 vCPU · 16 GB</code></span></div><Button variant="secondary" icon={<Download size={15}/>}>Export thesis CSV</Button></Card></div>
  </>;
}

function FacultyPortal() {
  const [view,setView]=useState("schedule");
  return <><PageHeader page="portal" action={<Badge tone="success">Published v7</Badge>}/>
    <div className="portal-welcome"><div className="avatar big">MS</div><div><p>Welcome back,</p><h2>Dr. Maria Santos</h2><span>Information Technology · Full-time faculty</span></div><div><small>Current workload</small><strong>18 / 21 units</strong><div className="progress"><span style={{width:"86%"}}/></div></div></div>
    <div className="tabs portal-tabs"><button className={view==="schedule"?"active":""} onClick={()=>setView("schedule")}>My schedule</button><button className={view==="preferences"?"active":""} onClick={()=>setView("preferences")}>Availability & preferences</button><button className={view==="requests"?"active":""} onClick={()=>setView("requests")}>Change requests <span>1</span></button></div>
    {view==="schedule"?<div className="portal-grid"><Card><div className="card-head"><div><h2>This week</h2><p>AY 2026–2027 · First Semester</p></div><Button variant="secondary" icon={<Download size={15}/>}>Download</Button></div><div className="personal-list">{scheduleEvents.filter(e=>e.faculty.includes("Santos")).map(e=><div key={e.id}><span><strong>{e.day.slice(0,3)}</strong><small>{e.time}</small></span><i className={e.color}/><div><strong>{e.code} · {e.title}</strong><p>{e.section} · {e.room}</p></div><Badge tone="success">Confirmed</Badge></div>)}</div></Card><Card><h2>Preference summary</h2><div className="preference-score"><strong>87%</strong><span>preferences satisfied</span></div><div className="summary-list"><span><Check size={15}/> Tuesday morning protected</span><span><Check size={15}/> No classes after 17:00</span><span><Check size={15}/> Preferred courses assigned</span></div><button className="text-action" onClick={()=>setView("preferences")}>Update preferences <ArrowRight size={14}/></button></Card></div>:
    view==="preferences"?<Card><div className="card-head"><div><h2>Availability submission</h2><p>Window closes August 2, 2026 · hard unavailability is distinct from preferences</p></div><Badge tone="success">Submitted</Badge></div><div className="preference-options">{["Preferred","Available","Avoid","Unavailable"].map((x,i)=><button className={i===0?"active":""} key={x}><i className={`p${i}`}/>{x}</button>)}</div><div className="availability-grid compact"><div/>{days.map(d=><strong key={d}>{d.slice(0,3)}</strong>)}{times.slice(0,6).map(t=><><span key={t}>{t}</span>{days.map((d,i)=><button className={(i+(t.charCodeAt(1)))%5===0?"unavailable":(i%3===0?"available":"")} key={d+t}/>)}</>)}</div><div className="modal-actions"><Button variant="secondary">Reset</Button><Button icon={<Save size={15}/>}>Save submission</Button></div></Card>:
    <Card><div className="card-head"><div><h2>Change requests</h2><p>Requests route to the scheduling administrator for review.</p></div><Button icon={<Plus size={15}/>}>New request</Button></div><div className="empty-state"><Clock3/><h3>One request is under review</h3><p>IT 311 · Request to avoid Friday afternoon · submitted Jul 28</p><Badge tone="warning">In review</Badge></div></Card>}
  </>;
}

function Login({onLogin}:{onLogin:(r:Role)=>void}) {
  const [role,setRole]=useState<Role>("Administrator");
  return <main className="login-page"><section className="login-brand"><div className="brand-mark"><img src="/assets/prmsu-seal.png"/><span><strong>SchedWeave</strong><small>PRMSU Sta. Cruz</small></span></div><div><Badge tone="warning">Academic scheduling intelligence</Badge><h1>Build better timetables.<br/>Protect every constraint.</h1><p>A unified workspace for explainable schedule generation, repair, and academic resource planning.</p></div><footer>Frontend prototype · Optimization outcomes are simulated</footer></section><section className="login-panel"><div className="login-card"><img src="/assets/prmsu-seal.png"/><h2>Welcome to SchedWeave</h2><p>Sign in to your role-based workspace</p><label><span>Email address</span><input defaultValue="admin@prmsu.edu.ph"/></label><label><span>Password</span><input type="password" defaultValue="prototype"/></label><Select label="Prototype role" value={role} onChange={v=>setRole(v as Role)}>{["Administrator","Coordinator","Faculty","Researcher"].map(r=><option key={r}>{r}</option>)}</Select><Button onClick={()=>onLogin(role)}>Sign in to prototype <ArrowRight size={16}/></Button><small>This prototype does not perform real authentication.</small></div></section></main>;
}

function App() {
  const [page,setPage]=useState<PageId>("dashboard"); const [collapsed,setCollapsed]=useState(false);
  const [mobile,setMobile]=useState(false); const [role,setRole]=useState<Role>("Administrator"); const [loggedIn,setLoggedIn]=useState(true);
  const allowed = useMemo(()=>role==="Faculty"?["portal"]:role==="Researcher"?["dashboard","analytics","benchmarks"]:nav.flatMap(s=>s.items.map(i=>i.id)),[role]);
  useEffect(()=>{if(!allowed.includes(page as never))setPage(role==="Faculty"?"portal":"dashboard")},[role]);
  if(!loggedIn)return <Login onLogin={r=>{setRole(r);setLoggedIn(true)}}/>;
  const content:Record<PageId,ReactNode>={dashboard:<Dashboard go={setPage}/>,terms:<Terms/>,catalog:<Catalog/>,faculty:<FacultyPage/>,rooms:<RoomsPage/>,constraints:<ConstraintsPage/>,generate:<GenerationPage/>,workspace:<Workspace/>,repair:<RepairPage/>,diagnostics:<Diagnostics/>,analytics:<Analytics/>,benchmarks:<Benchmarks/>,portal:<FacultyPortal/>};
  return <div className="app-shell">
    {mobile&&<button className="mobile-overlay" onClick={()=>setMobile(false)} aria-label="Close navigation"/>}
    <aside className={cn("sidebar",collapsed&&"collapsed",mobile&&"mobile-open")}>
      <div className="logo"><img src="/assets/prmsu-seal.png"/>{!collapsed&&<span><strong>SchedWeave</strong><small>PRMSU Sta. Cruz</small></span>}</div>
      <nav>{nav.map(group=>{const items=group.items.filter(i=>allowed.includes(i.id as never));return items.length?<div className="nav-group" key={group.section}>{!collapsed&&<label>{group.section}</label>}{items.map(item=><button title={collapsed?item.label:undefined} key={item.id} className={page===item.id?"active":""} onClick={()=>{setPage(item.id);setMobile(false)}}><item.icon size={19}/>{!collapsed&&<span>{item.label}</span>}{item.id==="diagnostics"&&!collapsed&&<em>1</em>}</button>)}</div>:null})}</nav>
      <div className="sidebar-bottom"><button onClick={()=>setCollapsed(!collapsed)}>{collapsed?<PanelLeftOpen size={19}/>:<PanelLeftClose size={19}/>} {!collapsed&&<span>Collapse sidebar</span>}</button></div>
    </aside>
    <div className={cn("main-wrap",collapsed&&"wide")}>
      <header className="topbar"><button className="menu-btn" onClick={()=>setMobile(true)}><Menu size={20}/></button><div className="term-context"><span>Active term</span><strong>AY 2026–2027 · First Semester</strong><ChevronDown size={14}/></div><div className="top-actions"><button className="icon-btn"><Search size={18}/></button><button className="icon-btn bell"><Bell size={18}/><i/></button><div className="role-switch"><span className="avatar">{role==="Administrator"?"AS":role==="Coordinator"?"MR":role==="Faculty"?"MS":"RE"}</span><Select value={role} onChange={v=>setRole(v as Role)}>{["Administrator","Coordinator","Faculty","Researcher"].map(r=><option key={r}>{r}</option>)}</Select></div><button className="icon-btn" title="Sign out" onClick={()=>setLoggedIn(false)}><LogOut size={18}/></button></div></header>
      <main className="content">{content[page]}</main>
    </div>
  </div>;
}

export default App;
