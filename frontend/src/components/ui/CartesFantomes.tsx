/**
 * Grille de cartes fantômes, aux dimensions d'une ModCard (image 112 px + corps ~84 px),
 * pour que l'arrivée du contenu ne décale pas la mise en page.
 */
export function CartesFantomes({ nombre = 6, libelle }: { nombre?: number; libelle: string }) {
  return (
    <div className="grid-cartes [--min:190px]" role="status" aria-live="polite" aria-label={libelle}>
      {Array.from({ length: nombre }, (_, i) => (
        <div key={i} className="card overflow-hidden flex flex-col" aria-hidden="true">
          <div className="bloc-fantome w-full h-28 rounded-none" />
          <div className="p-3 flex flex-col gap-2 flex-1">
            <div className="bloc-fantome h-4 w-3/4" />
            <div className="bloc-fantome h-3 w-full" />
            <div className="bloc-fantome h-6 w-24 mt-auto" />
          </div>
        </div>
      ))}
      <span className="sr-only">{libelle}</span>
    </div>
  )
}
