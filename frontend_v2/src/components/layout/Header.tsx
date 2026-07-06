import { Moon, Sun } from "lucide-react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { useTheme } from "@/context/ThemeProvider";
import { getNavItemByPath } from "@/types/navigation";

export function Header() {
  const { pathname } = useLocation();
  const { theme, toggleTheme } = useTheme();
  const currentPage = getNavItemByPath(pathname);

  const handleThemeToggle = () => {
    toggleTheme();
    toast.success(
      theme === "light" ? "Dark mode enabled" : "Light mode enabled",
    );
  };

  return (
    <header className="sticky top-0 z-10 border-b border-border bg-background/80 backdrop-blur-md">
      <div className="flex h-16 items-center justify-between px-8">
        <div>
          <h2 className="text-lg font-semibold tracking-tight">
            {currentPage.title}
          </h2>
          <p className="text-xs text-muted-foreground">
            {currentPage.description}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="icon"
            onClick={handleThemeToggle}
            aria-label="Toggle theme"
          >
            {theme === "light" ? (
              <Moon className="h-4 w-4" />
            ) : (
              <Sun className="h-4 w-4" />
            )}
          </Button>
        </div>
      </div>
      <Separator />
    </header>
  );
}
