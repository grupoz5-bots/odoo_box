---
name: testing-qa-management
description: Manage test creation, execution, and QA workflows. Use when writing tests, analyzing test coverage, debugging test failures, implementing test-driven development (TDD), or analyzing QA metrics. Includes test templates, TDD workflows, and automated testing patterns for unit, integration, and E2E tests using Jest, Vitest, Playwright, and Mocha frameworks.
version: 1.0.0
---

# Testing & QA Management Skill

This skill provides comprehensive guidance for test-driven development, test generation, test execution, and QA automation workflows across multiple frameworks and project types.

## When to Use This Skill

Invoke this skill when you need to:
- Write unit, integration, or E2E tests
- Follow test-driven development (TDD) methodology
- Generate test cases from requirements or function signatures
- Debug failing tests and improve test coverage
- Set up testing infrastructure and CI/CD pipelines
- Analyze test metrics and coverage reports
- Create test fixtures and mocks
- Implement testing best practices

## Core Principles

### 1. Test-Driven Development (TDD)

TDD is a powerful workflow for building reliable code:

1. **Write tests first** - Define tests based on expected behavior before writing implementation
2. **Tests should fail initially** - This confirms they're actually testing something
3. **Write minimal implementation** - Just enough code to make tests pass
4. **Refactor with confidence** - Tests act as a safety net
5. **Repeat** - Continue adding tests for new features

### 2. Test Layers

Different test types serve different purposes:

**Unit Tests** - Test individual functions/methods in isolation
- Fast execution
- No external dependencies
- Focus on business logic
- Use mocks for external calls

**Integration Tests** - Test how components work together
- Test data flow between modules
- May use test databases
- Verify API contracts
- Test configuration

**E2E Tests** - Test complete user workflows
- Simulate real user interactions
- Test full stack (frontend + backend)
- Slower but high confidence
- Use Playwright, Cypress, or Selenium

### 3. Test Coverage Strategy

Ideal coverage distribution:
- 70% unit tests (fast, focused, maintainable)
- 20% integration tests (verify interactions)
- 10% E2E tests (critical user paths only)

## Testing Patterns by Framework

### Jest/Vitest (JavaScript/TypeScript)

Jest is the standard for Node.js and React projects. Vitest is a faster, Vite-native alternative.

**Unit Test Pattern:**
```typescript
describe('calculateDiscount', () => {
  it('should calculate discount correctly', () => {
    const result = calculateDiscount(100, 0.1);
    expect(result).toBe(90);
  });

  it('should handle edge cases', () => {
    expect(calculateDiscount(0, 0.1)).toBe(0);
    expect(calculateDiscount(100, 0)).toBe(100);
  });
});
```

**Test Coverage:**
- Run: `npm test -- --coverage`
- Target: 80%+ coverage for new code
- Focus on branches, not just lines

### Playwright (E2E Testing)

Playwright is excellent for browser automation and E2E testing.

**E2E Test Pattern:**
```typescript
test('should complete checkout flow', async ({ page }) => {
  await page.goto('https://example.com');
  await page.click('button:has-text("Add to Cart")');
  await page.fill('input[name="email"]', 'test@example.com');
  await page.click('button:has-text("Checkout")');
  
  const confirmationText = await page.textContent('.confirmation-message');
  expect(confirmationText).toContain('Order Confirmed');
});
```

**Playwright Agents (Specialized Testing):**
- **Planner**: Explores your app, produces a Markdown test plan
- **Generator**: Transforms plans into actual Playwright tests
- **Healer**: Fixes failing tests automatically

## TDD Workflow Steps

### Step 1: Write Tests First
Before writing any implementation code, define what the function should do:

```typescript
describe('UserService', () => {
  describe('createUser', () => {
    it('should create a new user with valid data', () => {
      const user = createUser({ name: 'John', email: 'john@example.com' });
      expect(user).toHaveProperty('id');
      expect(user.name).toBe('John');
    });

    it('should throw error when email is invalid', () => {
      expect(() => createUser({ name: 'John', email: 'invalid' })).toThrow();
    });

    it('should throw error when name is empty', () => {
      expect(() => createUser({ name: '', email: 'john@example.com' })).toThrow();
    });
  });
});
```

### Step 2: Confirm Tests Fail
Run tests to verify they fail initially:
```bash
npm test -- --testNamePattern="UserService"
# Expected: All tests fail with "not implemented" or similar errors
```

### Step 3: Implement Code to Pass Tests
Write the minimal implementation to make tests pass:

```typescript
function createUser(data: { name: string; email: string }) {
  if (!data.name || data.name.trim() === '') {
    throw new Error('Name is required');
  }
  
  if (!isValidEmail(data.email)) {
    throw new Error('Invalid email');
  }

  return {
    id: generateId(),
    name: data.name,
    email: data.email,
    createdAt: new Date()
  };
}
```

### Step 4: Run Tests and Confirm Pass
```bash
npm test -- --testNamePattern="UserService"
# Expected: All tests pass
```

### Step 5: Refactor (Optional)
Improve code quality while keeping tests green:
- Extract duplicated logic
- Improve variable names
- Optimize performance

### Step 6: Repeat
Add tests for edge cases, error scenarios, and new features.

## Debugging Failing Tests

When tests fail, follow this systematic approach:

1. **Read the error message carefully** - It usually pinpoints the exact problem
2. **Isolate the test** - Run only the failing test: `npm test -- --testNamePattern="test name"`
3. **Add debug logging** - Use `console.log()` or debugger to inspect values
4. **Check assumptions** - Verify your test expectations match actual behavior
5. **Verify mocks** - Ensure mocks return expected values
6. **Check timing** - For async tests, ensure proper await/async handling
7. **Review recent changes** - What code changed that broke the test?

## Test Coverage Analysis

Check coverage to identify untested code:
```bash
npm test -- --coverage --silent
```

Coverage report shows:
- **Statements**: Percentage of code statements executed
- **Branches**: If/else paths taken
- **Functions**: Functions called
- **Lines**: Lines of code executed

Target metrics:
- Critical paths: 100% coverage
- Business logic: 80%+ coverage
- Utils/helpers: 70%+ coverage
- Views/components: 60%+ coverage (UI changes frequently)

## Mocking External Dependencies

Use mocks to isolate unit tests from external services:

```typescript
// Mock an API call
jest.mock('./api', () => ({
  fetchUser: jest.fn(() => Promise.resolve({ id: 1, name: 'John' }))
}));

// Mock a utility function
const calculateTax = jest.fn(() => 10);

// Test in isolation
it('should calculate total with tax', () => {
  const total = calculateTotalWithTax(100);
  expect(calculateTax).toHaveBeenCalledWith(100);
  expect(total).toBe(110);
});
```

## Testing Async Code

Proper handling of promises and async/await:

```typescript
// Using async/await (recommended)
it('should fetch user data', async () => {
  const user = await getUser(1);
  expect(user.name).toBe('John');
});

// Using .resolves matcher
it('should resolve user data', () => {
  return expect(getUser(1)).resolves.toHaveProperty('name', 'John');
});

// Using .rejects for error cases
it('should reject on invalid ID', () => {
  return expect(getUser(-1)).rejects.toThrow('Invalid ID');
});
```

## Test Templates

### Unit Test Template
```typescript
describe('FunctionName', () => {
  describe('success cases', () => {
    it('should handle basic input', () => {
      // Arrange
      const input = /* setup */;
      
      // Act
      const result = functionName(input);
      
      // Assert
      expect(result).toEqual(expectedValue);
    });
  });

  describe('edge cases', () => {
    it('should handle empty input', () => {
      const result = functionName('');
      expect(result).toBeDefined();
    });

    it('should handle null input', () => {
      expect(() => functionName(null)).toThrow();
    });
  });

  describe('error cases', () => {
    it('should throw on invalid input', () => {
      expect(() => functionName(invalid)).toThrow('Error message');
    });
  });
});
```

### E2E Test Template
```typescript
import { test, expect } from '@playwright/test';

test.describe('Feature Name', () => {
  test.beforeEach(async ({ page }) => {
    // Setup: navigate to app, login if needed
    await page.goto('https://example.com');
  });

  test('should complete user flow', async ({ page }) => {
    // Arrange: already done in beforeEach

    // Act: simulate user interactions
    await page.click('button:has-text("Start")');
    await page.fill('input[name="field"]', 'value');

    // Assert: verify results
    const message = await page.textContent('.success-message');
    expect(message).toContain('Success');
  });

  test('should handle error scenario', async ({ page }) => {
    // Act: trigger error condition
    await page.click('button:has-text("Invalid Action")');

    // Assert: verify error message
    const error = await page.textContent('.error-message');
    expect(error).toBeDefined();
  });
});
```

## CI/CD Integration

Testing should run automatically on:
- Pre-commit (quick checks)
- PR submission (full suite)
- Before deployment (critical tests)

Example GitHub Actions workflow:
```yaml
- name: Run tests
  run: npm test -- --coverage

- name: Upload coverage
  uses: codecov/codecov-action@v3

- name: Run E2E tests
  run: npm run test:e2e
```

## Common Testing Mistakes

❌ **Don't:**
- Test implementation details instead of behavior
- Create tightly coupled mocks that break when code refactors
- Write tests that are slower than implementation
- Skip testing error cases
- Use only E2E tests (pyramid inverted)
- Mock everything (defeats integration testing purpose)

✅ **Do:**
- Test user-facing behavior
- Mock external dependencies strategically
- Keep unit tests fast and focused
- Test both happy path and error cases
- Follow the testing pyramid (many unit, fewer E2E)
- Mock only what you control the interface for

## Examples

### TypeScript API Testing
```typescript
describe('POST /users', () => {
  it('should create user and return 201', async () => {
    const response = await request(app)
      .post('/users')
      .send({ name: 'John', email: 'john@example.com' });
    
    expect(response.status).toBe(201);
    expect(response.body).toHaveProperty('id');
  });

  it('should validate required fields', async () => {
    const response = await request(app)
      .post('/users')
      .send({ name: 'John' }); // missing email
    
    expect(response.status).toBe(400);
  });
});
```

### Vue/React Component Testing
```typescript
import { render, screen } from '@testing-library/vue';
import Button from './Button.vue';

describe('Button Component', () => {
  it('should render with provided text', () => {
    render(Button, { props: { label: 'Click me' } });
    expect(screen.getByText('Click me')).toBeInTheDocument();
  });

  it('should emit click event', async () => {
    const { emitted } = render(Button, { props: { label: 'Click' } });
    await screen.getByText('Click').click();
    expect(emitted().click).toBeTruthy();
  });
});
```

## Resources

- Jest docs: https://jestjs.io/docs/getting-started
- Vitest docs: https://vitest.dev/guide/
- Playwright docs: https://playwright.dev/docs/intro
- Testing Library: https://testing-library.com/
- TDD Best Practices: https://docs.claude.com/

## Quick Commands

```bash
# Run tests
npm test

# Run specific test
npm test -- --testNamePattern="feature name"

# Watch mode
npm test -- --watch

# Coverage report
npm test -- --coverage

# Debug mode
node --inspect-brk node_modules/.bin/jest --runInBand

# E2E tests
npm run test:e2e

# E2E headed mode (see browser)
npx playwright test --headed
```

## Using This Skill Effectively

1. **Ask for test plans first** - "Create a test plan for the checkout flow"
2. **Request templates** - "Generate a Jest test template for this function"
3. **Get TDD guidance** - "Help me implement this feature using TDD"
4. **Debug failures** - "Why is this test failing? [paste test and error]"
5. **Improve coverage** - "What test cases are missing from this suite?"
6. **Refactor tests** - "Make these tests more maintainable"
