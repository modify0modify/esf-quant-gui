import { test, expect } from '@playwright/test'

const routes = [
  { id: 'overview', label: 'Overview', title: 'Overview' },
  { id: 'pipeline', label: 'Pipeline run', title: 'Pipeline run' },
  { id: 'universe', label: 'Universe & screen', title: 'Universe & screen' },
  { id: 'portfolio', label: 'Construction', title: 'Portfolio construction' },
  { id: 'tickets', label: 'Trade tickets', title: 'Trade tickets' },
  { id: 'risk', label: 'Risk & scenarios', title: 'Risk & scenarios' },
  { id: 'monitor', label: 'Daily monitor', title: 'Daily monitor' },
  { id: 'config', label: 'Configuration', title: 'Configuration' },
]

test.beforeEach(async ({ page }) => {
  await page.goto('/')
})

for (const route of routes) {
  test(`${route.label}: sidebar navigation`, async ({ page }) => {
    const errors: string[] = []

    page.on('pageerror', error => {
      errors.push(error.message)
    })

    const nav = page.getByRole('navigation', {
      name: 'Workspaces',
    })

    const button = nav.getByRole('button', {
      name: route.label,
    })

    await button.click()

    await expect(page).toHaveURL(
      new RegExp(`#/${route.id}$`)
    )

    await expect(page.locator('h1')).toHaveText(route.title)

    await expect(page.locator('main .view')).toBeVisible()

    await expect(
      page.getByText('Unable to load this section')
    ).toHaveCount(0)

    await expect(button).toHaveAttribute(
      'aria-current', 'page'
    )

    expect(errors).toEqual([])
  })

  test(`${route.label}: direct navigation and refresh`, async ({ page }) => {
    const errors: string[] = []

    page.on('pageerror', error => {
      errors.push(error.message)
    })

    await page.goto(`/#/${route.id}`)

    await expect(page.locator('h1')).toHaveText(route.title)
    await expect(page.locator('main .view')).toBeVisible()

    await page.reload()

    await expect(page.locator('h1')).toHaveText(route.title)
    await expect(page.locator('main .view')).toBeVisible()

    await expect(
      page.getByText('Unable to load this section')
    ).toHaveCount(0)

    expect(errors).toEqual([])
  })
}
