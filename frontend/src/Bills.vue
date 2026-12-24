<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { ArrowDownLeft, ArrowUpRight, ChevronLeft, ChevronRight, RotateCcw, Inbox } from '@lucide/vue'
import { request, send, type Bill, type Page } from './api'
import { money, query, platforms } from './format'
import BillDetail from './BillDetail.vue'
const props = defineProps<{ trash: boolean }>()
const params = new URLSearchParams(location.hash.split('?')[1])
const empty = { start_date: '', end_date: '', payment_platform: '', category: '', direction: '' }
const filters = reactive({ ...empty })
for (const k of Object.keys(empty) as (keyof typeof empty)[]) filters[k] = params.get(k) || ''
const page = ref(1),
  size = ref(20)
const bills = ref<Bill[]>([]),
  total = ref(0),
  error = ref(''),
  loading = ref(false),
  pending = ref(false)
const selected = ref<Bill>()
const pages = computed(() => Math.max(1, Math.ceil(total.value / size.value)))
let version = 0
async function load() {
  const id = ++version
  error.value = ''
  loading.value = false
  if (filters.start_date && filters.end_date && filters.start_date > filters.end_date) {
    error.value = '开始日期不能晚于结束日期'
    return
  }
  loading.value = true
  try {
    const result = await request<Page>(
      props.trash
        ? 'bills/trash'
        : 'bills?' + query({ ...filters, page: page.value, page_size: size.value }),
    )
    if (id !== version) return
    total.value = result.total
    if (page.value > pages.value) {
      page.value = pages.value
      return
    }
    bills.value = props.trash
      ? result.items.slice((page.value - 1) * size.value, page.value * size.value)
      : result.items
  } catch (e) {
    if (id === version) error.value = (e as Error).message
  } finally {
    if (id === version) loading.value = false
  }
}
watch([filters, size], () => {
  page.value = 1
})
watch([filters, page, size], load, { immediate: true })
async function restore(row: Bill) {
  if (pending.value) return
  pending.value = true
  try {
    await send('bills/' + row.id + '/restore', 'POST')
    selected.value = undefined
    await load()
  } catch (e) {
    selected.value = undefined
    error.value = (e as Error).message
  } finally {
    pending.value = false
  }
}
function updated(b?: Bill) {
  selected.value = b
  load()
}

function resetFilters() {
  Object.assign(filters, empty)
  page.value = 1
}
</script>
<template>
  <section class="panel">
    <div v-if="!trash" class="filters wrap">
      <input type="date" aria-label="开始日期" v-model="filters.start_date" /><span>至</span>
      <input type="date" aria-label="结束日期" v-model="filters.end_date" />
      <select v-model="filters.payment_platform" aria-label="支付平台">
        <option value="">全部平台</option>
        <option v-for="p in platforms" :key="p">{{ p }}</option>
      </select>
      <select aria-label="收支方向" v-model="filters.direction">
        <option value="">全部收支</option>
        <option>收入</option>
        <option>支出</option>
      </select>
      <input
        class="filter-category"
        aria-label="分类筛选"
        placeholder="输入完整分类"
        v-model.trim="filters.category"
      />
      <button class="plain" @click="resetFilters"><RotateCcw :size="15" />重置</button>
    </div>
    <div v-if="error" role="alert">{{ error }} <button @click="load">重试</button></div>
    <div v-else-if="loading" class="empty">正在读取账单…</div>
    <div v-else-if="!bills.length" class="empty">
      <Inbox />
      <h2>{{ trash ? '回收站为空' : '没有符合条件的账单' }}</h2>
    </div>
    <template v-else>
      <div class="bill-row captions">
        <span>交易对方</span><span>交易分类</span><span>支付平台</span><span>交易时间</span
        ><span class="right">金额</span><span />
      </div>
      <div
        v-for="b in bills"
        :key="b.id"
        class="bill-row record"
        :class="{ trashed: trash }"
        data-testid="bill"
        @click="selected = b"
      >
        <button class="payee" @click.stop="selected = b">
          <span class="round" :class="{ credit: b.direction === '收入' }"
            ><ArrowDownLeft v-if="b.direction === '收入'" /><ArrowUpRight v-else
          /></span>
          <span
            ><b>{{ b.counterparty }}</b
            ><small>{{ b.description || b.merchant_name || b.account }}</small></span
          >
        </button>
        <span class="tag">{{ b.category }}</span><span class="plat">{{ b.payment_platform }}</span>
        <time>{{ b.transaction_time }}</time>
        <b class="right" :class="{ green: b.direction === '收入' }"
          >{{ b.direction === '收入' ? '+' : '−' }}¥{{ money(b.amount) }}</b
        >
        <button v-if="trash" @click.stop="restore(b)" :disabled="pending" class="link">恢复账单</button
        ><ChevronRight v-else :size="16" />
      </div>
    </template>
    <footer v-if="!error && total" class="row wrap">
      <small>共 {{ total }} 笔</small>
      <div class="actions">
        <select aria-label="每页条数" v-model.number="size">
          <option v-for="n in [10, 20, 50, 100]" :key="n" :value="n">{{ n }} 条 / 页</option>
        </select>
        <button aria-label="上一页" :disabled="page <= 1 || loading" @click="page--">
          <ChevronLeft :size="16" />
        </button>
        <span>{{ page }} / {{ pages }}</span>
        <button aria-label="下一页" :disabled="page >= pages || loading" @click="page++">
          <ChevronRight :size="16" />
        </button>
      </div>
    </footer>
  </section>
  <BillDetail
    v-if="selected"
    :bill="selected"
    :trash="trash"
    :pending="pending"
    @close="selected = undefined"
    @updated="updated"
    @recover="restore(selected!)"
  />
</template>
