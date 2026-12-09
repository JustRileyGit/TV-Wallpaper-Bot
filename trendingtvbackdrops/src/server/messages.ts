// The private messages the app sends to the owner. Kept in their own file so the wording can be tested
// without Reddit. The subreddit name always sits alone on the first line so it can never be split across
// two lines on a phone.

// The one subreddit that is only for testing: it never runs the Sunday timers, only the button.
export const TEST_SUBREDDIT = 'trendingtvbackdro_dev'

export function isTestSubreddit(name: string | undefined): boolean {
  return (name ?? '').toLowerCase() === TEST_SUBREDDIT
}

const SHORT_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// "2026-11-07" -> "7 Nov"
export function shortDate(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
  if (!m) return iso
  return `${Number(m[3])} ${SHORT_MONTHS[Number(m[2]) - 1] ?? m[2]}`
}

export type Message = {subject: string; text: string}

export type PostedInfo = {
  count: number // how many new backdrops were posted
  built: string // the build date of the images, YYYY-MM-DD
  subreddit: string // as Reddit names it, without "r/"
  removed: number // old posts deleted
  failed: number // old posts Reddit would not delete
  cleanupFailed: boolean // the whole clean-up could not run
}

export function postedMessage(i: PostedInfo): Message {
  const test = isTestSubreddit(i.subreddit)
  let body = `This week's ${i.count} backdrops (built ${shortDate(i.built)}) are up.`
  if (i.cleanupFailed) body += ' Old posts could not be deleted. Manual deletion required.'
  else if (i.failed > 0) body += ` ${i.failed} ${i.failed === 1 ? 'post' : 'posts'} could not be deleted. Manual deletion required.`
  else if (i.removed > 0) body += ` Last week's ${i.removed} ${i.removed === 1 ? 'post was' : 'posts were'} removed.`
  return {
    subject: `${i.count} New Backdrops Posted${test ? ' [Test]' : ''}`,
    text: `r/${i.subreddit}\n\n${body}`,
  }
}

export function staleMessage(built: string, ageDays: number, subreddit: string): Message {
  const days = Math.floor(ageDays)
  return {
    subject: 'Manual Activation Required: No New Backdrops',
    text:
      `r/${subreddit}\n\nNo new backdrops were posted this week. The newest images in the app are from ${shortDate(built)} ` +
      `(${days} ${days === 1 ? 'day' : 'days'} old). Manual activation required on GitHub and Reddit.`,
  }
}

// The subreddit's ending: a pinned notice until the end of 2026, then a farewell post with four example pictures.
export const GITHUB_URL = 'https://github.com/JustRileyGit/TV-Wallpaper-Bot'

export const NOTICE_TITLE = 'Weekly posts end at the end of 2026'
export const NOTICE_TEXT =
  'This subreddit posts 25 backdrops every week: the top 25 trending titles on TMDB that week, in 4K, for use as wallpapers on the ' +
  'Projectivy Launcher TV app. These weekly posts will end at the end of 2026, because Projectivy Launcher no longer supports Reddit ' +
  'as a wallpaper source, due to Reddit shutting down its public feeds.\n\n' +
  `The backdrops will still be made every week and are already available on GitHub, along with setup instructions for Projectivy Launcher: ${GITHUB_URL}`

export const FAREWELL_TITLE = 'Weekly posts ended at the end of 2026'
export const FAREWELL_INTRO =
  'This subreddit posted 25 backdrops every week until the end of 2026. Each set was the top 25 trending titles on TMDB that week, ' +
  'in 4K, for use as wallpapers on the Projectivy Launcher TV app.'
export const FAREWELL_GITHUB =
  'The backdrops are still made every week and are available on GitHub, along with setup instructions for Projectivy Launcher:'
export const FAREWELL_EXAMPLES = 'Four example backdrops are below.'
