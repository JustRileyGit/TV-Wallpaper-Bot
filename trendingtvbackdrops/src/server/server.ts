import {createHash} from 'node:crypto'
import type {IncomingMessage, ServerResponse} from 'node:http'
import {context, media, reddit, redis, scheduler} from '@devvit/web/server'
import {BUNDLE, MEMORIALS} from './bundle.ts'

const MAX_ITEMS = 25
const GAP_MS = 2 * 60 * 1000
const MAX_RETRIES = 3
const STALE_MS = 10 * 60 * 1000

// Memorial posts (see memorial.py): posted once per person, and kept for at least 2 weeks.
const MEMORIAL_PREFIX = 'In memory of '
const MEMORIAL_KEEP_MS = 14 * 24 * 60 * 60 * 1000
const MEMORIAL_MAX_TRIES = 5

type State = {
  generated: string
  buildId?: string
  postedOn?: string
  titles: string[]
  next: number
  startedAt: number
  updatedAt?: number
  retries: number
}

type Body = Record<string, unknown>

async function loadState(): Promise<State | undefined> {
  const s = await redis.get('state')
  return s ? (JSON.parse(s) as State) : undefined
}
const saveState = (s: State) => redis.set('state', JSON.stringify({...s, updatedAt: Date.now()}))

function scheduleNext(ms: number): Promise<string> {
  return scheduler.runJob({name: 'post-next', runAt: new Date(Date.now() + ms), data: {}})
}

// A build id tells two builds apart even when they are made on the same day:
// the date plus a fingerprint of the titles and pictures. The same pictures always
// give the same id (so nothing is posted twice); new pictures give a new id.
let cachedBuildId: string | undefined
export function buildId(): string {
  if (!cachedBuildId) {
    const h = createHash('sha1')
    for (const i of BUNDLE.items.slice(0, MAX_ITEMS)) {
      h.update(i.title)
      h.update('\n')
      h.update(i.dataUrl)
      h.update('\n')
    }
    cachedBuildId = `${BUNDLE.generated}-${h.digest('hex').slice(0, 10)}`
  }
  return cachedBuildId
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// Today's date in UK time, written like "13 Oct 2026" (fixed month names, so it never changes with the system).
function ukDate(now = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/London',
    day: 'numeric',
    month: 'numeric',
    year: 'numeric',
  }).formatToParts(now)
  const get = (t: string) => Number(parts.find(p => p.type === t)!.value)
  return `${get('day')} ${MONTHS[get('month') - 1]} ${get('year')}`
}

const NOTIFY_USER = 'RileyWasTaken'

async function notify(subject: string, text: string): Promise<void> {
  try {
    await reddit.sendPrivateMessage({to: NOTIFY_USER, subject, text})
  } catch (err) {
    console.error(`could not send the notification message: ${err}`)
  }
}

async function start(force: boolean): Promise<string> {
  const existing = await loadState()
  if (existing) {
    // A posting chain is already running; starting a second one would double-post.
    // Only resume if it has gone quiet (crashed) for over 10 minutes.
    const quiet = Date.now() - (existing.updatedAt ?? 0) > STALE_MS
    if (!quiet)
      return `Already in progress (${existing.next}/${existing.titles.length}); nothing to do.`
    await scheduleNext(1000)
    return `Run looked stuck at ${existing.next}/${existing.titles.length}; resuming.`
  }
  const items = BUNDLE.items.slice(0, MAX_ITEMS)
  if (items.length < 1) throw new Error('no images are bundled in this app version')
  const id = buildId()
  if (!force && (await redis.get('lastDone')) === id)
    return `These images (${id}) are already posted; nothing to do.`
  await saveState({
    generated: BUNDLE.generated,
    buildId: id,
    postedOn: ukDate(),
    titles: items.map(i => i.title),
    next: 0,
    startedAt: Date.now(),
    retries: 0,
  })
  await scheduleNext(1000)
  return `Started ${id}: ${items.length} images.`
}

async function finish(s: State): Promise<void> {
  let deleted = 0
  // Reddit creates image posts in the background, so we never get their IDs.
  // Instead, delete this app's own posts that are older than this run.
  try {
    if (typeof s.startedAt !== 'number') throw new Error('run has no start time; skipping cleanup')
    const me = await reddit.getAppUser()
    if (!me) throw new Error('could not find the app account')
    const recent = await reddit
      .getNewPosts({subredditName: context.subredditName, limit: 300, pageSize: 100})
      .all()
    for (const post of recent) {
      if (post.authorName !== me.username) continue
      if (post.createdAt.getTime() >= s.startedAt) continue
      // A memorial stays up for at least 2 weeks; the weekly clean-up must not remove it early.
      if (post.title.startsWith(MEMORIAL_PREFIX) && Date.now() - post.createdAt.getTime() < MEMORIAL_KEEP_MS) continue
      try {
        await post.delete()
        deleted++
      } catch (err) {
        console.error(`could not delete ${post.id}: ${err}`)
      }
    }
  } catch (err) {
    console.error(`cleanup of old posts failed: ${err}`)
  }
  await redis.set('lastDone', s.buildId ?? s.generated)
  await redis.del('state')
  await notify(
    'Weekly backdrops posted',
    `All ${s.titles.length} backdrops for week ${s.generated} are posted on r/${context.subredditName}. Removed ${deleted} old post(s).`
  )
  // The memorial, if there is a new one, is the very last post of the run.
  console.log(await safeMemorials())
}

// Posts each bundled memorial once. A redis note per person stops it ever being posted twice,
// even though it is checked on several days and the app is re-installed every week.
async function postMemorials(): Promise<string> {
  const done: string[] = []
  for (const m of MEMORIALS.slice(0, 3)) {
    const key = `memorial:${m.id}`
    if (await redis.get(key)) continue
    const triesKey = `memorialTries:${m.id}`
    const tries = Number((await redis.get(triesKey)) ?? '0')
    if (tries >= MEMORIAL_MAX_TRIES) continue
    await redis.set(key, JSON.stringify({status: 'posting', at: Date.now()}))
    try {
      if (!m.title.startsWith(MEMORIAL_PREFIX)) throw new Error(`unexpected memorial title: ${m.title}`)
      const up = await media.upload({url: m.dataUrl, type: 'image'})
      await reddit.submitPost({
        subredditName: context.subredditName,
        title: m.title,
        kind: 'image',
        imageUrls: [up.mediaUrl],
      })
    } catch (err) {
      if (!String(err).includes('is being created asynchronously')) {
        console.error(`memorial ${m.id} failed: ${err}`)
        await redis.del(key)
        await redis.set(triesKey, String(tries + 1))
        if (tries + 1 >= MEMORIAL_MAX_TRIES)
          await notify(
            `Memorial NOT posted: ${m.title}`,
            `Posting the memorial failed ${MEMORIAL_MAX_TRIES} times, so I stopped trying. Last error: ${err}`
          )
        continue
      }
    }
    await redis.set(key, JSON.stringify({status: 'posted', at: Date.now()}))
    await notify(
      `Memorial posted: ${m.title}`,
      `The memorial "${m.title}" is now on r/${context.subredditName}. It stays up for at least 2 weeks.`
    )
    done.push(m.title)
  }
  return done.length ? `Posted memorial(s): ${done.join('; ')}` : 'No new memorials to post.'
}

// Looks for memorials without ever being able to disturb the weekly posting.
async function safeMemorials(): Promise<string> {
  try {
    return await postMemorials()
  } catch (err) {
    console.error(`memorial check failed: ${err}`)
    return `Memorial check failed: ${err}`
  }
}

// Second timer check: if the images are stale (GitHub did not deliver new ones), say so.
async function check(): Promise<string> {
  const ageDays = (Date.now() - Date.parse(`${BUNDLE.generated}T00:00:00Z`)) / 86400000
  if (!(ageDays <= 3) && !(await loadState())) {
    await notify(
      'Weekly backdrops: no new images',
      `The newest images in the app are from ${BUNDLE.generated}, so nothing new was posted this week. Check the Actions tab on GitHub.`
    )
    return `No new images this week (latest bundle ${BUNDLE.generated}).`
  }
  return start(false)
}

async function postNext(): Promise<void> {
  const s = await loadState()
  if (!s) return
  if (s.next >= s.titles.length) return finish(s)
  const title = s.titles[s.next]!
  const image = BUNDLE.items[s.next]
  try {
    if (!image || image.title !== title || BUNDLE.generated !== s.generated)
      throw new Error('bundled images changed mid-run or image missing')
    const up = await media.upload({url: image.dataUrl, type: 'image'})
    await reddit.submitPost({
      subredditName: context.subredditName,
      title: s.postedOn ? `${title} (${s.postedOn})` : title,
      kind: 'image',
      imageUrls: [up.mediaUrl],
    })
    s.next++
    s.retries = 0
  } catch (err) {
    if (String(err).includes('is being created asynchronously')) {
      // Not a failure: Reddit is still creating the post in the background.
      s.next++
      s.retries = 0
    } else {
      console.error(`post ${s.next} failed: ${err}`)
      s.retries++
      if (s.retries >= MAX_RETRIES) {
        s.next++
        s.retries = 0
      }
    }
  }
  await saveState(s)
  if (s.next >= s.titles.length) return finish(s)
  await scheduleNext(GAP_MS)
}

async function readJson(req: IncomingMessage): Promise<Body> {
  const chunks: Buffer[] = []
  for await (const c of req) chunks.push(c as Buffer)
  const t = Buffer.concat(chunks).toString()
  return t ? (JSON.parse(t) as Body) : {}
}

function writeJson(res: ServerResponse, code: number, body: unknown): void {
  const s = JSON.stringify(body)
  res.writeHead(code, {'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(s)})
  res.end(s)
}

export async function onReq(req: IncomingMessage, res: ServerResponse): Promise<void> {
  try {
    await readJson(req)
    switch (req.url) {
      case '/internal/scheduler/weekly-start':
        console.log(await start(false))
        return writeJson(res, 200, {})
      case '/internal/scheduler/weekly-check':
        console.log(await check())
        // A memorial is never posted between the wallpapers. While a weekly run is going, finish() posts it
        // last; if no weekly run is going (nothing new this week, or it already finished), post it now.
        if (!(await loadState())) console.log(await safeMemorials())
        return writeJson(res, 200, {})
      case '/internal/scheduler/memorial-wed-1':
      case '/internal/scheduler/memorial-wed-2':
        console.log(await safeMemorials())
        return writeJson(res, 200, {})
      case '/internal/scheduler/post-next':
        await postNext()
        return writeJson(res, 200, {})
      case '/internal/menu/run-now':
        return writeJson(res, 200, {showToast: await start(true)})
      default:
        return writeJson(res, 404, {error: 'not found'})
    }
  } catch (err) {
    console.error(`request failed: ${err}`)
    writeJson(res, 500, {error: String(err)})
  }
}