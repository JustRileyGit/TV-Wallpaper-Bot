export type ManifestItem = {title: string; image: string}
export type Manifest = {generated: string; items: ManifestItem[]}

const IMAGE_EXT = /\.(jpe?g|png|webp)$/i
const SAFE_ID = /^[A-Za-z0-9._:-]{1,40}$/

export function parseManifest(
  raw: unknown,
  allowedHost: string,
  maxItems: number,
): Manifest {
  if (typeof raw !== 'object' || raw === null) throw new Error('manifest is not an object')
  const m = raw as Record<string, unknown>
  if (typeof m.generated !== 'string' || !SAFE_ID.test(m.generated))
    throw new Error('bad "generated" id')
  if (!Array.isArray(m.items) || m.items.length < 1 || m.items.length > maxItems)
    throw new Error(`items must be 1..${maxItems}`)
  const items: ManifestItem[] = m.items.map((it: unknown, i: number) => {
    if (typeof it !== 'object' || it === null) throw new Error(`item ${i} invalid`)
    const {title, image} = it as Record<string, unknown>
    if (typeof title !== 'string' || title.trim().length < 1 || title.length > 300)
      throw new Error(`item ${i} bad title`)
    if (typeof image !== 'string') throw new Error(`item ${i} bad image`)
    let u: URL
    try {
      u = new URL(image)
    } catch {
      throw new Error(`item ${i} image is not a URL`)
    }
    if (u.protocol !== 'https:' || u.hostname !== allowedHost)
      throw new Error(`item ${i} image host not allowed`)
    if (!IMAGE_EXT.test(u.pathname)) throw new Error(`item ${i} image type not allowed`)
    return {title: title.trim(), image: u.toString()}
  })
  return {generated: m.generated, items}
}