import { formatDuration, formatLatency } from "../utils/format";
import { ConversationActivity } from "./ConversationActivity";

interface CallStatusHudProps {
  callDuration: number;
  label: string;
  color: string;
  bgColor: string;
  latency: number;
}

export function CallStatusHud({
  callDuration,
  label,
  color,
  bgColor,
  latency,
}: CallStatusHudProps) {
  return (
    <div className="w-full flex items-center justify-between">
      <ConversationActivity label={label} color={color} bgColor={bgColor} />

      <div className="flex items-center gap-4 text-xs font-mono text-muted-foreground">
        <span className="text-foreground">{formatDuration(callDuration)}</span>
        <span>Latency: {formatLatency(latency)}ms</span>
      </div>
    </div>
  );
}
