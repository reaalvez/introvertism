import type { NavGroup, PageId } from "@/types/navigation";

type SidebarNavGroupProps = {
  group: NavGroup;
  allowedPages: readonly PageId[];
  activePage: PageId;
  collapsed: boolean;
  onSelectPage: (page: PageId) => void;
};

export function SidebarNavGroup({
  group,
  allowedPages,
  activePage,
  collapsed,
  onSelectPage,
}: SidebarNavGroupProps) {
  const items = group.items.filter((item) => allowedPages.includes(item.id));

  if (items.length === 0) {
    return null;
  }

  return (
    <div className="nav-group">
      {!collapsed && <label>{group.section}</label>}
      {items.map((item) => {
        const Icon = item.icon;
        return (
          <button
            title={collapsed ? item.label : undefined}
            key={item.id}
            className={activePage === item.id ? "active" : ""}
            onClick={() => onSelectPage(item.id)}
          >
            <Icon size={19} />
            {!collapsed && <span>{item.label}</span>}
            {item.id === "diagnostics" && !collapsed && <em>1</em>}
          </button>
        );
      })}
    </div>
  );
}
