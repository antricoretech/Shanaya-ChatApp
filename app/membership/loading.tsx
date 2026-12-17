export default function MembershipLoading() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 py-6">
      <div className="h-10 w-64 animate-pulse rounded-xl bg-white/10" />
      <div className="grid gap-5 md:grid-cols-3">
        {Array.from({ length: 3 }).map((_, idx) => (
          <div
            key={idx}
            className="h-80 animate-pulse rounded-3xl border border-white/10 bg-[#1f1829]"
          />
        ))}
      </div>
    </div>
  );
}
