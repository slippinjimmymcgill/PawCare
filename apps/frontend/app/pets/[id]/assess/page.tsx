"use client";

import { Suspense, use, useState } from "react";
import Link from "next/link";
import { apiPost, getStoredToken } from "@/lib/api";
import type { AssessmentCreatePayload, AssessmentResult } from "@/lib/types";
import { AssessmentResultCard } from "@/components/assessment-result";
import { SymptomForm } from "@/components/symptom-form";

interface PageProps {
  params: Promise<{ id: string }>;
}

function AssessSkeleton() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <div className="h-24 animate-pulse rounded-3xl bg-slate-200" />
      <div className="h-64 animate-pulse rounded-3xl bg-slate-100" />
    </div>
  );
}

function PetAssessContent({ params }: PageProps) {
  const { id: petId } = use(params);
  const [result, setResult] = useState<AssessmentResult | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(payload: AssessmentCreatePayload) {
    const token = getStoredToken();
    if (!token) {
      setError("Please log in before running an assessment.");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const created = await apiPost<AssessmentResult>(
        "/api/v1/assessments",
        payload as unknown as Record<string, unknown>,
        token,
      );
      setResult(created);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The assessment could not be completed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-700">
            Symptom check
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
            Assess symptoms
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-600">
            Describe what you have observed. PawCare ranks possible concerns and shows an urgency
            level with veterinary guidance. It does not diagnose or prescribe.
          </p>
        </div>
        <Link
          href={`/pets/${petId}`}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          ← Back to pet
        </Link>
      </header>

      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-bold text-slate-900">Your observations</h2>
        <p className="mt-1 text-xs text-slate-500">
          Free text, structured fields, or both are accepted.
        </p>
        <div className="mt-5">
          <SymptomForm
            petId={petId}
            submitting={submitting}
            error={error}
            onSubmit={(payload) => void handleSubmit(payload)}
          />
        </div>
      </section>

      {result ? (
        <AssessmentResultCard result={result} />
      ) : (
        <section className="rounded-3xl border border-dashed border-slate-300 bg-white/60 p-10 text-center">
          <p className="text-3xl" aria-hidden="true">
            🩺
          </p>
          <h2 className="mt-3 text-base font-semibold text-slate-700">No result yet</h2>
          <p className="mx-auto mt-1 max-w-sm text-sm text-slate-500">
            Complete the form to see urgency, ranked concerns, confidence, sources, and the safety
            disclaimer together.
          </p>
        </section>
      )}
    </main>
  );
}

export default function PetAssessPage({ params }: PageProps) {
  return (
    <Suspense fallback={<AssessSkeleton />}>
      <PetAssessContent params={params} />
    </Suspense>
  );
}
