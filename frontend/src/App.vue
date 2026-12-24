<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { LayoutDashboard, ArrowLeftRight, UploadCloud, Trash2, LogOut, Upload } from '@lucide/vue'
import { user, logout } from './api'
import Auth from './Auth.vue'
import Bills from './Bills.vue'
import ImportPage from './ImportPage.vue'
import Dashboard from './Dashboard.vue'

const nav = [
  { id: 'dashboard', name: '财务看板', icon: LayoutDashboard },
  { id: 'bills', name: '账单管理', icon: ArrowLeftRight },
  { id: 'import', name: '账单导入', icon: UploadCloud },
  { id: 'trash', name: '回收站', icon: Trash2 },
]
const hash = ref(location.hash)
window.addEventListener('hashchange', () => {
  hash.value = location.hash
  window.scrollTo(0, 0)
})
const route = computed(() => nav.find((n) => n.id === hash.value.slice(1).split('?')[0]) || nav[0])
watch(user, () => {
  hash.value = location.hash
})
watch(
  [user, route],
  () => {
    document.title = (user.value ? route.value.name : '个人账本') + ' · LedgerFlow'
  },
  { immediate: true },
)
</script>
<template>
  <Auth v-if="!user" />
  <div v-else class="shell">
    <aside>
      <a class="brand" href="#dashboard"><img src="/mark.svg" alt="" />LedgerFlow</a>
      <nav>
        <a
          v-for="item in nav"
          :key="item.id"
          :href="'#' + item.id"
          :aria-current="route === item ? 'page' : undefined"
        >
          <component :is="item.icon" :size="19" />{{ item.name }}
        </a>
      </nav>
      <div class="account">
        <span class="avatar">{{ Array.from(user)[0].toUpperCase() }}</span><strong>{{ user }}</strong>
        <button class="icon" title="退出登录" aria-label="退出登录" @click="logout()">
          <LogOut :size="17" />
        </button>
      </div>
    </aside>
    <main>
      <header>
        <h1>{{ route.name }}</h1>
        <a v-if="route.id !== 'import'" class="primary" href="#import"><Upload :size="16" />导入账单</a>
      </header>
      <Dashboard v-if="route.id === 'dashboard'" :key="hash" />
      <ImportPage v-else-if="route.id === 'import'" />
      <Bills v-else :key="hash" :trash="route.id === 'trash'" />
    </main>
  </div>
</template>
