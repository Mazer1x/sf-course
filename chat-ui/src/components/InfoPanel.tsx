import { useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import type { SessionStateResponse, SummaryRow } from '../api/types'
import './InfoPanel.css'

/* ── Human-readable labels for answer keys ── */
const KEY_LABELS: Record<string, string> = {
  brand_name: 'Бренд',
  activity: 'Деятельность',
  audience: 'Целевая аудитория',
  geo: 'География',
  positioning: 'Позиционирование',
  exclude_clients: 'Исключения',
  competitors: 'Конкуренты',
  offer: 'Оффер',
  usp: 'УТП',
  guarantees: 'Гарантии',
  price: 'Цены',
  work_hours: 'Часы работы',
  address: 'Адрес',
  objections: 'Возражения',
  site_goal: 'Цель сайта',
  cta_telegram: 'Telegram',
  cta_whatsapp: 'WhatsApp',
  cta_phone: 'Телефон',
  cta_form: 'Форма',
  cta_telegram_link: 'Telegram',
  cta_whatsapp_link: 'WhatsApp',
  cta_phone_link: 'Телефон',
  cta_form_link: 'Ссылка формы',
  style: 'Стиль',
  logo: 'Логотип',
  materials: 'Материалы',
  materials_desc: 'Описание материалов',
  social_proof: 'Соц. доказательства',
  reviews: 'Отзывы',
  reviews_desc: 'Описание отзывов',
  cases: 'Кейсы',
  cases_desc: 'Описание кейсов',
  achievements: 'Достижения',
  team: 'Команда',
  team_name: 'Имя (команда)',
  team_photo: 'Фото команды',
  team_desc: 'О команде',
  certificates: 'Сертификаты',
  faq: 'FAQ',
  typography: 'Типографика',
  animations: 'Анимации',
  domain: 'Домен',
  domain_custom: 'Свой домен',
  rkn_entity: 'Юр. лицо',
  rkn_fiz_name: 'ФИО',
  rkn_fiz_email: 'Email',
  rkn_fiz_phone: 'Телефон',
  rkn_ip_name: 'ФИО (ИП)',
  rkn_ip_inn: 'ИНН',
  rkn_ip_ogrnip: 'ОГРНИП',
  rkn_ip_email: 'Email (ИП)',
  rkn_ooo_name: 'Название (ООО)',
  rkn_ooo_inn: 'ИНН',
  rkn_ooo_ogrn: 'ОГРН',
  rkn_ooo_kpp: 'КПП',
  rkn_ooo_email: 'Email (ООО)',
  contact_whatsapp: 'WhatsApp',
  contact_phone: 'Телефон',
}

/* Keys that are just toggle flags, not display-worthy */
const HIDDEN_KEYS = new Set([
  'cta_telegram', 'cta_whatsapp', 'cta_phone', 'cta_form',
])

const STAGE_ORDER = ['strategy', 'design', 'domain', 'rkn', 'payment', 'deploy']
const STAGE_LABELS: Record<string, string> = {
  strategy: 'Стратегия',
  design: 'Дизайн',
  domain: 'Домен',
  rkn: 'РКН',
  payment: 'Оплата',
  deploy: 'Запуск',
}

/* Simple stage guesser by key prefix */
function guessStage(key: string): string {
  if (key.startsWith('rkn_')) return 'rkn'
  if (key.startsWith('domain')) return 'domain'
  if (['style', 'logo', 'materials', 'social_proof', 'reviews', 'cases',
       'achievements', 'team', 'certificates', 'faq', 'typography',
       'animations'].some(k => key.startsWith(k))) return 'design'
  return 'strategy'
}

interface Props {
  response: SessionStateResponse
}

interface InfoEntry {
  key: string
  label: string
  value: string
  stage: string
}

export function InfoPanel({ response }: Props) {
  const entries = useMemo<InfoEntry[]>(() => {
    /* If summary is available, prefer it */
    if (response.summary && response.summary.length > 0) {
      return response.summary.map((row: SummaryRow) => ({
        key: row.key,
        label: row.label,
        value: row.value,
        stage: guessStage(row.key),
      }))
    }

    /* Otherwise build from answers */
    return Object.entries(response.answers)
      .filter(([k, v]) => v && v.trim() !== '' && !HIDDEN_KEYS.has(k))
      .map(([k, v]) => ({
        key: k,
        label: KEY_LABELS[k] ?? k,
        value: v,
        stage: guessStage(k),
      }))
  }, [response.answers, response.summary])

  /* Group by stage */
  const grouped = useMemo(() => {
    const map = new Map<string, InfoEntry[]>()
    for (const entry of entries) {
      const existing = map.get(entry.stage) ?? []
      existing.push(entry)
      map.set(entry.stage, existing)
    }
    return STAGE_ORDER
      .filter(s => map.has(s))
      .map(s => ({ stage: s, label: STAGE_LABELS[s] ?? s, entries: map.get(s)! }))
  }, [entries])

  const isEmpty = entries.length === 0

  return (
    <aside className="info-panel" role="complementary" aria-label="Собранная информация">
      <div className="info-panel__inner">
        {/* Header */}
        <div className="info-panel__header">
          <div className="info-panel__header-icon">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
              <line x1="16" y1="13" x2="8" y2="13"/>
              <line x1="16" y1="17" x2="8" y2="17"/>
              <polyline points="10 9 9 9 8 9"/>
            </svg>
          </div>
          <h2 className="info-panel__title">Бриф</h2>
          <span className="info-panel__count">{entries.length}</span>
        </div>

        {/* Content */}
        <div className="info-panel__scroll">
          {isEmpty ? (
            <div className="info-panel__empty">
              <div className="info-panel__empty-icon">
                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
                  <line x1="3" y1="9" x2="21" y2="9"/>
                  <line x1="9" y1="21" x2="9" y2="9"/>
                </svg>
              </div>
              <p>Ответы будут появляться здесь по мере прохождения брифа</p>
            </div>
          ) : (
            <div className="info-panel__groups">
              <AnimatePresence mode="popLayout">
                {grouped.map(group => (
                  <motion.div
                    key={group.stage}
                    className="info-group"
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    transition={{ duration: 0.25 }}
                  >
                    <div className="info-group__header">
                      <span className="info-group__stage">{group.label}</span>
                      <span className="info-group__line" />
                    </div>

                    <div className="info-group__entries">
                      <AnimatePresence mode="popLayout">
                        {group.entries.map(entry => (
                          <motion.div
                            key={entry.key}
                            className="info-entry"
                            layout
                            initial={{ opacity: 0, x: 16 }}
                            animate={{ opacity: 1, x: 0 }}
                            exit={{ opacity: 0, x: -16 }}
                            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
                          >
                            <span className="info-entry__label">{entry.label}</span>
                            <span className="info-entry__value">{entry.value}</span>
                          </motion.div>
                        ))}
                      </AnimatePresence>
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          )}
        </div>
      </div>

      {/* Decorative ambient glow */}
      <div className="info-panel__glow" aria-hidden="true" />
    </aside>
  )
}
