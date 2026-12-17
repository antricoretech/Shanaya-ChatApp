export default function ChatLoading() {
  return (
    <div className="mx-auto grid h-[calc(100dvh-10.5rem)] max-w-6xl gap-4 xl:grid-cols-[1fr_280px]">
      <div className="flex flex-col rounded-[28px] border border-white/10 bg-[#1a1423]/90 p-5">
        <div className="flex items-center gap-3 border-b border-white/10 pb-4">
          <div className="h-10 w-10 animate-pulse rounded-full bg-white/10" />
          <div className="space-y-2">
            <div className="h-3.5 w-32 animate-pulse rounded bg-white/10" />
            <div className="h-2.5 w-20 animate-pulse rounded bg-white/10" />
          </div>
        </div>
        <div className="flex-1 space-y-4 py-6">
          <div className="h-14 w-2/3 animate-pulse rounded-2xl bg-white/5" />
          <div className="ml-auto h-12 w-1/2 animate-pulse rounded-2xl bg-[#C77D96]/15" />
          <div className="h-16 w-3/4 animate-pulse rounded-2xl bg-white/5" />
        </div>
        <div className="h-12 w-full animate-pulse rounded-full bg-white/10" />
      </div>
      <div className="hidden rounded-[28px] border border-white/10 bg-[#1a1423]/90 p-4 xl:block">
        <div className="aspect-[4/5] w-full animate-pulse rounded-2xl bg-white/10" />
      </div>
    </div>
  );
}
