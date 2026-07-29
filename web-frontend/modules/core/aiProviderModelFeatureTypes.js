import { Registerable } from '@baserow/modules/core/registry'

export class AIProviderModelFeatureType extends Registerable {
  getName() {
    throw new Error(
      'Must be implemented by the AI provider model feature type.'
    )
  }

  getDescription() {
    return ''
  }

  supportsDefaultModel() {
    return false
  }
}
