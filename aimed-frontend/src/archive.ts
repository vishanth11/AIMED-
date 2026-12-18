import type { Entry } from "./Lab";
const database = () =>
  new Promise<IDBDatabase>((resolve, reject) => {
    const open = indexedDB.open("aimed-research", 1);
    open.onupgradeneeded = () =>
      open.result.createObjectStore("runs", { keyPath: "run.id" });
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
  });
export async function saveEntry(entry: Entry) {
  const db = await database();
  try {
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction("runs", "readwrite");
      tx.objectStore("runs").put(entry);
      tx.oncomplete = () => resolve();
      tx.onabort = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}
export async function entries() {
  const db = await database();
  try {
    return await new Promise<Entry[]>((resolve, reject) => {
      const req = db.transaction("runs").objectStore("runs").getAll();
      req.onsuccess = () =>
        resolve(
          (req.result as Entry[]).sort((a, b) => b.date.localeCompare(a.date)),
        );
      req.onerror = () => reject(req.error);
    });
  } finally {
    db.close();
  }
}
