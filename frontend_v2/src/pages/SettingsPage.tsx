import { motion } from "framer-motion";
import {
  AppWindow,
  Info,
  Laptop,
  Moon,
  RotateCcw,
  Sun,
} from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { useTheme } from "@/context/ThemeProvider";
import { getHealth, type HealthResponse } from "@/services/api";

export function SettingsPage() {
  const { setTheme } = useTheme();

  // Local settings states
  const [themePref, setThemePref] = useState<"light" | "dark" | "system">(() => {
    return (localStorage.getItem("sw-theme-pref") as "light" | "dark" | "system") || "system";
  });

  const [compactMode, setCompactMode] = useState(() => {
    return localStorage.getItem("sw-compact-mode") === "true";
  });

  const [reducedAnimations, setReducedAnimations] = useState(() => {
    return localStorage.getItem("sw-reduced-animations") === "true";
  });

  // Apply theme settings when themePref changes
  useEffect(() => {
    localStorage.setItem("sw-theme-pref", themePref);
    if (themePref === "system") {
      const isDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
      setTheme(isDark ? "dark" : "light");
    } else {
      setTheme(themePref);
    }
  }, [themePref, setTheme]);

  // Apply compact mode class
  useEffect(() => {
    localStorage.setItem("sw-compact-mode", String(compactMode));
    if (compactMode) {
      document.body.classList.add("compact-layout");
    } else {
      document.body.classList.remove("compact-layout");
    }
  }, [compactMode]);

  // Apply reduced animations
  useEffect(() => {
    localStorage.setItem("sw-reduced-animations", String(reducedAnimations));
  }, [reducedAnimations]);

  const handleReset = () => {
    setThemePref("system");
    setCompactMode(false);
    setReducedAnimations(false);
    toast.success("Preferences reset to system defaults", {
      description: "App settings have been cleared and restored.",
    });
  };

  // Live backend status. This replaced a hardcoded "Simulated Agent Mode"
  // badge, which claimed something about the backend that nothing verified.
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then((data) => {
        if (!cancelled) {
          setHealth(data);
          setHealthError(null);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setHealth(null);
          setHealthError(
            error instanceof Error ? error.message : "Backend unreachable",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-10 pb-12">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Settings</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Configure your local workspace interface, preferences, and view system status.
        </p>
      </div>

      <Separator />

      <div className="grid gap-6 md:grid-cols-2">
        {/* Left Column: Configuration */}
        <div className="space-y-6">
          {/* Theme Section */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3 }}
            className="rounded-2xl border border-border bg-card p-6 shadow-sm"
          >
            <h2 className="flex items-center gap-2 font-semibold text-foreground">
              <Sun className="h-4.5 w-4.5 text-primary" />
              Theme Mode
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Choose the appearance color palette of the application.
            </p>

            <div className="mt-4 grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setThemePref("light")}
                className={`flex flex-col items-center justify-center gap-2 rounded-xl border p-3.5 transition-all ${
                  themePref === "light"
                    ? "border-primary bg-primary/5 text-primary shadow-sm"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/30 hover:text-foreground"
                }`}
              >
                <Sun className="h-5 w-5" />
                <span className="text-xs font-medium">Light</span>
              </button>

              <button
                type="button"
                onClick={() => setThemePref("dark")}
                className={`flex flex-col items-center justify-center gap-2 rounded-xl border p-3.5 transition-all ${
                  themePref === "dark"
                    ? "border-primary bg-primary/5 text-primary shadow-sm"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/30 hover:text-foreground"
                }`}
              >
                <Moon className="h-5 w-5" />
                <span className="text-xs font-medium">Dark</span>
              </button>

              <button
                type="button"
                onClick={() => setThemePref("system")}
                className={`flex flex-col items-center justify-center gap-2 rounded-xl border p-3.5 transition-all ${
                  themePref === "system"
                    ? "border-primary bg-primary/5 text-primary shadow-sm"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/30 hover:text-foreground"
                }`}
              >
                <Laptop className="h-5 w-5" />
                <span className="text-xs font-medium">System</span>
              </button>
            </div>
          </motion.div>

          {/* Appearance Options */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1, duration: 0.3 }}
            className="rounded-2xl border border-border bg-card p-6 shadow-sm"
          >
            <h2 className="flex items-center gap-2 font-semibold text-foreground">
              <AppWindow className="h-4.5 w-4.5 text-primary" />
              Appearance Preferences
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Customize padding density and interface animations.
            </p>

            <div className="mt-5 space-y-4">
              <label className="flex items-start gap-3 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={compactMode}
                  onChange={(e) => setCompactMode(e.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-border text-primary focus:ring-primary/20"
                />
                <div>
                  <span className="text-sm font-medium text-foreground block">Compact Padding Density</span>
                  <span className="text-xs text-muted-foreground">
                    Reduce spacing in data grids, tables, and lists to show more information.
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-3 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={reducedAnimations}
                  onChange={(e) => setReducedAnimations(e.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-border text-primary focus:ring-primary/20"
                />
                <div>
                  <span className="text-sm font-medium text-foreground block">Reduced Animations</span>
                  <span className="text-xs text-muted-foreground">
                    Disable or minimize layout transitions and slide effects for performance.
                  </span>
                </div>
              </label>
            </div>
          </motion.div>
        </div>

        {/* Right Column: Status & Resources */}
        <div className="space-y-6">
          {/* About & Version Card */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15, duration: 0.3 }}
            className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4"
          >
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Info className="h-4.5 w-4.5" />
              </div>
              <div>
                <h2 className="font-semibold text-foreground">About SourceWise</h2>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                  SourceWise is an advanced AI-powered procurement analyst designed to assist sourcing managers
                  in reviewing RFQ packages, scoring supplier capabilities, and preparing executive award recommendations.
                </p>
              </div>
            </div>

            <Separator />

            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Application Version</span>
              <span className="font-medium text-foreground bg-muted px-2.5 py-0.5 rounded-full">v2.1 — Phase 2</span>
            </div>

            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Backend Connection</span>
              {health ? (
                <span className="flex items-center gap-1.5 font-medium text-green-600 dark:text-green-400">
                  <span className="h-2 w-2 rounded-full bg-green-500" />
                  Connected · {health.model}
                </span>
              ) : healthError ? (
                <span className="flex items-center gap-1.5 font-medium text-destructive">
                  <span className="h-2 w-2 rounded-full bg-destructive" />
                  {healthError}
                </span>
              ) : (
                <span className="flex items-center gap-1.5 font-medium text-muted-foreground">
                  <span className="h-2 w-2 rounded-full bg-muted-foreground animate-pulse" />
                  Checking…
                </span>
              )}
            </div>

            {health && (
              <div className="space-y-1.5 rounded-xl border border-border/60 bg-muted/10 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Persisted runs</span>
                  <span className="font-medium text-foreground">
                    {health.execution.total_runs}
                  </span>
                </div>
                {Object.entries(health.execution.by_execution_path).length === 0 && (
                  <p className="text-[11px] text-muted-foreground">
                    No analyses recorded yet.
                  </p>
                )}
                {Object.entries(health.execution.by_execution_path).map(
                  ([path, count]) => (
                    <div key={path} className="flex items-center justify-between">
                      <span className="font-mono text-[10px] text-muted-foreground">
                        {path}
                      </span>
                      <span className="text-foreground">{count}</span>
                    </div>
                  ),
                )}
              </div>
            )}
          </motion.div>

        </div>
      </div>

      <Separator />

      {/* Action Footer */}
      <div className="flex items-center justify-between">
        <Button
          variant="outline"
          onClick={handleReset}
          className="flex items-center gap-2 rounded-xl text-xs hover:bg-destructive/5 hover:text-destructive hover:border-destructive/30"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset UI Preferences
        </Button>

        <span className="text-[11px] text-muted-foreground">
          Preferences apply immediately and are stored in this browser.
        </span>
      </div>
    </div>
  );
}
