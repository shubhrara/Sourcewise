import { motion } from "framer-motion";
import { NavLink } from "react-router-dom";

import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import { NAV_ITEMS } from "@/types/navigation";

export function Sidebar() {
  return (
    <aside className="flex h-full w-64 flex-col bg-sidebar text-sidebar-foreground">
      <div className="px-6 py-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sidebar-accent text-sm font-bold text-white">
            SW
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight">SourceWise</p>
            <p className="text-xs text-slate-400">AI Procurement Analyst</p>
          </div>
        </div>
      </div>

      <Separator className="bg-sidebar-border" />

      <nav className="flex-1 space-y-1 px-3 py-4">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === "/"}
            className={({ isActive }) =>
              cn(
                "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "text-white"
                  : "text-slate-400 hover:bg-white/5 hover:text-slate-200",
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <motion.span
                    layoutId="sidebar-active"
                    className="absolute inset-0 rounded-lg bg-sidebar-accent"
                    transition={{ type: "spring", stiffness: 380, damping: 30 }}
                  />
                )}
                <item.icon className="relative z-10 h-4 w-4 shrink-0" />
                <span className="relative z-10">{item.title}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="px-6 py-4">
        <p className="text-xs text-slate-500">v2.1 — Phase 2</p>
      </div>
    </aside>
  );
}
