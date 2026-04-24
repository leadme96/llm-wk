/** Drawer 状态 Store */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export type DrawerType = 'ingest' | 'generate' | 'settings' | 'chat'

export const useDrawerStore = defineStore('drawer', () => {
  const openDrawers = ref<Set<DrawerType>>(new Set())

  function open(type: DrawerType) {
    openDrawers.value.add(type)
  }

  function close(type: DrawerType) {
    openDrawers.value.delete(type)
  }

  function toggle(type: DrawerType) {
    if (openDrawers.value.has(type)) {
      close(type)
    } else {
      open(type)
    }
  }

  function isOpen(type: DrawerType) {
    return openDrawers.value.has(type)
  }

  function closeAll() {
    openDrawers.value.clear()
  }

  return {
    openDrawers,
    open,
    close,
    toggle,
    isOpen,
    closeAll,
  }
})
