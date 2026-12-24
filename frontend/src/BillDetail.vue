<script setup lang="ts">
import { onMounted, ref, reactive } from 'vue'
import { X, Trash2, Pencil, Undo2 } from '@lucide/vue'
import { send, type Bill } from './api'
import { money } from './format'
const props = defineProps<{ bill: Bill; trash: boolean; pending: boolean }>()
const emit = defineEmits<{ close: []; updated: [bill?: Bill]; recover: [] }>()
const dialog = ref<HTMLDialogElement>()
const mode = ref<'read' | 'edit' | 'restore' | 'delete'>('read')
const busy = ref(false),
  error = ref('')
const fields = { category: '交易分类', counterparty: '交易对方', description: '商品描述', note: '备注' }
const details = {
  transaction_time: '交易时间',
  payment_platform: '支付平台',
  account: '资金账户',
  transaction_type: '交易类型',
  merchant_name: '商户全称',
  transaction_no: '交易单号',
  summary: '交易摘要',
  memo: '交易附言',
}
const form = reactive({ category: '', counterparty: '', description: '', note: '' })
function edit() {
  for (const k of Object.keys(fields) as (keyof typeof fields)[]) form[k] = props.bill[k] || ''
  mode.value = 'edit'
}
onMounted(() => dialog.value?.showModal())
async function save() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  const path = 'bills/' + props.bill.id
  try {
    if (mode.value === 'delete') {
      await send(path, 'DELETE')
      emit('updated')
    } else {
      const changes: Record<string, string | null> = {}
      for (const k of Object.keys(fields) as (keyof typeof fields)[]) {
        if (form[k] !== (props.bill[k] || '')) changes[k] = form[k].trim() || null
      }
      const restore = mode.value === 'restore'
      if (!restore && !Object.keys(changes).length) {
        mode.value = 'read'
        return
      }
      if (!restore && (changes.category === null || changes.counterparty === null)) {
        error.value = '分类和交易对方不能为空'
        return
      }
      const result = await send<Bill>(
        path + (restore ? '?restore=true' : ''),
        'PATCH',
        restore ? undefined : changes,
      )
      mode.value = 'read'
      emit('updated', result)
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

function cancel() {
  mode.value = 'read'
  error.value = ''
}
</script>
<template>
  <dialog
    ref="dialog"
    aria-label="账单详情"
    @cancel.prevent="!busy && emit('close')"
    @click.self="!busy && emit('close')"
  >
    <div class="detail">
      <div class="row">
        <h2>账单详情</h2>
        <button class="icon" :disabled="busy" aria-label="关闭" @click="emit('close')">
          <X :size="20" />
        </button>
      </div>
      <div class="sum" :class="{ green: bill.direction === '收入' }">
        {{ bill.direction === '支出' ? '−' : '+' }}¥{{ money(bill.amount) }}
      </div>
      <div v-if="error" role="alert">{{ error }}</div>
      <form v-if="mode === 'edit'" @submit.prevent="save">
        <p>修改仅影响去重账单和统计。再次导入会保留你的修改。</p>
        <label v-for="(label, k) in fields" :key="k"
          >{{ label }}<input v-model="form[k]" :required="k === 'category' || k === 'counterparty'"
        /></label>
        <div class="actions">
          <button type="button" :disabled="busy" @click="cancel">取消</button
          ><button class="primary" :disabled="busy">保存修改</button>
        </div>
      </form>
      <template v-else-if="mode === 'read'">
        <dl>
          <div v-for="(label, k) in fields" :key="k">
            <dt>{{ label }}<em v-if="bill.edited_fields.includes(k)">已修改</em></dt>
            <dd>{{ bill[k] || '—' }}</dd>
          </div>
          <div v-for="(label, k) in details" :key="k">
            <dt>{{ label }}</dt>
            <dd>{{ bill[k] || '—' }}</dd>
          </div>
        </dl>
        <div v-if="trash" class="actions">
          <button class="primary" :disabled="pending" @click="emit('recover')">恢复账单</button>
        </div>
        <div v-else class="actions wrap">
          <button class="red" @click="mode = 'delete'"><Trash2 :size="15" />删除账单</button>
          <button v-if="bill.edited_fields.length" @click="mode = 'restore'">
            <Undo2 :size="15" />恢复原值
          </button>
          <button class="primary" @click="edit"><Pencil :size="15" />编辑账单</button>
        </div>
      </template>
      <template v-else>
        <p>
          {{
            mode === 'delete'
              ? '确定将这笔账单移入回收站？它将不再计入看板，可随时恢复。'
              : '确定撤销这笔账单的全部手动修改？'
          }}
        </p>
        <div class="actions">
          <button :disabled="busy" @click="cancel">取消</button
          ><button :class="mode === 'delete' ? 'danger' : 'primary'" :disabled="busy" @click="save">
            {{ mode === 'delete' ? '确认删除' : '确认恢复' }}
          </button>
        </div>
      </template>
    </div>
  </dialog>
</template>
