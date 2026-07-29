<template>
  <section v-if="settings.length" class="ai-provider-feature-settings">
    <div class="ai-provider-feature-settings__heading">
      <div>
        <h2 class="ai-provider-feature-settings__title">
          {{ $t('aiProviderAdmin.featureSettingsTitle') }}
        </h2>
        <p class="ai-provider-feature-settings__description">
          {{ $t('aiProviderAdmin.featureSettingsDescription') }}
        </p>
      </div>
    </div>
    <div
      v-for="setting in settings"
      :key="setting.feature_type"
      class="ai-provider-feature-settings__row"
    >
      <div class="ai-provider-feature-settings__feature">
        <strong>{{ featureName(setting.feature_type) }}</strong>
        <span>{{ featureDescription(setting.feature_type) }}</span>
      </div>
      <Dropdown
        :value="selection(setting)"
        :disabled="savingFeature === setting.feature_type"
        :show-search="true"
        @input="updateSelection(setting, $event)"
      >
        <DropdownItem
          v-if="
            (workspaceId === null &&
              ['unconfigured', 'invalid'].includes(setting.state)) ||
            (workspaceId !== null &&
              setting.mode === 'model' &&
              setting.state === 'invalid')
          "
          :name="
            setting.state === 'invalid'
              ? $t('aiProviderAdmin.kumaInvalidFallback')
              : $t('aiProviderAdmin.kumaLegacyFallback')
          "
          :value="setting.state"
          disabled
        />
        <DropdownItem
          v-if="workspaceId !== null"
          :name="inheritLabel(setting)"
          value="inherit"
        />
        <DropdownItem
          :name="
            workspaceId === null
              ? $t('aiProviderAdmin.kumaDisabled')
              : $t('aiProviderAdmin.kumaDisabledInWorkspace')
          "
          value="disabled"
        />
        <DropdownItem
          v-for="option in modelOptions(setting.feature_type)"
          :key="option.id"
          :name="option.name"
          :value="`model:${option.id}`"
        />
      </Dropdown>
    </div>
    <p v-if="!hasEligibleModels" class="ai-provider-feature-settings__hint">
      {{ $t('aiProviderAdmin.noFeatureModels') }}
    </p>
  </section>
</template>

<script>
export default {
  name: 'AIProviderFeatureSettings',
  props: {
    workspaceId: { type: Number, default: null },
  },
  emits: ['updated'],
  data() {
    return { savingFeature: null }
  },
  computed: {
    settings() {
      return this.$store.getters['aiProvider/getFeatureSettings'](
        this.workspaceId
      )
    },
    providers() {
      return this.$store.getters['aiProvider/getAll'](this.workspaceId)
    },
    hasEligibleModels() {
      return this.settings.some(
        (setting) => this.modelOptions(setting.feature_type).length > 0
      )
    },
  },
  methods: {
    feature(type) {
      return this.$registry.exists('aiProviderModelFeature', type)
        ? this.$registry.get('aiProviderModelFeature', type)
        : null
    },
    featureName(type) {
      return this.feature(type)?.getName() || type
    },
    featureDescription(type) {
      return this.feature(type)?.getDescription() || ''
    },
    providerName(provider) {
      const providerTypes = this.$store.getters['aiProvider/getTypes'](
        this.workspaceId
      )
      return (
        providerTypes.find((type) => type.type === provider.provider_type)
          ?.name || provider.provider_type
      )
    },
    modelOptions(featureType) {
      return this.providers.flatMap((provider) => {
        if (!provider.is_active) return []
        return provider.models
          .filter(
            (model) =>
              model.is_enabled &&
              (model.feature_types || []).includes(featureType)
          )
          .map((model) => ({
            id: model.id,
            name: `${this.providerName(provider)} · ${model.model_identifier}`,
          }))
      })
    },
    selection(setting) {
      if (setting.mode === 'model' && setting.model) {
        return `model:${setting.model.id}`
      }
      if (
        ['unconfigured', 'invalid'].includes(setting.state) &&
        (this.workspaceId === null || setting.mode === 'model')
      ) {
        return setting.state
      }
      return setting.mode
    },
    inheritedModelLabel(setting) {
      if (!setting.inherited_model) {
        return this.$t('aiProviderAdmin.kumaNotConfigured')
      }
      const provider = this.providers.find(
        (candidate) =>
          candidate.provider_type === setting.inherited_model.provider_type
      )
      const providerName = provider
        ? this.providerName(provider)
        : setting.inherited_model.provider_type
      return `${providerName} · ${setting.inherited_model.model_identifier}`
    },
    inheritLabel(setting) {
      return this.$t('aiProviderAdmin.kumaUseInstance', {
        model: this.inheritedModelLabel(setting),
      })
    },
    async updateSelection(setting, selection) {
      if (!selection || selection === this.selection(setting)) return
      const values = selection.startsWith('model:')
        ? { mode: 'model', model_id: Number(selection.slice(6)) }
        : { mode: selection }
      this.savingFeature = setting.feature_type
      try {
        await this.$store.dispatch('aiProvider/updateFeatureSetting', {
          featureType: setting.feature_type,
          values,
          workspaceId: this.workspaceId,
        })
        this.$emit('updated')
      } catch (error) {
        this.$store.dispatch('toast/error', {
          title: this.$t('aiProviderAdmin.featureSettingError'),
          message:
            error.response?.data?.detail?.message ||
            error.response?.data?.detail,
        })
      } finally {
        this.savingFeature = null
      }
    },
  },
}
</script>
