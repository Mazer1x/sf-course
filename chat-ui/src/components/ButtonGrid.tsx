import { motion } from 'framer-motion'
import type { ButtonResponse } from '../api/types'
import './ButtonGrid.css'

interface Props {
  buttons: ButtonResponse[]
  onSelect: (index: number) => void
  loading?: boolean
  isMultiSelect?: boolean
}

export function ButtonGrid({ buttons, onSelect, loading, isMultiSelect }: Props) {
  return (
    <motion.div
      className={`quick-replies ${isMultiSelect ? 'quick-replies--multi' : ''}`}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.05 }}
    >
      {buttons.map((btn, i) => {
        const isBack = btn.cls === 'back'
        const isSuccess = btn.cls === 'success'
        const isSecondary = btn.cls === 'secondary'
        const isSelected = btn.cls === 'selected'
        const isToggle = btn.action === 'toggle'

        let className = 'qr-btn'
        if (isBack) className += ' qr-btn--back'
        else if (isSuccess) className += ' qr-btn--primary'
        else if (isSecondary) className += ' qr-btn--muted'
        if (isSelected) className += ' qr-btn--selected'
        if (isToggle) className += ' qr-btn--toggle'

        return (
          <motion.button
            key={`${btn.text}-${i}`}
            className={className}
            onClick={() => onSelect(i)}
            disabled={loading}
            whileHover={{ scale: isBack ? 1 : 1.03 }}
            whileTap={{ scale: 0.96 }}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, delay: i * 0.03 }}
          >
            <span>{btn.text}</span>
          </motion.button>
        )
      })}
    </motion.div>
  )
}
