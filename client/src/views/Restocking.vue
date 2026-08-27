<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div v-if="placedOrder" class="success-banner">
        {{ t('restocking.successMessage', { orderNumber: placedOrder.order_number, leadTime: placedOrder.lead_time_days }) }}
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budgetLabel') }}</h3>
          <span class="budget-value">{{ formatCurrency(budget, currentCurrency) }}</span>
        </div>
        <input
          type="range"
          class="budget-slider"
          v-model.number="budget"
          :min="0"
          :max="recommendations.max_budget"
          step="10"
        >
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('demand.itemsCount', { count: recommendations.items.length }) }}</h3>
        </div>
        <p v-if="recommendations.items.length === 0" class="no-items">{{ t('restocking.noItems') }}</p>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.gap') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in recommendations.items" :key="item.item_sku">
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ item.item_name }}</td>
                <td>{{ item.gap }}</td>
                <td>{{ formatCurrency(item.unit_cost, currentCurrency) }}</td>
                <td>{{ item.quantity }}</td>
                <td><strong>{{ formatCurrency(item.line_total, currentCurrency) }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="totals-row">
          <div class="totals-item">
            <span class="totals-label">{{ t('restocking.totalAllocated') }}</span>
            <span class="totals-value">{{ formatCurrency(recommendations.total_allocated, currentCurrency) }}</span>
          </div>
          <div class="totals-item">
            <span class="totals-label">{{ t('restocking.remainingBudget') }}</span>
            <span class="totals-value">{{ formatCurrency(recommendations.remaining_budget, currentCurrency) }}</span>
          </div>
          <button
            class="btn-primary"
            :disabled="recommendations.total_allocated === 0 || placing"
            @click="placeOrder"
          >
            {{ placing ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const budget = ref(0)
    const recommendations = ref({ items: [], max_budget: 0, total_allocated: 0, remaining_budget: 0 })
    const placing = ref(false)
    const placedOrder = ref(null)

    let debounceTimer = null

    const loadRecommendations = async () => {
      try {
        loading.value = true
        recommendations.value = await api.getRestockingRecommendations(budget.value)
      } catch (err) {
        error.value = 'Failed to load restocking recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    }

    watch(budget, () => {
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(loadRecommendations, 300)
    })

    const placeOrder = async () => {
      if (recommendations.value.total_allocated === 0 || placing.value) return
      try {
        placing.value = true
        const payload = {
          budget: budget.value,
          items: recommendations.value.items.map(i => ({
            item_sku: i.item_sku,
            item_name: i.item_name,
            quantity: i.quantity,
            unit_cost: i.unit_cost
          }))
        }
        placedOrder.value = await api.placeRestockingOrder(payload)
        await loadRecommendations()
      } catch (err) {
        error.value = 'Failed to place restocking order: ' + err.message
      } finally {
        placing.value = false
      }
    }

    onMounted(async () => {
      try {
        loading.value = true
        const initial = await api.getRestockingRecommendations(0)
        recommendations.value = initial
        budget.value = initial.max_budget
        await loadRecommendations()
      } catch (err) {
        error.value = 'Failed to load restocking recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    })

    return {
      t,
      currentCurrency,
      formatCurrency,
      loading,
      error,
      budget,
      recommendations,
      placing,
      placedOrder,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-value {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  height: 6px;
  border-radius: 6px;
  background: #cbd5e1;
  appearance: none;
  -webkit-appearance: none;
  outline: none;
  cursor: pointer;
  transition: all 0.2s;
}

.budget-slider:focus {
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.budget-slider::-webkit-slider-runnable-track {
  height: 6px;
  border-radius: 6px;
  background: #cbd5e1;
}

.budget-slider::-webkit-slider-thumb {
  appearance: none;
  -webkit-appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #2563eb;
  border: 2px solid white;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
  cursor: pointer;
  margin-top: -6px;
}

.budget-slider::-moz-range-track {
  height: 6px;
  border-radius: 6px;
  background: #cbd5e1;
}

.budget-slider::-moz-range-thumb {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #2563eb;
  border: 2px solid white;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
  cursor: pointer;
}

.no-items {
  color: #64748b;
  font-size: 0.938rem;
  padding: 1rem 0;
}

.totals-row {
  display: flex;
  align-items: center;
  gap: 2rem;
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid #e2e8f0;
}

.totals-item {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.totals-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.totals-value {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
}

.totals-row .btn-primary {
  margin-left: auto;
}

.btn-primary {
  padding: 0.75rem 1.5rem;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.success-banner {
  background: #d1fae5;
  color: #065f46;
  padding: 1rem 1.25rem;
  border-radius: 8px;
  margin-bottom: 1.25rem;
  font-size: 0.938rem;
  font-weight: 500;
}
</style>
