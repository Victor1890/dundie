import { BookOpen, Lightbulb, Pencil, ArrowRight } from "lucide-react";
import type { ILyric } from "@/modules/voice-avatar/store/lyric.store";
import type { GrammarInsight } from "@/modules/voice-avatar/store/grammar.store";

const suggestionIcon = {
  correction: Pencil,
  vocabulary: BookOpen,
  tip: Lightbulb,
} as const;

const suggestionLabel = {
  correction: "Correction",
  vocabulary: "Vocabulary",
  tip: "Tip",
} as const;

interface GrammarLabPanelProps {
  insights: GrammarInsight[];
}

export function GrammarLabPanel({ insights }: GrammarLabPanelProps) {
  return (
    <div
      role="tabpanel"
      id="panel-insights"
      className="h-full overflow-y-auto p-5 space-y-4 bg-card"
    >
      <div className="space-y-1.5 border-b border-hairline pb-3">
        <h4 className="text-sm font-semibold text-foreground flex items-center gap-1.5">
          <BookOpen className="w-4 h-4 text-muted-foreground" />
          Grammar insights
        </h4>
        <p className="text-xs text-muted-foreground">
          Corrections and vocabulary suggestions from your live conversation.
        </p>
      </div>

      {!insights.length && (
        <div className="flex flex-col items-center justify-center py-16 text-center space-y-3 bg-card border border-hairline rounded-lg px-4">
          <BookOpen className="w-8 h-8 text-muted-foreground/60" />
          <div className="space-y-1">
            <p className="text-sm font-medium text-foreground">
              No insights yet
            </p>
            <p className="text-xs text-muted-foreground">
              Start speaking to see personalized feedback.
            </p>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {insights.map((insight) => (
          <div
            key={insight.id}
            className="border border-hairline rounded-lg p-3 space-y-2"
          >
            <div className="flex items-start gap-2">
              <span className="text-xs font-mono text-muted-foreground shrink-0 mt-0.5">
                You said
              </span>
              <p className="text-sm text-foreground">{insight.original}</p>
            </div>

            {insight.corrected !== insight.original && (
              <div className="flex items-start gap-2">
                <ArrowRight className="w-3.5 h-3.5 text-muted-foreground shrink-0 mt-0.5" />
                <p className="text-sm text-foreground font-medium">
                  {insight.corrected}
                </p>
              </div>
            )}

            {insight.suggestions.length && (
              <div className="space-y-1.5 pt-1">
                {insight.suggestions.map((sug, i) => {
                  const Icon = suggestionIcon[sug.type];
                  return (
                    <div key={i} className="flex items-start gap-2 text-xs">
                      <Icon className="w-3.5 h-3.5 text-muted-foreground shrink-0 mt-0.5" />
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-1.5">
                          <span className="text-muted-foreground">
                            {sug.original}
                          </span>
                          <ArrowRight className="w-3 h-3 text-muted-foreground" />
                          <span className="font-medium text-foreground">
                            {sug.replacement}
                          </span>
                          <span className="px-1.5 py-0.5 rounded bg-muted text-muted-foreground text-[10px] font-medium uppercase">
                            {suggestionLabel[sug.type]}
                          </span>
                        </div>
                        <p className="text-muted-foreground">
                          {sug.explanation}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
