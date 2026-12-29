import Dexie, { type Table } from 'dexie'
import type { Recipe, RunResult } from './types'

export interface DraftRecord {
  id: string
  selectedRelPath: string
  selectedScope: 'input' | 'output'
  recipe: Recipe
  updatedAt: number
}

export interface HistoryMirrorRecord {
  id: string
  data: RunResult
  updatedAt: number
}

export interface SettingRecord {
  key: string
  value: string
  updatedAt: number
}

class OnlyMageDB extends Dexie {
  drafts!: Table<DraftRecord, string>
  historyMirror!: Table<HistoryMirrorRecord, string>
  settings!: Table<SettingRecord, string>

  constructor() {
    super('OnlyMageLocalVault')
    this.version(1).stores({
      drafts: 'id, updatedAt',
      historyMirror: 'id, updatedAt',
      settings: 'key, updatedAt',
    })
  }
}

export const localDB = new OnlyMageDB()

export async function requestPersistentStorage(): Promise<boolean> {
  try {
    if (navigator.storage && navigator.storage.persist) {
      return await navigator.storage.persist()
    }
  } catch {
    // ignore
  }
  return false
}

export async function saveDraftLocal(selectedRelPath: string, selectedScope: 'input' | 'output', recipe: Recipe) {
  try {
    await localDB.drafts.put({
      id: 'active',
      selectedRelPath,
      selectedScope,
      recipe,
      updatedAt: Date.now(),
    })
  } catch {
    // ignore quota errors
  }
}

export async function loadDraftLocal(): Promise<DraftRecord | undefined> {
  try {
    return await localDB.drafts.get('active')
  } catch {
    return undefined
  }
}

export async function clearDraftLocal() {
  try {
    await localDB.drafts.delete('active')
  } catch {
    // ignore
  }
}

export async function mirrorHistoryLocal(items: RunResult[]) {
  try {
    const now = Date.now()
    const recs: HistoryMirrorRecord[] = items.map((item) => ({
      id: item.id || item.run_id || `${now}-${Math.random()}`,
      data: item,
      updatedAt: now,
    }))
    await localDB.historyMirror.bulkPut(recs)
  } catch {
    // ignore
  }
}

export async function getMirroredHistoryLocal(): Promise<RunResult[]> {
  try {
    const rows = await localDB.historyMirror.orderBy('updatedAt').reverse().toArray()
    return rows.map((r) => r.data)
  } catch {
    return []
  }
}

export async function clearAllIndexedDB() {
  try {
    await localDB.drafts.clear()
    await localDB.historyMirror.clear()
  } catch {
    // ignore
  }
}
