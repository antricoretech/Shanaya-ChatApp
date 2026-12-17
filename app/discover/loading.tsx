export default function DiscoverLoading() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 py-4">
      <div className="h-8 w-52 animate-pulse rounded-xl bg-white/10" />
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div
            key={idx}
            className="overflow-hidden rounded-3xl border border-white/10 bg-[#1f1829] p-3 space-y-3"
          >
            <div className="aspect-[3/4] w-full animate-pulse rounded-2xl bg-white/10" />
            <div className="h-4 w-2/3 animate-pulse rounded bg-white/10" />
            <div className="h-3 w-full animate-pulse rounded bg-white/5" />
          </div>
        ))}
      </div>
    </div>
  );
}
