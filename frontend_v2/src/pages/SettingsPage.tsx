import { motion } from "framer-motion";
import {
  AppWindow,
  BookOpen,
  ExternalLink,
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

  const handleSave = () => {
    toast.success("Settings saved successfully", {
      description: "Your local preferences have been updated.",
    });
  };

  const docLinks = [
    {
      title: "Supplier Sourcing Guidelines",
      description: "Standard operating procedures for evaluating supplier capability.",
      url: "#",
    },
    {
      title: "RFQ Analysis Compliance Manual",
      description: "Commercial evaluation criteria and compliance guidelines.",
      url: "#",
    },
    {
      title: "Sourcing Risk Assessment Framework",
      description: "Learn about the ten dimensions of supplier and geographic risk.",
      url: "#",
    },
    {
      title: "Negotiation Strategy Playbook",
      description: "Best practices for BATNA analysis and give-get concessions.",
      url: "#",
    },
  ];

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
              <span className="font-medium text-foreground bg-muted px-2.5 py-0.5 rounded-full">v2.0 — Phase 1</span>
            </div>

            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Backend Connection</span>
              <span className="flex items-center gap-1.5 font-medium text-blue-600 dark:text-blue-400">
                <span className="h-2 w-2 rounded-full bg-blue-500 animate-pulse" />
                Simulated Agent Mode
              </span>
            </div>
          </motion.div>

          {/* Documentation Links */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2, duration: 0.3 }}
            className="rounded-2xl border border-border bg-card p-6 shadow-sm"
          >
            <h2 className="flex items-center gap-2 font-semibold text-foreground mb-3">
              <BookOpen className="h-4.5 w-4.5 text-primary" />
              Documentation Reference
            </h2>
            <div className="space-y-3">
              {docLinks.map((doc, index) => (
                <a
                  key={index}
                  href={doc.url}
                  onClick={(e) => {
                    e.preventDefault();
                    toast.info("Documentation coming soon", {
                      description: `Reference for "${doc.title}" will be added to the manual library.`,
                    });
                  }}
                  className="group block rounded-xl border border-border/50 bg-muted/10 p-3 hover:bg-primary/5 hover:border-primary/20 transition-all"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-foreground group-hover:text-primary transition-colors">
                      {doc.title}
                    </span>
                    <ExternalLink className="h-3 w-3 text-muted-foreground group-hover:text-primary transition-colors" />
                  </div>
                  <p className="mt-1 text-[11px] leading-normal text-muted-foreground">{doc.description}</p>
                </a>
              ))}
            </div>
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

        <Button onClick={handleSave} className="rounded-xl px-6 text-xs font-medium">
          Save Settings
        </Button>
      </div>
    </div>
  );
}
