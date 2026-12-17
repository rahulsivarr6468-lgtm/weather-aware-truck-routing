export default function EmptyPlaceholder({ title, description, badgeText = 'Setup Phase' }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/80 bg-[#081123] px-6 py-14 text-center">
      <span className="mb-3 rounded-full border border-teal-500/30 bg-teal-500/10 px-3 py-1 text-xs font-medium text-teal-300">
        {badgeText}
      </span>
      <h3 className="text-base font-semibold text-slate-100">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-400">
        {description}
      </p>
    </div>
  )
}
