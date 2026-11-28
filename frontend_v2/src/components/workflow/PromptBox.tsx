import { motion } from "framer-motion";
import { ArrowUp } from "lucide-react";
import type { KeyboardEvent, ReactNode } from "react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface PromptBoxProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  helperText?: string;
  rows?: number;
  showSendButton?: boolean;
  onSend?: () => void;
  footer?: ReactNode;
}

export function PromptBox({
  value,
  onChange,
  placeholder = "What would you like SourceWise to help you with today?",
  helperText,
  rows = 4,
  showSendButton = false,
  onSend,
  footer,
}: PromptBoxProps) {
  const [isFocused, setIsFocused] = useState(false);

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (showSendButton && onSend && event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      onSend();
    }
  };

  const showFooter = helperText || showSendButton || footer;

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.35 }}
      className="w-full"
    >
      <div
        className={cn(
          "relative rounded-2xl border bg-card shadow-sm transition-shadow duration-300",
          isFocused
            ? "border-primary/40 shadow-primary/10 ring-2 ring-primary/20"
            : "border-border",
        )}
      >
        <textarea
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onFocus={() => setIsFocused(true)}
          onBlur={() => setIsFocused(false)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          rows={rows}
          className="w-full resize-none rounded-2xl bg-transparent px-5 py-4 text-base leading-relaxed text-foreground placeholder:text-muted-foreground focus:outline-none"
        />

        {showFooter && (
          <div className="flex items-center justify-between border-t border-border px-4 py-3">
            {footer ?? (
              <p className="text-xs text-muted-foreground">
                {helperText ??
                  (showSendButton
                    ? "Press Enter to send, Shift+Enter for a new line"
                    : "")}
              </p>
            )}
            {showSendButton && onSend && (
              <Button
                size="icon"
                className="h-9 w-9 rounded-xl"
                onClick={onSend}
                aria-label="Send prompt"
              >
                <ArrowUp className="h-4 w-4" />
              </Button>
            )}
          </div>
        )}
      </div>
    </motion.div>
  );
}
