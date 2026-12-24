<script setup lang="ts">
import { ref } from 'vue'
import {
  UserRound,
  LockKeyhole,
  Eye,
  EyeOff,
  ArrowRight,
  ArrowUpRight,
  ChartPie,
  ChartNoAxesCombined,
  CalendarDays,
} from '@lucide/vue'
import { login, send, notice } from './api'
const registering = ref(false),
  busy = ref(false),
  reveal = ref(false)
const name = ref(''),
  password = ref(''),
  repeat = ref('')
function toggle() {
  registering.value = !registering.value
  password.value = repeat.value = notice.value = ''
  reveal.value = false
}
async function submit() {
  if (busy.value) return
  if (!name.value.trim()) {
    notice.value = '请填写用户名'
    return
  }
  if (registering.value && repeat.value !== password.value) {
    notice.value = '两次输入的密码不一致'
    return
  }
  busy.value = true
  notice.value = ''
  let created = false
  try {
    if (registering.value) {
      await send('auth/register', 'POST', { username: name.value.trim(), password: password.value })
      created = true
    }
    await login(name.value.trim(), password.value)
  } catch (e) {
    if (created) toggle()
    notice.value = created ? '账号已创建，请登录' : (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="auth">
    <section class="auth-form">
      <div class="brand"><img src="/mark.svg" alt="" />LedgerFlow</div>
      <form @submit.prevent="submit">
        <h1>{{ registering ? '创建账号' : '欢迎回来' }}</h1>
        <p>
          {{ registering ? '注册后即可导入你的第一份账单。' : '登录 LedgerFlow，查看你的个人账本。' }}
        </p>
        <label
          >用户名
          <span class="field"
            ><UserRound /><input
              aria-label="用户名"
              v-model="name"
              placeholder="请输入用户名"
              autocomplete="username"
              maxlength="64"
              required
          /></span>
        </label>
        <label>密码</label>
        <div class="field">
          <LockKeyhole />
          <input
            aria-label="密码"
            v-model="password"
            :type="reveal ? 'text' : 'password'"
            :autocomplete="registering ? 'new-password' : 'current-password'"
            :placeholder="registering ? '8 至 128 个字符' : '请输入密码'"
            :minlength="registering ? 8 : 1"
            maxlength="128"
            required
          />
          <button
            class="icon"
            type="button"
            :aria-label="reveal ? '隐藏密码' : '显示密码'"
            @click="reveal = !reveal"
          >
            <EyeOff v-if="reveal" /><Eye v-else />
          </button>
        </div>
        <label v-if="registering"
          >确认密码<span class="field"
            ><LockKeyhole /><input
              aria-label="确认密码"
              v-model="repeat"
              type="password"
              autocomplete="new-password"
              placeholder="请再次输入密码"
              required /></span
        ></label>
        <div v-if="notice" role="alert">{{ notice }}</div>
        <button class="primary" :disabled="busy">
          {{ busy ? '请稍候…' : registering ? '创建账号' : '登录' }}<ArrowRight :size="17" />
        </button>
        <div class="switch">
          {{ registering ? '已有账号？' : '还没有账号？'
          }}<button type="button" class="link" :disabled="busy" @click="toggle">
            {{ registering ? '返回登录' : '立即注册' }}
          </button>
        </div>
      </form>
    </section>
    <div class="preview">
      <div class="scene">
        <div class="mock panel">
          <div class="row">
            <strong><ChartNoAxesCombined />收支趋势</strong><small><CalendarDays /> 5 月</small>
          </div>
          <div class="mock-amount">¥ 6,328.00</div>
          <div class="mock-meta">
            本月结余 <span><ArrowUpRight /> 12.8%</span>
          </div>
          <svg viewBox="0 0 500 178" class="preview-line" aria-hidden="true">
            <defs>
              <linearGradient id="wash" x1="0" y1="0" x2="0" y2="1">
                <stop stop-color="#36b990" stop-opacity=".24" />
                <stop offset="1" stop-color="#36b990" stop-opacity="0" />
              </linearGradient>
            </defs>
            <path d="M0 32H500 M0 80H500 M0 128H500" stroke="#e2e9e6" stroke-dasharray="4 5" />
            <path
              d="M0 143L30 136 42 142 68 122 82 125 110 94 128 94 147 103 171 81 187 100 219 100 248 73 278 81 295 65 319 69 340 48 365 65 385 59 410 36 436 45 454 24 474 30 498 9V178H0Z"
              fill="url(#wash)"
            />
            <path
              d="M0 143L30 136 42 142 68 122 82 125 110 94 128 94 147 103 171 81 187 100 219 100 248 73 278 81 295 65 319 69 340 48 365 65 385 59 410 36 436 45 454 24 474 30 498 9"
              fill="none"
              stroke="#12966c"
              stroke-linejoin="round"
              stroke-width="3"
            />
            <circle cx="498" cy="9" r="6" stroke="white" stroke-width="3" fill="#12966c" />
          </svg>
          <div class="row">
            <small v-for="n in [1, 8, 15, 22, 31]" :key="n">5 / {{ n }}</small>
          </div>
        </div>
        <div class="panel mock-mini">
          <strong><ChartPie />消费分类</strong>
          <div class="mini-content">
            <div class="ring"></div>
            <div>
              <span v-for="(label, i) in ['餐饮', '购物', '出行']" :key="label"
                ><i />{{ label }}<b>{{ [48, 32, 20][i] }}%</b></span
              >
            </div>
          </div>
        </div>
        <small class="sample">示例数据</small>
      </div>
    </div>
  </div>
</template>
