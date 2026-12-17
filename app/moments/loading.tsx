export default function MomentsLoading() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 py-4">
      <div className="h-8 w-44 animate-pulse rounded-xl bg-white/10" />
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div
            key={idx}
            className="overflow-hidden rounded-3xl border border-white/10 bg-[#1f1829] p-3 space-y-3"
          >
            <div className="aspect-[4/5] w-full animate-pulse rounded-2xl bg-white/10" />
            <div className="h-4 w-1/2 animate-pulse rounded bg-white/10" />
          </div>
        ))}
      </div>
    </div>
  );
}
