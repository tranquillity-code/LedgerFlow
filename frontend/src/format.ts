export function money(value: string) {
  const [whole, decimals = ''] = value.split('.')
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '.' + decimals.padEnd(2, '0')
}

export function query(filters: Record<string, string | number>) {
  const params = new URLSearchParams()
  for (const [k, v] of Object.entries(filters)) if (v !== '') params.set(k, String(v))
  return params.toString()
}

export function calendarDays(month: string): string[] {
  const first = new Date(month + '-01T00:00:00Z')
  const days = Array<string>((first.getUTCDay() + 6) % 7).fill('')
  while (first.toISOString().startsWith(month)) {
    days.push(first.toISOString().slice(0, 10))
    first.setUTCDate(first.getUTCDate() + 1)
  }
  return days
}

export const today = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date())
export const platforms = ['微信支付', '支付宝', '银行卡']
export const palette = [
  '#169c77',
  '#748de8',
  '#eda956',
  '#b091dc',
  '#e87e82',
  '#5dbfc3',
  '#a5b75b',
  '#669bc4',
  '#bf9169',
]
