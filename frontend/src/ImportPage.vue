<script setup lang="ts">
import { ref } from 'vue'
import { FileSpreadsheet, UploadCloud, ArrowRight, Download, RefreshCw, CheckCircle2 } from '@lucide/vue'
import { request, type Report } from './api'
const file = ref<File>(),
  report = ref<Report>(),
  error = ref(''),
  busy = ref(false),
  dragging = ref(false)
const fields =
  '交易时间,实际交易金额,收支方向,交易类型,交易分类,交易对方,商品描述,商户全称,支付平台,资金账户,交易单号,备注,交易摘要,交易附言'
const template = 'data:text/csv;charset=utf-8,' + encodeURIComponent('\ufeff' + fields + '\r\n')
const stats = { success: '新增', duplicate: '重复', updated: '更新', failed: '失败' }
function choose(f?: File) {
  dragging.value = false
  if (busy.value || !f) return
  report.value = undefined
  error.value = f.name.toLowerCase().endsWith('.csv') ? '' : '请选择 CSV 文件'
  file.value = error.value ? undefined : f
}
function openBills() {
  location.hash = 'bills'
}
function pick(e: Event) {
  const input = e.target as HTMLInputElement
  choose(input.files?.[0])
  input.value = ''
}
async function upload() {
  if (!file.value || busy.value || report.value) return
  error.value = ''
  busy.value = true
  report.value = undefined
  const body = new FormData()
  body.append('file', file.value)
  try {
    report.value = await request<Report>('bills/import', { method: 'POST', body })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

function resetImport() {
  report.value = undefined
  file.value = undefined
}
</script>
<template>
  <section class="panel pad import-panel">
    <div class="row">
      <h2>上传 CSV 文件</h2>
      <a class="link" :href="template" download="LedgerFlow-template.csv"
        ><Download :size="16" />下载模板</a
      >
    </div>
    <p>使用统一的 14 列表头，支持微信支付、支付宝和银行卡账单。</p>
    <label
      class="drop"
      :class="{ dragging }"
      @dragover.prevent="dragging = true"
      @dragleave="dragging = false"
      @drop.prevent="choose($event.dataTransfer?.files[0])"
    >
      <input type="file" accept=".csv,text/csv" :disabled="busy" @change="pick" />
      <FileSpreadsheet v-if="file" :size="32" /><UploadCloud v-else :size="34" />
      <strong>{{ file?.name || '选择文件或拖放至此' }}</strong>
      <small>{{
        file ? (file.size / 1024).toFixed(1) + ' KB · 点击重新选择' : 'CSV · UTF-8 编码'
      }}</small>
    </label>
    <div v-if="error" role="alert">{{ error }}</div>
    <div class="row wrap">
      <small>导入后自动去重，校验失败的行将跳过。</small>
      <button class="primary" @click="upload" :disabled="!file || busy || !!report">
        {{ busy ? '正在导入…' : '开始导入' }}<ArrowRight :size="16" />
      </button>
    </div>
  </section>
  <section v-if="report" class="panel pad result" aria-live="polite">
    <h2><CheckCircle2 v-if="!report.failed" color="var(--green)" />导入结果</h2>
    <div class="numbers">
      <div v-for="(label, key) in stats" :key="key">
        <small>{{ label }}</small><b
          :data-testid="key"
          :class="{ red: key === 'failed' && report.failed }"
          >{{ report[key] }}</b
        >
      </div>
    </div>
    <div v-if="report.errors.length" class="errors">
      <div v-for="(line, i) in report.errors" :key="i">{{ line }}</div>
    </div>
    <div class="actions">
      <button @click="resetImport"><RefreshCw :size="15" />继续导入</button>
      <button class="primary" @click="openBills">查看账单</button>
    </div>
  </section>
</template>
