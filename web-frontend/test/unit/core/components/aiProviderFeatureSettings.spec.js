import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'

import AIProviderFeatureSettings from '@baserow/modules/core/components/ai/AIProviderFeatureSettings'
import { TestApp } from '@baserow/test/helpers/testApp'

describe('AIProviderFeatureSettings', () => {
  let testApp = null

  beforeEach(() => {
    testApp = new TestApp()
  })

  afterEach(async () => {
    await testApp.afterEach()
    vi.restoreAllMocks()
  })

  test('only offers models made available to Kuma and saves one selection', async () => {
    testApp.store.commit('aiProvider/SET_WORKSPACE_ID', null)
    testApp.store.commit('aiProvider/SET_PROVIDER_TYPES', [
      { type: 'openai', name: 'OpenAI' },
    ])
    testApp.store.commit('aiProvider/SET_PROVIDERS', [
      {
        id: 1,
        provider_type: 'openai',
        is_active: true,
        models: [
          {
            id: 2,
            model_identifier: 'shared-model',
            is_enabled: true,
            feature_types: ['ai_fields', 'kuma'],
          },
          {
            id: 3,
            model_identifier: 'kuma-only-model',
            is_enabled: true,
            feature_types: ['kuma'],
          },
          {
            id: 4,
            model_identifier: 'ai-field-only-model',
            is_enabled: true,
            feature_types: ['ai_fields'],
          },
        ],
      },
    ])
    const setting = {
      feature_type: 'kuma',
      mode: 'disabled',
      state: 'disabled',
      model: null,
      inherited_model: null,
    }
    testApp.store.commit('aiProvider/SET_FEATURE_SETTINGS', [setting])
    const dispatch = vi
      .spyOn(testApp.store, 'dispatch')
      .mockResolvedValue({ ...setting, mode: 'model' })

    const wrapper = await testApp.mount(AIProviderFeatureSettings)

    expect(wrapper.vm.modelOptions('kuma')).toEqual([
      { id: 2, name: 'OpenAI · shared-model' },
      { id: 3, name: 'OpenAI · kuma-only-model' },
    ])

    await wrapper.vm.updateSelection(setting, 'model:3')

    expect(dispatch).toHaveBeenCalledWith('aiProvider/updateFeatureSetting', {
      featureType: 'kuma',
      values: { mode: 'model', model_id: 3 },
      workspaceId: null,
    })
    expect(wrapper.emitted('updated')).toBeUndefined()
  })
})
