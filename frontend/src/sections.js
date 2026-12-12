import { House, BookOpen, Library, Disc3, Headphones, Info, FilePenLine } from 'lucide-vue-next'

export const sections = [
  {
    path: '/',
    label: '首页',
    icon: House,
    component: () => import('./views/Home.vue'),
  },
  {
    path: '/journal',
    label: '手记',
    icon: BookOpen,
    component: () => import('./views/Journal.vue'),
  },
  {
    path: '/novels',
    label: '小说',
    icon: Library,
    permission: 'novels.view',
    component: () => import('./views/Novels.vue'),
  },
  {
    path: '/asmr',
    label: 'ASMR',
    icon: Headphones,
    permission: 'asmr.view',
    component: () => import('./views/Asmr.vue'),
  },
  {
    path: '/music',
    label: '音乐',
    icon: Disc3,
    permission: 'music.view',
    component: () => import('./views/Music.vue'),
  },
  {
    path: '/about',
    label: '关于',
    icon: Info,
    component: () => import('./views/About.vue'),
  },
  {
    path: '/admin',
    label: '写作',
    permission: 'admin',
    icon: FilePenLine,
    component: () => import('./views/Admin.vue'),
  },
]
