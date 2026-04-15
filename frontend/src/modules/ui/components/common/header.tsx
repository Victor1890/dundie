import { AudioWaveform, User } from "lucide-react";

export function Header() {
  return (
    <header className="layout-container">
      <div className="relative z-10 px-5 py-4 md:p-4 shrink-0 flex justify-between items-center h-20.5">
        <div className="flex items-center gap-2">
          <AudioWaveform className="w-5 h-5" />
          <span className="text-sm font-medium">Research Preview</span>
        </div>

        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center">
            <User className="w-4 h-4 text-muted-foreground" />
          </div>
        </div>
      </div>
    </header>
  );
}
