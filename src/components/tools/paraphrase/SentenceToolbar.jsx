"use client";

import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { Copy, RefreshCw, Snowflake, Undo2 } from "lucide-react";
import { toast } from "react-toastify";

export default function SentenceToolbar({
  sentenceIndex,
  sentenceText,
  onRephrase,
  onFreeze,
  onUndo,
  className,
}) {
  const handleCopy = async () => {
    if (!sentenceText) return;
    try {
      await navigator.clipboard.writeText(sentenceText);
      toast.success("Sentence copied to clipboard");
    } catch (error) {
      toast.error("Failed to copy sentence");
    }
  };

  const handleRephrase = () => {
    if (onRephrase) {
      onRephrase(sentenceIndex);
    }
  };

  const handleFreeze = () => {
    if (onFreeze) {
      onFreeze(sentenceIndex, sentenceText);
    }
  };

  const handleUndo = () => {
    if (onUndo) {
      onUndo(sentenceIndex);
    }
  };

  return (
    <div
      className={cn(
        "sentence-toolbar",
        "flex items-center gap-1",
        "rounded-md border border-border bg-popover px-2 py-1",
        "shadow-lg",
        className,
      )}
      onClick={(e) => e.stopPropagation()}
    >
      <TooltipProvider delayDuration={200}>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="sentence-toolbar-btn h-7 w-7"
              onClick={handleRephrase}
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="top" className="text-xs">
            Rephrase this sentence
          </TooltipContent>
        </Tooltip>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="sentence-toolbar-btn h-7 w-7"
              onClick={handleCopy}
            >
              <Copy className="h-3.5 w-3.5" />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="top" className="text-xs">
            Copy sentence
          </TooltipContent>
        </Tooltip>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="sentence-toolbar-btn h-7 w-7"
              onClick={handleFreeze}
            >
              <Snowflake className="h-3.5 w-3.5" />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="top" className="text-xs">
            Freeze terms
          </TooltipContent>
        </Tooltip>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="sentence-toolbar-btn h-7 w-7"
              onClick={handleUndo}
            >
              <Undo2 className="h-3.5 w-3.5" />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="top" className="text-xs">
            Undo changes
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
    </div>
  );
}
