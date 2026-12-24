<script setup lang="ts">
import { computed, ref } from 'vue'
import { money } from './format'
import type { Point } from './api'
const props = defineProps<{ points: Point[] }>()
const focus = ref<number>()
const series = ['income', 'expense'] as const
const max = computed(() => {
  const highest = props.points.reduce((m, p) => Math.max(m, Number(p.income), Number(p.expense)), 1)
  const step = 10 ** Math.floor(Math.log10(highest))
  return (Math.ceil((highest / step) * 2) * step) / 2
})
const x = (i: number) => (props.points.length === 1 ? 50 : (100 * i) / (props.points.length - 1))
const lines = computed(() =>
  series.map((key) => props.points.map((p, i) => [x(i) * 6, 198 - 188 * (Number(p[key]) / max.value)])),
)
const ticks = computed(() =>
  props.points
    .map((p, i) => ({ left: x(i), label: p.period.slice(5).replace('-', '/') }))
    .filter((_, i) => i % Math.ceil(props.points.length / 6) === 0),
)
function hover(e: PointerEvent) {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  focus.value = Math.round(((e.clientX - rect.left) / rect.width) * (props.points.length - 1))
}
</script>
<template>
  <div class="chart">
    <div class="yaxis">
      <span v-for="i in 5" :key="i">{{
        ((max * (5 - i)) / 4).toLocaleString('en-US', { maximumFractionDigits: 2 })
      }}</span>
    </div>
    <div class="plot" @pointermove="hover" @pointerdown="hover" @pointerleave="focus = undefined">
      <svg
        viewBox="0 0 600 200"
        class="trend"
        preserveAspectRatio="none"
        role="img"
        aria-label="收入和支出趋势图"
      >
        <defs>
          <linearGradient
            v-for="(tone, i) in ['#189972', '#748de8']"
            :key="i"
            :id="'fill' + i"
            x1="0"
            y1="0"
            x2="0"
            y2="1"
          >
            <stop :stop-color="tone" stop-opacity=".18" />
            <stop offset="1" :stop-color="tone" stop-opacity=".01" />
          </linearGradient>
        </defs>
        <path
          v-for="i in 5"
          :key="i"
          :d="'M0 ' + (10 + (i - 1) * 47) + 'h600'"
          stroke="#e3e7e5"
          stroke-dasharray="4 4"
        />
        <g v-for="(coords, i) in lines" :key="i">
          <polygon :points="'0,198 ' + coords.join(' ') + ' 600,198'" :fill="'url(#fill' + i + ')'" />
          <polyline
            :points="coords.join(' ')"
            fill="none"
            :stroke="i ? '#748de8' : '#15986f'"
            vector-effect="non-scaling-stroke"
            stroke-width="2.2"
            stroke-linejoin="round"
          />
          <circle
            v-if="points.length === 1"
            cx="300"
            :cy="coords[0][1]"
            r="4"
            :fill="i ? '#748de8' : '#15986f'"
          />
        </g>
      </svg>
      <small v-for="tick in ticks" :key="tick.left" :style="{ left: tick.left + '%' }">{{
        tick.label
      }}</small>
      <div class="guide" v-if="focus != null && points[focus]" :style="{ left: x(focus) + '%' }">
        <div :style="x(focus) > 50 ? { right: '5px' } : { left: '5px' }">
          {{ points[focus].period }}<br />收入 ¥{{ money(points[focus].income) }}<br />支出 ¥{{
            money(points[focus].expense)
          }}
        </div>
      </div>
    </div>
  </div>
</template>
