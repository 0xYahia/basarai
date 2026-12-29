'use client'

import { useEffect, useState } from 'react'
import { apiRequest } from '@/lib/api'
import type { ProviderKey } from '@/types'

export interface ActiveKeys {
  openaiActive: boolean
  geminiActive: boolean
}

interface UseActiveKeysResult {
  activeKeys: ActiveKeys
  /** Backend draws free placeholder images, so no provider key is needed. */
  testMode: boolean
  /** Server has Cloudflare credentials: free AI images without a brand key. */
  cloudflareEnabled: boolean
  loading: boolean
  error: string | null
  refetch: () => Promise<void>
}

export function useActiveKeys(brandId: string): UseActiveKeysResult {
  const [activeKeys, setActiveKeys] = useState<ActiveKeys>({
    openaiActive: false,
    geminiActive: false,
  })
  const [testMode, setTestMode] = useState(false)
  const [cloudflareEnabled, setCloudflareEnabled] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const health = await apiRequest<{
        image_test_mode?: boolean
        cloudflare_enabled?: boolean
      }>('/health')
      setTestMode(health.image_test_mode === true)
      setCloudflareEnabled(health.cloudflare_enabled === true)
    } catch {
      setTestMode(false)
      setCloudflareEnabled(false)
    }
    try {
      const keys = await apiRequest<ProviderKey[]>(`/brands/${brandId}/keys`)
      setActiveKeys({
        openaiActive: keys.some(k => k.provider === 'openai' && k.is_active),
        geminiActive: keys.some(k => k.provider === 'gemini' && k.is_active),
      })
    } catch (err) {
      setActiveKeys({ openaiActive: false, geminiActive: false })
      setError(err instanceof Error ? err.message : 'Failed to load keys')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brandId])

  return { activeKeys, testMode, cloudflareEnabled, loading, error, refetch: load }
}
