import { describe, it, expect } from 'vitest'
import { render } from '@testing-library/react'
import { CustomCursor } from './CustomCursor'

describe('CustomCursor', () => {
  it('should render without crashing', () => {
    const { container } = render(<CustomCursor />)
    expect(container).toBeTruthy()
  })

  it('should render nothing (pure CSS approach)', () => {
    const { container } = render(<CustomCursor />)
    expect(container.innerHTML).toBe('')
  })
})
