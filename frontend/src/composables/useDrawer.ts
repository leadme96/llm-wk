/** Drawer 状态管理 */
import { ref, type Ref } from 'vue'

export type DrawerType = 'ingest' | 'generate' | 'settings' | 'chat'

export function useDrawer(initialOpen: DrawerType[] = []) {
  const openDrawers: Ref<Set<DrawerType>> = ref(new Set(initialOpen))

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
}
