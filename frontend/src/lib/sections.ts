/* Les écrans du panneau. Un écran ajouté ici doit l'être aussi dans la barre du haut
   (components/layout/TopBar.tsx) et dans SECTION_TITLES (pages/dashboard/Dashboard.tsx). */
export type AdminSection =
  | 'overview' | 'dashboard' | 'mods' | 'maps' | 'players'
  | 'logs' | 'console' | 'library' | 'upload' | 'config' | 'presets' | 'admin' | 'consistency' | 'import' | 'earth' | 'servers'
  | 'install' | 'audit' | 'backup'
