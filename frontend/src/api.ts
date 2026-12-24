import { ref } from 'vue'

export type Bill = {
  id: number
  transaction_time: string
  amount: string
  direction: '收入' | '支出'
  category: string
  counterparty: string
  merchant_name: string | null
  payment_platform: string
  account: string
  transaction_no: string | null
  transaction_type: string | null
  description: string | null
  note: string | null
  memo: string | null
  summary: string | null
  edited_fields: string[]
}
export type Page = { items: Bill[]; total: number }
export type Report = {
  success: number
  duplicate: number
  updated: number
  failed: number
  errors: string[]
}
export type Point = { period: string; income: string; expense: string }
type Comparison = { previous_expense: string; change: string; change_percent: string | null }
export type DashboardData = {
  start_date: string
  end_date: string
  previous_start_date: string
  previous_end_date: string
  overview: { income: string; expense: string; balance: string; daily_average_expense: string }
  comparison: Comparison
  daily: Point[]
  monthly: Point[]
  categories: {
    category: string
    amount: string
    count: number
    average: string | null
    share_percent: string
    comparison: Comparison
  }[]
  merchants: { name: string; amount: string }[]
  largest_expenses: {
    id: number
    merchant: string
    amount: string
    category: string
    transaction_time: string
  }[]
}

const token = ref(sessionStorage.getItem('lf-token') || '')
export const user = ref(token.value ? sessionStorage.getItem('lf-user') || '' : '')
export const notice = ref('')
export function logout(message = '') {
  sessionStorage.removeItem('lf-token')
  sessionStorage.removeItem('lf-user')
  user.value = token.value = ''
  notice.value = message
  history.replaceState(null, '', location.pathname)
}
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const key = token.value
  const headers = new Headers(options.headers)
  if (key) headers.set('Authorization', 'Bearer ' + key)
  let res: Response
  try {
    res = await fetch('/api/' + path, { ...options, headers })
  } catch {
    throw new Error('连接失败，请检查后端服务。')
  }
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok || !body) {
    if (res.status === 401 && key && token.value === key) logout('登录已过期，请重新登录')
    const detail = body?.detail
    throw new Error(
      typeof detail === 'string'
        ? detail
        : res.status === 422
          ? '输入格式有误，请检查后再试。'
          : '请求失败，请检查后端服务。',
    )
  }
  return body
}

export function send<T>(path: string, method: string, body?: unknown) {
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export async function login(username: string, password: string) {
  const result = await request<{ access_token: string }>('auth/login', {
    method: 'POST',
    body: new URLSearchParams({ username, password }),
  })
  sessionStorage.setItem('lf-token', result.access_token)
  sessionStorage.setItem('lf-user', username)
  token.value = result.access_token
  user.value = username
  notice.value = ''
}
