import { chromium, webkit } from 'playwright'
import { pathToFileURL } from 'node:url'
import { gpuFlags } from '../../qa-gpu.mjs'
const url = pathToFileURL('output/A380 Light/Explore A380.html').href
for (const phone of [false, true]) {
  const browser = await (phone ? webkit : chromium).launch({
    headless: true,
    ...(!phone ? { channel: 'chromium', args: gpuFlags } : {}),
  })
  try {
    const page = await browser.newPage({
      viewport: phone ? { width: 390, height: 844 } : { width: 1440, height: 900 },
      isMobile: phone,
      hasTouch: phone,
      offline: true,
    })
    await page.goto(url + '#atlas')
    const snap = async (name, mark = '') => {
      await page.waitForFunction(
        (m) =>
          document.querySelector('#atlasPlate').dataset.mark === m &&
          document.querySelector('#platePicture').dataset.settled === 'true',
        String(mark),
      )
      await page.waitForTimeout(300)
      await page.screenshot({ path: 'qa/skyway/plate/before-' + (phone ? 'phone' : 'wide') + '-' + name + '.png' })
      console.log(phone, name)
    }
    if (process.env.MOTION) {
      await page.waitForFunction(() => document.querySelector('#platePicture').dataset.settled === 'true')
      await page.locator('#plateNext').click()
      await page.waitForTimeout(175)
      await page.screenshot({ path: 'qa/skyway/plate/before-' + (phone ? 'phone' : 'wide') + '-motion.png' })
      continue
    }
    await snap('home')
    await page.locator('#plateIndex').click()
    await snap('list')
    await page.locator('#listExit').click()
    for (const n of [3, 24, 33, 40]) {
      await page.evaluate((n) => (location.hash = 'atlas/' + n), n)
      await snap(n, n)
    }
    await page.evaluate(() => (location.hash = 'atlas/p2670,10230'))
    await page.waitForFunction(() => document.querySelector('#atlasPlate').dataset.selected !== '')
    await snap('part')
  } finally {
    await browser.close()
  }
}
