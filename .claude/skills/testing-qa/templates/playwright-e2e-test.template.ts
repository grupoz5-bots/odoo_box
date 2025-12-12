/**
 * PLAYWRIGHT E2E TEST TEMPLATE
 * 
 * Copy this template and customize for your application.
 * Focus on testing complete user workflows.
 */

import { test, expect, type Page } from '@playwright/test';

/**
 * Shared test setup and utilities
 */
const BASE_URL = process.env.TEST_URL || 'http://localhost:3000';
const TEST_USER = {
  email: 'test@example.com',
  password: 'TestPassword123!',
};

// Utility functions
async function loginUser(page: Page, email: string, password: string) {
  await page.goto(`${BASE_URL}/login`);
  await page.fill('input[name="email"]', email);
  await page.fill('input[name="password"]', password);
  await page.click('button:has-text("Sign In")');
  await page.waitForURL(`${BASE_URL}/dashboard`);
}

async function navigateTo(page: Page, path: string) {
  await page.goto(`${BASE_URL}${path}`);
}

test.describe('Authentication Flow', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to app before each test
    await navigateTo(page, '/login');
  });

  test('should login with valid credentials', async ({ page }) => {
    // Arrange: already at login page

    // Act: Fill form and submit
    await page.fill('input[name="email"]', TEST_USER.email);
    await page.fill('input[name="password"]', TEST_USER.password);
    await page.click('button:has-text("Sign In")');

    // Assert: Verify redirect and welcome message
    await page.waitForURL(`${BASE_URL}/dashboard`);
    const welcomeText = await page.textContent('h1');
    expect(welcomeText).toContain('Welcome');
  });

  test('should show error on invalid credentials', async ({ page }) => {
    // Act: Try to login with wrong password
    await page.fill('input[name="email"]', TEST_USER.email);
    await page.fill('input[name="password"]', 'WrongPassword');
    await page.click('button:has-text("Sign In")');

    // Assert: Error message appears
    const errorMessage = await page.textContent('.error-message');
    expect(errorMessage).toContain('Invalid credentials');

    // Page should not change
    expect(page.url()).toContain('/login');
  });

  test('should validate empty fields', async ({ page }) => {
    // Act: Click sign in without filling fields
    await page.click('button:has-text("Sign In")');

    // Assert: Validation errors
    const emailError = await page.textContent('[data-error="email"]');
    expect(emailError).toBeTruthy();
  });
});

test.describe('Product Catalog', () => {
  test.beforeEach(async ({ page }) => {
    // Login and navigate to products
    await loginUser(page, TEST_USER.email, TEST_USER.password);
    await navigateTo(page, '/products');
  });

  test('should display product list', async ({ page }) => {
    // Arrange: on products page

    // Assert: Products are loaded
    const productCount = await page.locator('[data-testid="product-item"]').count();
    expect(productCount).toBeGreaterThan(0);
  });

  test('should filter products by category', async ({ page }) => {
    // Act: Select filter
    await page.selectOption('select[name="category"]', 'Electronics');
    await page.click('button:has-text("Apply Filters")');

    // Assert: Only electronics shown
    const products = await page.locator('[data-category="Electronics"]').count();
    expect(products).toBeGreaterThan(0);

    const otherCategories = await page.locator('[data-category]:not([data-category="Electronics"])').count();
    expect(otherCategories).toBe(0);
  });

  test('should search for product', async ({ page }) => {
    // Act: Search for laptop
    await page.fill('input[placeholder="Search products"]', 'Laptop');
    await page.press('input[placeholder="Search products"]', 'Enter');

    // Assert: Results contain search term
    const results = await page.locator('[data-testid="product-item"]').count();
    expect(results).toBeGreaterThan(0);

    const firstProductText = await page.textContent('[data-testid="product-item"] h3');
    expect(firstProductText?.toLowerCase()).toContain('laptop');
  });
});

test.describe('Shopping Cart Flow', () => {
  test.beforeEach(async ({ page }) => {
    await loginUser(page, TEST_USER.email, TEST_USER.password);
    await navigateTo(page, '/products');
  });

  test('should add product to cart', async ({ page }) => {
    // Act: Add first product
    await page.click('[data-testid="product-item"]:first-child button:has-text("Add to Cart")');

    // Assert: Cart updated
    const cartCount = await page.textContent('[data-testid="cart-count"]');
    expect(cartCount).toBe('1');

    // Success message appears
    const toast = await page.textContent('.toast-success');
    expect(toast).toContain('Added to cart');
  });

  test('should complete checkout flow', async ({ page }) => {
    // Arrange: Add item to cart
    await page.click('[data-testid="product-item"]:first-child button:has-text("Add to Cart")');

    // Act: Navigate to cart and checkout
    await page.click('a[href="/cart"]');
    await page.waitForURL(`${BASE_URL}/cart`);

    // Assert: Item in cart
    const itemCount = await page.locator('[data-testid="cart-item"]').count();
    expect(itemCount).toBe(1);

    // Proceed to checkout
    await page.click('button:has-text("Checkout")');
    await page.waitForURL(`${BASE_URL}/checkout`);

    // Fill shipping info
    await page.fill('input[name="address"]', '123 Main St');
    await page.fill('input[name="city"]', 'Springfield');
    await page.selectOption('select[name="state"]', 'IL');
    await page.fill('input[name="zip"]', '62701');

    // Submit order
    await page.click('button:has-text("Place Order")');

    // Assert: Order confirmed
    await page.waitForURL(`${BASE_URL}/confirmation/**`);
    const confirmationText = await page.textContent('h1');
    expect(confirmationText).toContain('Order Confirmed');

    // Order number displayed
    const orderNumber = await page.textContent('[data-testid="order-number"]');
    expect(orderNumber).toMatch(/\d{6,}/);
  });
});

test.describe('Error Handling', () => {
  test('should show 404 for non-existent page', async ({ page }) => {
    // Navigate to non-existent page
    await page.goto(`${BASE_URL}/non-existent-page`);

    // Assert: 404 message
    expect(page.url()).toContain('/non-existent');
    const errorText = await page.textContent('h1');
    expect(errorText).toContain('Not Found');
  });

  test('should handle network errors gracefully', async ({ page }) => {
    // Simulate network failure
    await page.context().setOffline(true);

    // Navigate and check for error
    await navigateTo(page, '/products');
    const errorMessage = await page.textContent('.error-message');
    expect(errorMessage).toBeTruthy();

    // Re-enable network
    await page.context().setOffline(false);
  });
});

test.describe('Accessibility', () => {
  test('should have proper heading hierarchy', async ({ page }) => {
    await navigateTo(page, '/');
    
    // Page should start with h1
    const firstHeading = await page.locator('h1').first();
    expect(firstHeading).toBeTruthy();
  });

  test('should have alt text on images', async ({ page }) => {
    await navigateTo(page, '/products');
    
    const imagesWithoutAlt = await page.locator('img:not([alt])').count();
    expect(imagesWithoutAlt).toBe(0);
  });

  test('should be keyboard navigable', async ({ page }) => {
    await navigateTo(page, '/');
    
    // Tab through interactive elements
    await page.keyboard.press('Tab');
    const focused = await page.evaluate(() => document.activeElement?.tagName);
    
    // Should focus an interactive element
    expect(['A', 'BUTTON', 'INPUT']).toContain(focused);
  });
});

/**
 * PLAYWRIGHT PATTERNS
 * 
 * Selectors:
 * page.click('selector')           - Click element
 * page.fill('input', 'text')       - Fill input
 * page.selectOption('select', val) - Select dropdown
 * page.textContent('selector')     - Get text
 * page.locator('selector')         - Get locator
 * page.waitForURL('path')          - Wait for navigation
 * 
 * Waiting:
 * page.waitForNavigation()         - Wait for page change
 * page.waitForURL()                - Wait for URL match
 * page.waitForSelector()           - Wait for element
 * page.waitForLoadState()          - Wait for load
 * 
 * Assertions:
 * expect(element).toBeVisible()    - Element visible
 * expect(element).toHaveText()     - Text match
 * expect(element).toHaveAttribute()- Attribute check
 * expect(url).toContain()          - URL check
 * expect(count).toBeGreaterThan()  - Count check
 * 
 * Test Hooks:
 * test.beforeEach()  - Before each test
 * test.afterEach()   - After each test
 * test.beforeAll()   - Before all tests
 * test.afterAll()    - After all tests
 * 
 * Options:
 * test('title', { tag: '@smoke' })      - Tag tests
 * test.slow()                            - Mark as slow
 * test.skip()                            - Skip test
 * test.only()                            - Run only this
 */
