export const formatDuration = (seconds: number) => {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
};

export const formatLatency = (latency: number) => new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(latency);