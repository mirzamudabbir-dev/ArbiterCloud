import { render, screen } from '@testing-library/react'
import type { Recommendation } from '@/types/api'
import RecommendationPanel from './RecommendationPanel'

function buildRecommendation(profileSource?: string): Recommendation {
  return {
    type: 'recommendation',
    id: 'rec-001',
    rank: 1,
    config: {
      hardware_id: 'a100-80gb',
      region: 'us-east-1',
      scheduled_at: null,
      precision: 'fp16',
      profile_source: profileSource,
    },
    predicted_co2e_kg: 10,
    predicted_cost_usd: 50,
    predicted_egress_cost_usd: 0,
    predicted_latency_ms: 100,
    confidence: 0.8,
    explanation: 'Switch to A100 for better cost/carbon balance.',
    naive_default_baseline: {
      config: { hardware_id: 'v100', region: 'us-east-1' },
      predicted_cost_usd: 80,
      predicted_co2e_kg: 15,
    },
    counterfactual_alternatives: [],
  }
}

describe('RecommendationPanel', () => {
  it('does not show the hardware-equivalence note by default', () => {
    render(<RecommendationPanel data={buildRecommendation('model_estimate')} />)
    expect(screen.queryByText(/not a model-specific benchmark/i)).not.toBeInTheDocument()
  })

  it('shows the hardware-equivalence explanatory note when profile_source is hardware_equivalence', () => {
    render(<RecommendationPanel data={buildRecommendation('hardware_equivalence')} />)
    expect(screen.getByText(/not a model-specific benchmark/i)).toBeInTheDocument()
  })
})
