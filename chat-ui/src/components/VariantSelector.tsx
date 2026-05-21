import { useSessionStore, type GenerationVariant } from '../store/session'
import './VariantSelector.css'

interface VariantSelectorProps {
  variants: GenerationVariant[]
}

export function VariantSelector({ variants }: VariantSelectorProps) {
  const { selectVariant, loading } = useSessionStore()

  return (
    <div className="variant-selector">
      {variants.map((variant, i) => (
        <div key={i} className={`variant-card ${!variant.deploy_url ? 'variant-card--error' : ''}`}>
          <div className="variant-card__header">
            <span className="variant-card__label">Вариант {i + 1}</span>
            {variant.deploy_url && (
              <a
                className="variant-card__preview-link"
                href={variant.deploy_url}
                target="_blank"
                rel="noopener noreferrer"
              >
                Открыть
                <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
                  <path d="M7 1h4v4M11 1L5 7M2 3h3M2 3v7h7V7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              </a>
            )}
          </div>

          {variant.error ? (
            <p className="variant-card__error-text">Не удалось сгенерировать</p>
          ) : (
            <button
              className="variant-card__select-btn qr-btn qr-btn--primary"
              onClick={() => selectVariant(i)}
              disabled={loading}
            >
              Выбрать этот вариант
            </button>
          )}
        </div>
      ))}
    </div>
  )
}
