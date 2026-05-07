import { render, screen } from '@testing-library/react'
import KpiCard from './KpiCard'

describe('KpiCard', () => {
  it('renders label and value', () => {
    render(<KpiCard label="Cost Saved" value="$1,234" />)
    expect(screen.getByText('Cost Saved')).toBeInTheDocument()
    expect(screen.getByText('$1,234')).toBeInTheDocument()
  })

  it('renders unit when provided', () => {
    render(<KpiCard label="CO₂e Saved" value="89.3" unit="kg" />)
    expect(screen.getByText('kg')).toBeInTheDocument()
  })
})
