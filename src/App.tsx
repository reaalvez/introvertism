import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  ArrowRight, Bell, ChevronDown, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Search
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { NAV_GROUPS } from "@/config/navigation";
import { getAllowedPages, getDefaultPageForRole, ROLE_AVATARS, ROLES } from "@/config/roles";
import { AnalyticsPage } from "@/pages/analytics/AnalyticsPage";
import { BenchmarksPage } from "@/pages/benchmarks/BenchmarksPage";
import { CatalogPage } from "@/pages/catalog/CatalogPage";
import { ConstraintsPage } from "@/pages/constraints/ConstraintsPage";
import { DashboardPage } from "@/pages/dashboard/DashboardPage";
import { DiagnosticsPage } from "@/pages/diagnostics/DiagnosticsPage";
import { FacultyPage } from "@/pages/faculty/FacultyPage";
import { GenerationPage } from "@/pages/generation/GenerationPage";
import { FacultyPortalPage } from "@/pages/portal/FacultyPortalPage";
import { RepairPage } from "@/pages/repair/RepairPage";
import { RoomsPage } from "@/pages/rooms/RoomsPage";
import { TermsPage } from "@/pages/terms/TermsPage";
import { WorkspacePage } from "@/pages/workspace/WorkspacePage";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";
import { cn } from "@/utils/cn";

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
  const content:Record<PageId,ReactNode>={dashboard:<DashboardPage onNavigate={setPage}/>,terms:<TermsPage/>,catalog:<CatalogPage/>,faculty:<FacultyPage/>,rooms:<RoomsPage/>,constraints:<ConstraintsPage/>,generate:<GenerationPage/>,workspace:<WorkspacePage/>,repair:<RepairPage/>,diagnostics:<DiagnosticsPage/>,analytics:<AnalyticsPage/>,benchmarks:<BenchmarksPage/>,portal:<FacultyPortalPage/>};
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
