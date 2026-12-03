import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import SamplingView from '@/views/SamplingView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/sampling', name: 'sampling', component: SamplingView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
