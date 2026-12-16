// Charte Carbone : pas de teinte d'identité, seulement des gris (texte blanc lisible sur chacun).
const COLORS = ['bg-zinc-600', 'bg-zinc-700', 'bg-zinc-800', 'bg-neutral-600', 'bg-neutral-700', 'bg-stone-600', 'bg-stone-700']

export function Avatar({ name, size = 7 }: { name: string; size?: number }) {
  const color = COLORS[name.charCodeAt(0) % COLORS.length]
  return (
    <div className={`w-${size} h-${size} rounded-full ${color} flex items-center justify-center text-xs font-bold text-white shrink-0 uppercase`}>
      {name[0]}
    </div>
  )
}
