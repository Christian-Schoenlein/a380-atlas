import { chromium, webkit } from 'playwright'
import { pathToFileURL } from 'node:url'
const url = pathToFileURL('output/A380 Light/A380 Drawings.html').href
for (const phone of [false, true]) {
  const browser = await (phone ? webkit : chromium).launch({
    headless: true,
    ...(!phone ? { channel: 'chromium' } : {}),
  })
  try {
    const page = await browser.newPage({
      viewport: phone ? { width: 390, height: 844 } : { width: 1440, height: 900 },
      isMobile: phone,
      hasTouch: phone,
      offline: true,
    })
    await page.goto(url + '#Scan')
    for (const sheet of ['Scan', 'Profile', 'Front', 'Plan', 'Decks', 'Stations', '71A']) {
      if (sheet === '71A') {
        await page.locator('[data-sheet=Decks]').first().click()
        await page.locator('#number').fill('71A')
        await page.keyboard.press('Enter')
      } else await page.locator('button[data-sheet=' + sheet + ']').click()
      await page.waitForFunction(() => document.querySelector('#sheet').dataset.ready === 'true')
      await page.waitForTimeout(300)
      await page.screenshot({
        path: 'qa/skyway/sections/before-' + (phone ? 'phone' : 'wide') + '-' + sheet + '.png',
      })
    }
  } finally {
    await browser.close()
  }
}
