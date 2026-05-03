import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'

interface HealthResponse {
  status: string
}

function App() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['health'],
    queryFn: () => get<HealthResponse>('/healthz'),
  })

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-950 text-white">
      <div className="text-center">
        <h1 className="text-2xl font-semibold tracking-tight">
          Carbon Optimization Platform
        </h1>
        <p className="mt-4 text-sm text-gray-400">
          API status:{' '}
          {isLoading ? (
            <span className="text-yellow-400">checking…</span>
          ) : isError ? (
            <span className="text-red-400">error</span>
          ) : (
            <span className="text-green-400">{data?.status}</span>
          )}
        </p>
      </div>
    </div>
  )
}

export default App
