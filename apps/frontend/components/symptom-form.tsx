"use client";

import { useState } from "react";
import type {
  AssessmentCreatePayload,
  AssessmentDurationPayload,
  StructuredInputsPayload,
} from "@/lib/types";

const SEVERITIES = ["mild", "moderate", "severe", "unknown"] as const;
const APPETITES = [
  { value: "no_appetite", label: "Not eating" },
  { value: "reduced_appetite", label: "Eating less" },
] as const;
const BEHAVIORS = [
  { value: "lethargic", label: "Lethargic" },
  { value: "weak", label: "Weak" },
  { value: "restless", label: "Restless" },
  { value: "panting", label: "Panting" },
  { value: "hiding", label: "Hiding" },
  { value: "vocalizing", label: "Vocalizing" },
] as const;

export function SymptomForm({
  petId,
  petLabel,
  submitting,
  error,
  onSubmit,
}: {
  petId: string;
  petLabel?: string;
  submitting: boolean;
  error?: string | null;
  onSubmit: (payload: AssessmentCreatePayload) => void;
}) {
  const [text, setText] = useState("");
  const [durationValue, setDurationValue] = useState("");
  const [durationUnit, setDurationUnit] = useState<AssessmentDurationPayload["unit"]>("days");
  const [severity, setSeverity] = useState("");
  const [appetite, setAppetite] = useState("");
  const [behavior, setBehavior] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);

    const structured: StructuredInputsPayload = {};
    if (durationValue.trim()) {
      const value = Number(durationValue);
      if (!Number.isFinite(value) || value < 0 || value > 365) {
        setLocalError("Duration must be between 0 and 365.");
        return;
      }
      structured.duration = { value, unit: durationUnit };
    }
    if (severity) structured.severity = severity as StructuredInputsPayload["severity"];
    if (appetite) structured.appetite = appetite as StructuredInputsPayload["appetite"];
    if (behavior) structured.behavior = behavior as StructuredInputsPayload["behavior"];

    if (!text.trim() && Object.keys(structured).length === 0) {
      setLocalError("Describe the symptoms or choose at least one structured field.");
      return;
    }

    onSubmit({
      pet_id: petId,
      text: text.trim(),
      ...(Object.keys(structured).length ? { structured } : {}),
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div>
        <label htmlFor="assessment-pet" className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
          Pet
        </label>
        <select
          id="assessment-pet"
          value={petId}
          disabled
          className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700"
        >
          <option value={petId}>{petLabel || `Pet ${petId}`}</option>
        </select>
        <p className="mt-1 text-[11px] text-slate-500">
          Assessments are scoped to this pet. Change pet from the pet detail page.
        </p>
      </div>

      <div>
        <label htmlFor="symptom-text" className="block text-sm font-semibold text-slate-800">
          What have you noticed?
        </label>
        <textarea
          id="symptom-text"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={4000}
          rows={5}
          placeholder="For example: vomiting twice today, seems tired, not eating since yesterday."
          className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-100"
        />
      </div>

      <fieldset className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
        <legend className="px-1 text-xs font-bold uppercase tracking-wide text-slate-500">
          Optional structured details
        </legend>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="duration" className="block text-xs font-semibold text-slate-700">
              Duration
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="duration"
                type="number"
                min={0}
                max={365}
                value={durationValue}
                onChange={(event) => setDurationValue(event.target.value)}
                placeholder="2"
                className="w-24 rounded-lg border border-slate-200 px-2 py-2 text-sm"
              />
              <select
                aria-label="Duration unit"
                value={durationUnit}
                onChange={(event) =>
                  setDurationUnit(event.target.value as AssessmentDurationPayload["unit"])
                }
                className="flex-1 rounded-lg border border-slate-200 px-2 py-2 text-sm"
              >
                <option value="hours">hours</option>
                <option value="days">days</option>
                <option value="weeks">weeks</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="severity" className="block text-xs font-semibold text-slate-700">
              Severity
            </label>
            <select
              id="severity"
              value={severity}
              onChange={(event) => setSeverity(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-200 px-2 py-2 text-sm"
            >
              <option value="">Not specified</option>
              {SEVERITIES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="appetite" className="block text-xs font-semibold text-slate-700">
              Appetite
            </label>
            <select
              id="appetite"
              value={appetite}
              onChange={(event) => setAppetite(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-200 px-2 py-2 text-sm"
            >
              <option value="">Not specified</option>
              {APPETITES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="behavior" className="block text-xs font-semibold text-slate-700">
              Behaviour
            </label>
            <select
              id="behavior"
              value={behavior}
              onChange={(event) => setBehavior(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-200 px-2 py-2 text-sm"
            >
              <option value="">Not specified</option>
              {BEHAVIORS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </fieldset>

      {localError || error ? (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
          {localError || error}
        </p>
      ) : null}

      <button
        type="submit"
        disabled={submitting}
        className="w-full rounded-xl bg-gradient-to-r from-cyan-600 to-teal-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:from-cyan-700 hover:to-teal-700 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {submitting ? "Checking symptoms…" : "Run symptom assessment"}
      </button>
    </form>
  );
}
