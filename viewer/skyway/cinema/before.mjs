import { chromium } from 'playwright'
import { pathToFileURL } from 'node:url'
import { gpuFlags } from '../../qa-gpu.mjs'
const browser = await chromium.launch({ channel: 'chromium', args: gpuFlags })
try {
  for (const [width, height] of [
    [1440, 900],
    [390, 844],
  ]) {
    const page = await browser.newPage({
      viewport: { width, height },
      offline: true,
      hasTouch: width < 600,
      isMobile: width < 600,
    })
    for (const [key, file, hash, selector] of [
      ['start', 'Start here.html', '', '#rail img'],
      ['films', 'Start here.html', '#films', 'video'],
      ['gallery', 'Explore A380.html', '#photo/25-21', '#image'],
    ]) {
      await page.goto(pathToFileURL('output/A380 Light/' + file).href + hash)
      await page.waitForSelector(selector, { timeout: 10000 })
      await page.waitForTimeout(key === 'films' ? 1800 : 770)
      await page.screenshot({ path: 'qa/skyway/cinema/before-' + key + '-' + width + '.png' })
      if (key === 'gallery') {
        await page.locator('#grid').click()
        await page.waitForTimeout(450)
        await page.screenshot({ path: 'qa/skyway/cinema/before-wall-' + width + '.png' })
      }
      if (key === 'films') {
        await page.locator('#movies button').nth(1).click()
        await page.waitForTimeout(300)
        await page.screenshot({ path: 'qa/skyway/cinema/before-player-' + width + '.png' })
      }
      console.log(key, width)
    }
    await page.close()
  }
} finally {
  await browser.close()
}
