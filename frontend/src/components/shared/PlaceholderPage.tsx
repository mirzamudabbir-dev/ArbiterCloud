interface PlaceholderPageProps {
  title: string
}

export default function PlaceholderPage({ title }: PlaceholderPageProps) {
  return (
    <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-surface-border">
      <p className="text-sm text-content-muted">{title} — coming soon</p>
    </div>
  )
}
