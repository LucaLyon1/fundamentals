import { useEffect, useState } from 'react'
import { fetchMarkets, type IndexInfo, type Market } from './api'

/** Marchés disponibles et sélection courante (défaut : premier marché, premier indice). */
export function useNavigation() {
  const [markets, setMarkets] = useState<Market[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [marketId, setMarketId] = useState<string | null>(null)
  const [indexId, setIndexId] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchMarkets(controller.signal)
      .then((ms) => {
        setMarkets(ms)
        setError(null)
        setMarketId((m) => m ?? ms[0]?.id ?? null)
        setIndexId((i) => i ?? ms[0]?.indices[0]?.id ?? null)
      })
      .catch((e: Error) => {
        if (e.name !== 'AbortError') setError(e.message)
      })
    return () => controller.abort()
  }, [attempt])

  const market = markets?.find((m) => m.id === marketId) ?? null
  const index: IndexInfo | null = market?.indices.find((i) => i.id === indexId) ?? null

  return {
    markets,
    market,
    index,
    error,
    retry: () => setAttempt((a) => a + 1),
    selectMarket(id: string) {
      const next = markets?.find((m) => m.id === id)
      if (!next) return
      setMarketId(next.id)
      setIndexId(next.indices[0]?.id ?? null)
    },
    selectIndex: setIndexId,
    /** Sélection directe d'un marché et d'un indice (page d'une valeur ouverte par son URL). */
    select(market: string, index: string) {
      setMarketId(market)
      setIndexId(index)
    },
  }
}
