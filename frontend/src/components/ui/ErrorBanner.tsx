import { Bandeau } from './Bandeau'

/* Gardé pour ses appelants : c'est le bandeau de la charte, au ton « alerte ». */
export function ErrorBanner({ message, onDismiss }: { message: string; onDismiss?: () => void }) {
  return <Bandeau message={message} ton="alerte" onDismiss={onDismiss} />
}
