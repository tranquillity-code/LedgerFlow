<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import {
  ArrowUpRight,
  ArrowDownLeft,
  Wallet,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ChartNoAxesCombined,
  ChartPie,
  ArrowRight,
  Inbox,
} from '@lucide/vue'
import { request, type DashboardData, type Page } from './api'
import { today, platforms, calendarDays, money, palette, query } from './format'
import Trend from './Trend.vue'
const params = new URLSearchParams(location.hash.split('?')[1])
const modes = { month: '按月', year: '按年', range: '自定义' }
const mode = ref<keyof typeof modes>(
  params.has('year') ? 'year' : params.has('start_date') ? 'range' : 'month',
)
const month = ref(params.get('month') || today.slice(0, 7))
const year = ref(params.get('year') || month.value.slice(0, 4))
const start = ref(params.get('start_date') || today.slice(0, 7) + '-01')
const end = ref(params.get('end_date') || today)
const platform = ref(params.get('payment_platform') || '')
const loading = ref(true),
  error = ref(''),
  latest = ref('')
const data = ref<DashboardData>()
const monthly = ref(false)
const calendar = ref('')
const days = computed(() => new Map(data.value?.daily.map((day) => [day.period, day])))
const months = computed(() => data.value?.monthly.map((m) => m.period) || [])
const cells = computed(() => (calendar.value ? calendarDays(calendar.value) : []))
const categories = computed(() => data.value?.categories.filter((c) => c.count) || [])
const highlighted = ref('')
const category = computed(() => categories.value.find((c) => c.category === highlighted.value))
const donut = computed(() => {
  let sum = 0
  const parts = categories.value.map((c, i) => {
    const from = sum
    sum += Number(c.share_percent)
    return palette[i % palette.length] + ' ' + from + '% ' + sum + '%'
  })
  return parts.length ? 'conic-gradient(' + parts.join(',') + ')' : '#eaecea'
})
const metrics = [
  { key: 'income', label: '总收入', icon: ArrowDownLeft },
  { key: 'expense', label: '总支出', icon: ArrowUpRight },
  { key: 'balance', label: '收支结余', icon: Wallet },
  { key: 'daily_average_expense', label: '日均支出', icon: CalendarDays },
] as const
const filters = computed(() =>
  query({
    payment_platform: platform.value,
    month: mode.value === 'month' ? month.value : '',
    year: mode.value === 'year' ? year.value : '',
    start_date: mode.value === 'range' ? start.value : '',
    end_date: mode.value === 'range' ? end.value : '',
  }),
)
function switchMode(next: keyof typeof modes) {
  if (next === mode.value) return
  if (next === 'range' && data.value) {
    start.value = data.value.start_date
    end.value = data.value.end_date
  }
  if (next === 'year') year.value = (data.value?.start_date || month.value).slice(0, 4)
  if (next === 'month' && data.value) month.value = data.value.end_date.slice(0, 7)
  mode.value = next
}
function recent() {
  month.value = latest.value
  mode.value = 'month'
}
let seq = 0
async function load() {
  const current = ++seq
  error.value = ''
  loading.value = true
  latest.value = ''
  try {
    if (mode.value === 'month' && !month.value) throw new Error('请选择月份')
    if (mode.value === 'year' && !/^[0-9]{4}$/.test(year.value)) throw new Error('请输入四位年份')
    if (mode.value === 'range' && (!start.value || !end.value || start.value > end.value))
      throw new Error('请选择完整的起止日期，开始日期不能晚于结束日期')
    const result = await request<DashboardData>('dashboard?' + filters.value)
    if (current !== seq) return
    highlighted.value = ''
    data.value = result
    calendar.value = result.monthly.at(-1)!.period
    monthly.value = mode.value === 'year' || result.daily.length > 62
    if (!Number(result.overview.income) && !Number(result.overview.expense)) {
      const last = await request<Page>(
        'bills?' + query({ page_size: 1, payment_platform: platform.value }),
      )
      if (current === seq) latest.value = last.items[0]?.transaction_time.slice(0, 7) || ''
    }
  } catch (e) {
    if (current === seq) error.value = (e as Error).message
  } finally {
    if (current === seq) loading.value = false
  }
}
watch(filters, load, { immediate: true })
function detail(category = '', day = '', direction = '支出') {
  const d = data.value!
  history.replaceState(null, '', '#dashboard?' + filters.value)
  location.hash =
    'bills?' +
    query({
      payment_platform: platform.value,
      start_date: day || d.start_date,
      end_date: day || d.end_date,
      category,
      direction,
    })
}
const fmt = (pct: string | null) =>
  pct == null ? '上期无支出' : (Number(pct) > 0 ? '+' : '') + pct + '%'
function moveCalendar(delta: number) {
  calendar.value = months.value[months.value.indexOf(calendar.value) + delta]
}
</script>
<template>
  <div class="row filters period wrap">
    <div class="segments">
      <button v-for="(label, k) in modes" :key="k" :aria-pressed="mode === k" @click="switchMode(k)">
        {{ label }}
      </button>
    </div>
    <input v-if="mode === 'month'" type="month" v-model="month" aria-label="选择月份" />
    <input
      v-else-if="mode === 'year'"
      class="year"
      v-model="year"
      type="text"
      inputmode="numeric"
      maxlength="4"
      aria-label="选择年份"
    />
    <template v-else
      ><input v-model="start" type="date" aria-label="开始日期" /><span>至</span
      ><input type="date" v-model="end" aria-label="结束日期"
    /></template>
    <select aria-label="支付平台" v-model="platform">
      <option value="">全部平台</option>
      <option v-for="p in platforms" :key="p">{{ p }}</option>
    </select>
  </div>
  <div v-if="error" role="alert">{{ error }} <button @click="load">重试</button></div>
  <div v-else-if="loading" class="empty">正在读取看板…</div>
  <template v-else-if="data">
    <section class="panel numbers summary">
      <div v-for="m in metrics" :key="m.key">
        <small><component :is="m.icon" :size="17" />{{ m.label }}</small>
        <b :data-testid="m.key">¥{{ money(data.overview[m.key]) }}</b>
      </div>
    </section>
    <section
      v-if="
        !Number(data.overview.income) &&
        !Number(data.overview.expense) &&
        !Number(data.comparison.previous_expense)
      "
      class="empty panel"
    >
      <Inbox />
      <h2>{{ latest || platform ? '所选范围内暂无账单' : '暂无账单' }}</h2>
      <button v-if="latest" class="link" @click="recent">
        查看最近有账单的月份<ArrowRight :size="16" />
      </button>
      <button v-else-if="platform" @click="platform = ''">查看全部平台</button>
      <a v-else class="link" href="#import">导入第一份 CSV 账单<ArrowRight :size="16" /></a>
    </section>
    <div v-else class="dash">
      <section class="panel pad">
        <div class="row">
          <h2><ChartNoAxesCombined />收支趋势</h2>
          <div class="segments">
            <button :aria-pressed="!monthly" @click="monthly = false">按日</button
            ><button :aria-pressed="monthly" @click="monthly = true">按月</button>
          </div>
        </div>
        <div class="legend">
          <span><i />收入</span><span><i />支出</span>
        </div>
        <Trend :points="monthly ? data.monthly : data.daily" />
      </section>
      <section class="panel pad">
        <div class="row">
          <h2><ChartPie />消费分类</h2>
          <button class="link" @click="detail()">查看支出<ArrowRight :size="14" /></button>
        </div>
        <div class="donut" :style="{ background: donut }">
          <div>
            <small>{{ category?.category || '支出合计' }}</small>
            <b>¥{{ money(category?.amount || data.overview.expense) }}</b>
            <small v-if="category"
              >{{ Number(category.share_percent) }}% · {{ category.count }} 笔</small
            >
          </div>
        </div>
        <div class="category-key">
          <button
            v-for="(c, i) in categories"
            :key="c.category"
            class="plain"
            @mouseenter="highlighted = c.category"
            @mouseleave="highlighted = ''"
            @focus="highlighted = c.category"
            @blur="highlighted = ''"
            @click="detail(c.category)"
          >
            <i :style="{ background: palette[i % palette.length] }" />{{ c.category }}
          </button>
        </div>
      </section>
      <section class="panel pad comparisons">
        <h2>消费对比</h2>
        <p>上期 {{ data.previous_start_date }} 至 {{ data.previous_end_date }}</p>
        <div class="row wrap compare-sum">
          <span
            >上期支出 <b>¥{{ money(data.comparison.previous_expense) }}</b></span
          >
          <span
            >变化
            <b
              >{{ Number(data.comparison.change) > 0 ? '+' : ''
              }}{{ money(data.comparison.change) }} 元</b
            >
            · {{ fmt(data.comparison.change_percent) }}</span
          >
        </div>
        <div class="compare">
          <span>分类</span><span>支出</span><span>占比</span><span>笔数</span><span>均价</span
          ><span>较上期</span>
        </div>
        <button
          class="compare"
          data-testid="category"
          v-for="(c, i) in data.categories"
          :key="c.category"
          @click="detail(c.category)"
          :disabled="!c.count"
        >
          <span
            ><i :style="{ background: c.count ? palette[i % palette.length] : '#bbb' }" />{{
              c.category
            }}</span
          >
          <b>{{ money(c.amount) }}</b><span>{{ Number(c.share_percent) }}%</span
          ><span>{{ c.count }}</span> <span>{{ c.average || '—' }}</span><span
            :class="{
              red: Number(c.comparison.change_percent) > 0,
              green: Number(c.comparison.change_percent) < 0,
            }"
            :title="'上期 ¥' + money(c.comparison.previous_expense)"
            >{{ c.comparison.change_percent === null ? '新增' : fmt(c.comparison.change_percent) }}</span
          >
        </button>
      </section>
      <section class="panel pad calendar-panel">
        <div class="row">
          <h2>消费日历</h2>
          <div class="actions">
            <button
              class="icon"
              aria-label="上月"
              @click="moveCalendar(-1)"
              :disabled="calendar === months[0]"
            >
              <ChevronLeft :size="16" /></button
            >{{ calendar
            }}<button
              class="icon"
              aria-label="下月"
              @click="moveCalendar(1)"
              :disabled="calendar === months.at(-1)"
            >
              <ChevronRight :size="16" />
            </button>
          </div>
        </div>
        <div class="calendar">
          <small v-for="day in '一二三四五六日'" :key="day">{{ day }}</small>
          <button
            v-for="(day, i) in cells"
            :key="i"
            :aria-label="day || undefined"
            :disabled="!days.has(day)"
            :class="{ spent: Number(days.get(day)?.expense) > 0 }"
            @click="detail('', day, '')"
          >
            {{ day ? Number(day.slice(-2)) : ''
            }}<small v-if="Number(days.get(day)?.expense) > 0">{{
              Number(days.get(day)?.expense).toLocaleString('en-US', { maximumFractionDigits: 4 })
            }}</small>
          </button>
        </div>
        <small>每日支出（元） · 选择日期查看当天收支</small>
      </section>
      <section class="panel pad">
        <h2>商户排行</h2>
        <p v-if="!data.merchants.length">本期暂无支出</p>
        <div class="ranking" v-for="(m, i) in data.merchants" :key="m.name">
          <small>{{ i + 1 }}</small>
          <div>
            {{ m.name }}
            <div
              class="bar"
              :style="{ width: (100 * Number(m.amount)) / Number(data.merchants[0].amount) + '%' }"
            />
          </div>
          <b>¥{{ money(m.amount) }}</b>
        </div>
      </section>
      <section class="panel pad">
        <h2>大额支出排行</h2>
        <p v-if="!data.largest_expenses.length">本期暂无支出</p>
        <button
          class="ranking plain"
          v-for="(m, i) in data.largest_expenses"
          :key="m.id"
          @click="detail(m.category, m.transaction_time.slice(0, 10))"
        >
          <small>{{ i + 1 }}</small><span
            >{{ m.merchant
            }}<small>{{ m.transaction_time.slice(0, 10) }} · {{ m.category }}</small></span
          ><b>¥{{ money(m.amount) }}</b>
        </button>
      </section>
    </div>
  </template>
</template>
