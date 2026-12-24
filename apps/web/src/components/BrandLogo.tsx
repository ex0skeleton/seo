interface BrandLogoProps {
  collapsed?: boolean;
}

export function BrandLogo({ collapsed = false }: BrandLogoProps) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white/[0.06] border border-white/10 shadow-inner">
        <img
          src="/brand/seowiz-mark-dark.png"
          alt="SEOWiz icon"
          className="h-6 w-6 object-contain"
          draggable={false}
        />
      </div>
      {!collapsed && (
        <div className="flex flex-col leading-none">
          <div className="flex items-baseline gap-0.5 text-[15px] font-semibold tracking-tight text-white">
            <span>SEO</span>
            <span className="text-[#ff6a00]">Wiz</span>
          </div>
          <span className="mt-0.5 text-[10px] font-medium uppercase tracking-[0.14em] text-zinc-400">
            Local Suite
          </span>
        </div>
      )}
    </div>
  );
}
