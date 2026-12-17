"use client";

import { Suspense, use, useState } from "react";
import Link from "next/link";
import { apiPost, getStoredToken } from "@/lib/api";
import type { AssistantMessageResponse } from "@/lib/types";
import { DisclaimerBanner } from "@/components/disclaimer-banner";

interface PageProps {
  params: Promise<{ id: string }>;
}

type SimulatedFailure = "" | "timeout" | "rate_limit" | "server_error";

type ChatMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; payload: AssistantMessageResponse };

const EXAMPLES = [
  "My dog vomited twice today — what should I watch for?",
  "What are the signs of breathing difficulty in cats?",
  "What should I know about toxins and birds?",
];

function ChatSkeleton() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <div className="h-24 animate-pulse rounded-3xl bg-slate-200" />
      <div className="h-64 animate-pulse rounded-3xl bg-slate-100" />
    </div>
  );
}

function PetChatContent({ params }: PageProps) {
  const { id: petId } = use(params);
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [simulatedFailure, setSimulatedFailure] = useState<SimulatedFailure>("");

  const sessionId = `demo-${petId}`;

  async function handleAsk(questionOverride?: string) {
    const question = (questionOverride ?? draft).trim();
    if (!question || sending) return;

    const token = getStoredToken();
    if (!token) {
      setError("Please log in before asking the assistant.");
      return;
    }

    setMessages((previous) => [
      ...previous,
      { id: `user-${Date.now()}`, role: "user", text: question },
    ]);
    setDraft("");
    setSending(true);
    setError(null);

    try {
      const response = await apiPost<AssistantMessageResponse>(
        `/api/v1/assistant/sessions/${encodeURIComponent(sessionId)}/messages`,
        {
          pet_id: petId,
          question,
          ...(simulatedFailure ? { simulated_failure: simulatedFailure } : {}),
        },
        token,
      );
      setMessages((previous) => [
        ...previous,
        { id: response.message_id, role: "assistant", payload: response },
      ]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The assistant could not answer that question.");
    } finally {
      setSending(false);
    }
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-emerald-700">
            Knowledge-base assistant
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
            Ask about pet health
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-600">
            Retrieval-only demo: answers are the cited passages themselves. No LLM summary is
            generated, and an unavailable provider degrades to these passages.
          </p>
        </div>
        <Link
          href={`/pets/${petId}`}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          ← Back to pet
        </Link>
      </header>

      <section className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
        <p className="text-xs font-bold uppercase tracking-[0.12em] text-emerald-900">
          <span aria-hidden="true">📚</span> Mode: retrieval_only
        </p>
        <p className="mt-1 text-sm text-emerald-900">
          Every substantive reply lists its source title, author, licence and citation. This is not
          a diagnosis, prescription or dosage advice.
        </p>
      </section>

      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void handleAsk();
          }}
          className="space-y-3"
        >
          <label htmlFor="assistant-question" className="block text-sm font-semibold text-slate-800">
            Your question
          </label>
          <textarea
            id="assistant-question"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            rows={3}
            maxLength={2000}
            placeholder="Ask about a symptom, prevention, or what to watch for…"
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-emerald-400 focus:outline-none focus:ring-2 focus:ring-emerald-100"
          />
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label htmlFor="simulate-failure" className="block text-xs font-semibold text-slate-600">
                Simulate provider failure (demo)
              </label>
              <select
                id="simulate-failure"
                value={simulatedFailure}
                onChange={(event) => setSimulatedFailure(event.target.value as SimulatedFailure)}
                className="mt-1 rounded-lg border border-slate-200 px-2 py-2 text-sm"
              >
                <option value="">None</option>
                <option value="timeout">Timeout</option>
                <option value="rate_limit">Rate limit (429)</option>
                <option value="server_error">Server error (5xx)</option>
              </select>
            </div>
            <button
              type="submit"
              disabled={sending || !draft.trim()}
              className="rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:from-emerald-700 hover:to-teal-600 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {sending ? "Retrieving…" : "Ask assistant"}
            </button>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => void handleAsk(example)}
              disabled={sending}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-100 disabled:opacity-60"
            >
              {example}
            </button>
          ))}
        </div>

        {error ? (
          <p role="alert" className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
            {error}
          </p>
        ) : null}
      </section>

      {messages.length === 0 ? (
        <section className="rounded-3xl border border-dashed border-slate-300 bg-white/60 p-10 text-center">
          <p className="text-3xl" aria-hidden="true">
            💬
          </p>
          <h2 className="mt-3 text-base font-semibold text-slate-700">No messages yet</h2>
          <p className="mx-auto mt-1 max-w-sm text-sm text-slate-500">
            Ask a question or choose an example. Cited passages will appear below with the standard
            disclaimer.
          </p>
        </section>
      ) : (
        <div className="space-y-5">
          {messages.map((message) =>
            message.role === "user" ? (
              <div key={message.id} className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-cyan-600 px-4 py-3 text-sm text-white shadow-sm">
                  {message.text}
                </div>
              </div>
            ) : (
              <article
                key={message.id}
                className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-bold uppercase tracking-[0.12em] text-emerald-800">
                    <span aria-hidden="true">📚</span> Retrieval-only passages
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {message.payload.elapsed_ms} ms · {message.payload.sources.length} source(s)
                  </p>
                </div>

                <p
                  role="status"
                  className="mt-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700"
                >
                  {message.payload.notice}
                </p>
                <p className="mt-3 text-sm leading-relaxed text-slate-800">{message.payload.answer}</p>

                <ol className="mt-4 space-y-3">
                  {message.payload.sources.map((source) => (
                    <li key={source.n} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                      <p className="text-sm font-semibold text-slate-800">
                        [{source.n}] {source.title}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {source.author || "Unknown author"} · {source.license} · {source.citation}
                      </p>
                      <p className="mt-2 text-sm leading-relaxed text-slate-700">{source.text}</p>
                      {source.url ? (
                        <a
                          href={source.url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-2 inline-block text-xs font-semibold text-emerald-700 hover:underline"
                        >
                          View source ↗
                        </a>
                      ) : null}
                    </li>
                  ))}
                </ol>

                <div className="mt-4">
                  <DisclaimerBanner disclaimers={message.payload.disclaimers} />
                </div>
              </article>
            ),
          )}
        </div>
      )}
    </main>
  );
}

export default function PetChatPage({ params }: PageProps) {
  return (
    <Suspense fallback={<ChatSkeleton />}>
      <PetChatContent params={params} />
    </Suspense>
  );
}
