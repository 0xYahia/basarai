'use client'

import type { Provider } from '@/types'
import type { ActiveKeys } from '@/hooks/use-active-keys'
import { NoKeyNotice } from '@/components/generation/no-key-notice'
import { Notice } from '@/components/ui/notice'
import { Eyebrow } from '@/components/ui/eyebrow'
import { SegmentedControl } from '@/components/ui/segmented-control'

interface ProviderSelectorProps {
  value: Provider
  onChange: (value: Provider) => void
  activeKeys: ActiveKeys
  testMode: boolean
  cloudflareEnabled: boolean
  brandId: string
  disabled?: boolean
}

export function ProviderSelector({
  value, onChange, activeKeys, testMode, cloudflareEnabled, brandId, disabled,
}: ProviderSelectorProps) {
  const currentHasKey =
    (value === 'cloudflare' && cloudflareEnabled) ||
    (value === 'openai' && activeKeys.openaiActive) ||
    (value === 'gemini' && activeKeys.geminiActive)

  return (
    <div className="flex flex-col gap-2">
      <Eyebrow>Provider</Eyebrow>
      <SegmentedControl
        aria-label="Provider"
        value={value}
        onChange={onChange}
        disabled={disabled}
        options={[
          ...(cloudflareEnabled
            ? [{ value: 'cloudflare' as const, label: 'Cloudflare (free)' }]
            : []),
          { value: 'openai', label: 'OpenAI' },
          { value: 'gemini', label: 'Gemini' },
        ]}
      />
      {testMode ? (
        <Notice>Test mode: free placeholder images, no AI.</Notice>
      ) : (
        !currentHasKey && <NoKeyNotice provider={value} brandId={brandId} />
      )}
    </div>
  )
}
