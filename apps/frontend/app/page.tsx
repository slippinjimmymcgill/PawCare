import Link from "next/link";

const features = [
  {
    number: "01",
    icon: "♡",
    title: "Know their story",
    description:
      "Keep each pet’s profile, health records, medications, and care history together.",
    tone: "bg-teal-50 text-teal-800",
  },
  {
    number: "02",
    icon: "⌕",
    title: "Make sense of symptoms",
    description:
      "Describe what you notice and get an urgency guide with clear limits and next steps.",
    tone: "bg-rose-50 text-rose-700",
  },
  {
    number: "03",
    icon: "✦",
    title: "Ask with context",
    description:
      "Explore pet-care questions with an assistant that brings relevant source material into view.",
    tone: "bg-violet-50/50 text-violet-700",
  },
];

export default function Home() {
  return (
    <div className="space-y-12 sm:space-y-16">
      <section className="relative isolate overflow-hidden rounded-[2rem] border border-teal-100 bg-white px-6 py-10 shadow-sm shadow-slate-900/[0.03] sm:px-10 sm:py-14 lg:px-14 lg:py-16">
        <div
          aria-hidden="true"
          className="absolute -right-20 -top-24 -z-10 h-80 w-80 rounded-full bg-teal-100/70 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="absolute -bottom-36 right-1/4 -z-10 h-72 w-72 rounded-full bg-violet-100/70 blur-3xl"
        />

        <div className="max-w-3xl lg:max-w-[58%]">
          <div className="inline-flex items-center gap-2 rounded-full border border-teal-100 bg-white/80 px-3 py-1.5 text-xs font-semibold text-teal-800 shadow-sm">
            <span className="h-2 w-2 rounded-full bg-teal-600" />
            Thoughtful support for everyday pet care
          </div>
          <h1 className="mt-6 text-4xl font-bold leading-[1.08] tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
            Better care begins with{" "}
            <span className="text-teal-700">understanding.</span>
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">
            PawCare brings pet profiles, health records, symptom guidance, and a
            source-aware assistant into one calm, organized space.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/register"
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 text-sm font-semibold text-white shadow-md shadow-teal-900/15 transition hover:-translate-y-0.5 hover:bg-teal-800"
            >
              Get started <span aria-hidden="true">→</span>
            </Link>
            <Link
              href="/login"
              className="inline-flex min-h-12 items-center justify-center rounded-xl border border-slate-200 bg-white/80 px-5 text-sm font-semibold text-slate-700 transition hover:border-teal-200 hover:bg-white hover:text-teal-800"
            >
              I already have an account
            </Link>
          </div>
          <p className="mt-5 max-w-xl text-xs leading-5 text-slate-500">
            PawCare offers informational support—not a veterinary diagnosis or a
            replacement for professional care.
          </p>
        </div>

        <aside className="mt-10 max-w-md rounded-2xl border border-white/80 bg-white/80 p-5 shadow-lg shadow-teal-950/[0.06] backdrop-blur lg:absolute lg:bottom-14 lg:right-14 lg:mt-0">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-teal-100 text-lg text-teal-800">
              ✦
            </span>
            <div>
              <p className="text-sm font-semibold text-slate-900">One place for the details</p>
              <p className="mt-1 text-xs leading-5 text-slate-600">
                Track care over time, then bring a clearer history to the next
                conversation with your veterinarian.
              </p>
            </div>
          </div>
        </aside>
      </section>

      <section aria-labelledby="features-heading">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-teal-700">
              Your pet’s care, connected
            </p>
            <h2
              id="features-heading"
              className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl"
            >
              Helpful tools for the moments in between.
            </h2>
          </div>
          <Link
            href="/pets"
            className="text-sm font-semibold text-teal-800 transition hover:text-teal-950"
          >
            Explore your workspace <span aria-hidden="true">→</span>
          </Link>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {features.map((feature) => (
            <article
              key={feature.number}
              className="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm shadow-slate-900/[0.02] transition hover:-translate-y-1 hover:border-teal-200 hover:shadow-lg hover:shadow-teal-950/[0.06] sm:p-6"
            >
              <div className="flex items-center justify-between">
                <span className={`flex h-11 w-11 items-center justify-center rounded-2xl text-xl ${feature.tone}`}>
                  {feature.icon}
                </span>
                <span className="text-xs font-semibold tracking-widest text-slate-300">
                  {feature.number}
                </span>
              </div>
              <h3 className="mt-5 text-lg font-bold tracking-tight text-slate-900">
                {feature.title}
              </h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">{feature.description}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
