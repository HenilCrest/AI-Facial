// P2-RPTUI-012: Closing Summary — exactly four fixed categories, unchanged
// names from Phase 1 (`PHASE2_REPORT_TEMPLATE.md` §21.1, `phase2_closing_narrative.py`
// ::CLOSING_SUMMARY_CATEGORIES). Structure reused unchanged; content is
// optionally informed by scoring, never a fifth category.
import { Card } from "@/components/ui/Card";
import type { ClosingSummaryContent } from "@/services/reportService";

const CATEGORIES: { key: keyof ClosingSummaryContent; label: string }[] = [
  { key: "key_takeaways", label: "Key Takeaways" },
  { key: "strengths", label: "Strengths" },
  { key: "areas_for_improvement", label: "Areas for Improvement" },
  { key: "next_steps", label: "Next Steps" },
];

function asList(value: string | string[] | undefined): string[] {
  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

export interface ClosingSummaryProps {
  content?: ClosingSummaryContent;
}

export function ClosingSummary({ content }: ClosingSummaryProps) {
  if (!content) return null;

  return (
    <Card className="flex flex-col gap-md mt-lg">
      <h3 className="m-0">Closing Summary</h3>
      {CATEGORIES.map(({ key, label }) => {
        const items = asList(content[key]);
        if (items.length === 0) return null;
        return (
          <div key={key}>
            <h4 className="m-0 mb-xs text-sm text-slate">{label}</h4>
            <ul className="m-0 pl-lg">
              {items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </Card>
  );
}
