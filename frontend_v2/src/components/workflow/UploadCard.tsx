import { motion } from "framer-motion";
import { FileUp, Upload } from "lucide-react";
import { useCallback } from "react";
import { useDropzone, type Accept } from "react-dropzone";
import { toast } from "sonner";

import { cn } from "@/lib/utils";

interface UploadCardProps {
  label: string;
  accept: Accept;
  fileTypeLabel: string;
  multiple?: boolean;
  maxFiles?: number;
  onFilesChange?: (files: File[]) => void;
}

export function UploadCard({
  label,
  accept,
  fileTypeLabel,
  multiple = false,
  maxFiles,
  onFilesChange,
}: UploadCardProps) {
  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      onFilesChange?.(acceptedFiles);
      // This used to announce "processing will be connected in a future phase",
      // which was untrue once parsing worked and actively misled the user about
      // whether their file had been read.
      const names = acceptedFiles.map((file) => file.name).join(", ");
      toast.message(
        acceptedFiles.length > 1
          ? `${acceptedFiles.length} files selected`
          : "File selected",
        { description: names },
      );
    },
    [onFilesChange],
  );

  const { getRootProps, getInputProps, isDragActive, acceptedFiles } =
    useDropzone({
      onDrop,
      accept,
      maxFiles: multiple ? maxFiles : 1,
      multiple,
    });

  return (
    <div
      {...getRootProps()}
      className={cn(
        "cursor-pointer rounded-xl border-2 border-dashed bg-muted/20 px-6 py-10 text-center transition-colors",
        isDragActive
          ? "border-primary bg-primary/5"
          : "border-border hover:border-primary/40 hover:bg-primary/5",
      )}
    >
      <input {...getInputProps()} />

      <motion.div
        animate={isDragActive ? { scale: 1.05 } : { scale: 1 }}
        className="flex flex-col items-center gap-3"
      >
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
          {isDragActive ? (
            <FileUp className="h-6 w-6" />
          ) : (
            <Upload className="h-6 w-6" />
          )}
        </div>

        <div>
          <p className="font-medium text-foreground">{label}</p>
          <p className="mt-1 text-sm text-muted-foreground">
            {multiple
              ? `Drag and drop ${fileTypeLabel} files here, or click to browse`
              : `Drag and drop a ${fileTypeLabel} file here, or click to browse`}
          </p>
        </div>

        {acceptedFiles.length > 0 && (
          <div className="flex flex-wrap justify-center gap-2">
            {acceptedFiles.map((file) => (
              <p
                key={`${file.name}-${file.lastModified}`}
                className="rounded-full bg-primary/10 px-3 py-1 text-xs font-medium text-primary"
              >
                {file.name}
              </p>
            ))}
          </div>
        )}
      </motion.div>
    </div>
  );
}
