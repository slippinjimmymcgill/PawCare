import type { AssessmentConcern, AssessmentResult } from "@/lib/types";
import { DisclaimerBanner } from "@/components/disclaimer-banner";
import { UrgencyBadge } from "@/components/urgency-badge";

function ConfidenceBar({ confidence }: { confidence: number }) {
  const percent = Math.round(confidence * 100);
  return (
    <div className="flex items-center gap-2">
      <div
        className="h-1.5 w-24 overflow-hidden rounded-full bg-slate-200"
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Model confidence"
      >
        <div className="h-full rounded-full bg-cyan-500" style={{ width: `${percent}%` }} />
      </div>
      <span className="text-xs font-semibold tabular-nums text-slate-600">{percent}%</span>
    </div>
  );
}

function ConcernList({ concerns }: { concerns: AssessmentConcern[] }) {
  if (!concerns.length) {
    return <p className="text-sm text-slate-500">No ranked concerns were produced.</p>;
  }

  return (
    <ol className="space-y-3">
      {concerns.map((concern) => (
        <li
          key={`${concern.condition_id}-${concern.rank}`}
          className="rounded-xl border border-slate-200 bg-white p-3"
        >
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-sm font-semibold text-slate-800">
                {concern.rank}. {concern.label}
              </p>
              <p className="text-[11px] text-slate-500">{concern.body_system}</p>
            </div>
            <ConfidenceBar confidence={concern.confidence} />
          </div>
          {concern.supporting_symptoms.length ? (
            <p className="mt-2 text-xs text-slate-500">
              Based on: {concern.supporting_symptoms.join(", ")}
            </p>
          ) : null}
        </li>
      ))}
    </ol>
  );
}

export function AssessmentResultCard({ result }: { result: AssessmentResult }) {
  const isEmergency = result.urgency === "emergency";

  return (
    <section aria-label="Assessment result" className="space-y-5">
      <div
        className={`rounded-2xl p-5 ${
          isEmergency
            ? "border-2 border-rose-400 bg-rose-50 shadow-md"
            : "border border-slate-200 bg-white shadow-sm"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-slate-500">
              Triage outcome
            </p>
            <div className="mt-2">
              <UrgencyBadge urgency={result.urgency} large />
            </div>
          </div>
          <p className="text-xs text-slate-500">
            Rule set {result.rule_set_version} · model urgency {result.model_urgency}
          </p>
        </div>
        {!result.saved ? (
          <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            This result could not be saved to your pet’s history, but the guidance below is still
            valid.
          </p>
        ) : null}
        {result.notice ? (
          <p className="mt-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
            {result.notice}
          </p>
        ) : null}
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
          <span aria-hidden="true">🩺</span> When to see a vet
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-700">{result.when_to_see_vet}</p>
      </section>

      {isEmergency ? (
        <details className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <summary className="cursor-pointer text-sm font-semibold text-slate-800">
            Possible concerns — information only, no home-care steps
          </summary>
          <div className="mt-4">
            <ConcernList concerns={result.concerns} />
          </div>
        </details>
      ) : (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Ranked concerns</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Text and percentage show confidence; never colour alone.
          </p>
          <div className="mt-4">
            <ConcernList concerns={result.concerns} />
          </div>
        </section>
      )}

      {result.uncertainty ? (
        <section className="rounded-2xl border border-amber-200 bg-amber-50 p-5">
          <h2 className="flex items-center gap-2 text-sm font-bold text-amber-900">
            <span aria-hidden="true">❓</span> Uncertainty
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-amber-900">
            {result.uncertainty_statement ||
              "The information is too limited to narrow this down safely."}
          </p>
        </section>
      ) : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-bold text-slate-900">Knowledge-base sources</h2>
        {result.sources.length ? (
          <ol className="mt-3 space-y-3">
            {result.sources.map((source) => (
              <li key={source.n} className="rounded-xl bg-slate-50 p-3 text-sm">
                <p className="font-semibold text-slate-800">
                  [{source.n}] {source.title}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {source.author || "Unknown author"} · {source.license} · {source.citation}
                </p>
                <p className="mt-2 leading-relaxed text-slate-700">{source.text}</p>
                {source.url ? (
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-block text-xs font-semibold text-cyan-700 hover:underline"
                  >
                    View source ↗
                  </a>
                ) : null}
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-2 text-sm text-slate-500">
            No knowledge-base passage was available for this description.
          </p>
        )}
      </section>

      <DisclaimerBanner disclaimers={result.disclaimers} />
    </section>
  );
}
